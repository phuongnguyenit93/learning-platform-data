# Giới hạn tài nguyên và ngăn công việc chiếm dụng kéo dài

Runner là nơi workflow thực thi script, kiểm thử, build, quét bảo mật và triển khai. Một job có thể tiêu thụ CPU, bộ nhớ, dung lượng đĩa, số tiến trình, kết nối mạng và thời gian chạy. Nếu không có giới hạn, một tác vụ lỗi, vòng lặp vô hạn hoặc đầu vào độc hại có thể chiếm runner trong thời gian dài, làm hàng đợi CI/CD bị nghẽn, tăng chi phí hoặc ảnh hưởng đến job khác. Trên runner tự quản lý, tác động còn có thể lan sang máy chủ, dịch vụ nội bộ và workload dùng chung.

Giới hạn tài nguyên là một phần của ranh giới tin cậy. Mỗi job cần được cấp đủ tài nguyên để hoàn thành mục tiêu nhưng phải có trần sử dụng, thời hạn và cơ chế dừng rõ ràng. Việc đặt timeout đơn lẻ không giải quyết được mọi vấn đề: tiến trình con có thể tiếp tục chạy, file tạm có thể làm đầy đĩa, nhiều job có thể chạy đồng thời hoặc một tác vụ có thể liên tục tạo job mới. Cần kết hợp giới hạn CPU, memory, disk, process, network, concurrency, thời gian, quota và cleanup.

Bài học này trình bày cách thiết kế giới hạn tài nguyên cho runner và job, cách ngăn công việc chiếm dụng kéo dài, cách quan sát dấu hiệu bất thường và cách xác minh tài nguyên được giải phóng sau khi job kết thúc.

## 1. Mục tiêu bảo vệ tài nguyên runner

Một chính sách tài nguyên tốt cần đạt các mục tiêu:

- Một job không thể chiếm toàn bộ CPU, memory, disk hoặc process table của máy chủ.
- Job có thời hạn tối đa và bị dừng khi vượt quá giới hạn.
- Tiến trình con, container và tác vụ nền không tồn tại ngoài vòng đời job nếu không được cho phép.
- Job không tin cậy được cô lập khỏi runner và workload có quyền cao.
- Nhiều repository hoặc nhóm không thể tạo tải vô hạn lên pool runner dùng chung.
- Lỗi hoặc tác vụ bị hủy không để lại file tạm, container, volume, process hay network resource.
- Hệ thống có metric và log đủ để xác định job nào gây nghẽn.
- Tác vụ hợp lệ có thể chạy lại an toàn sau khi bị timeout hoặc hủy.

Các mục tiêu này cần được áp dụng ở nhiều lớp. Workflow đặt timeout và concurrency; runner hoặc container runtime áp giới hạn tài nguyên; hệ điều hành và orchestration cô lập tiến trình; nền tảng CI/CD quản lý quota và hàng đợi; hệ thống giám sát phát hiện bất thường.

Không dựa hoàn toàn vào việc người viết workflow tự giới hạn tài nguyên. Một workflow có thể bị sửa hoặc chạy mã từ pull request. Các giới hạn cứng nên được thực thi ở lớp runner, container hoặc scheduler mà job không thể tự nâng quyền để vô hiệu hóa.

## 2. Phân loại tài nguyên cần giới hạn

| Tài nguyên | Cách bị chiếm dụng | Hậu quả |
|---|---|---|
| CPU | Vòng lặp, compile song song quá mức, fuzzing không giới hạn | Job khác chậm, runner mất khả năng phục vụ |
| Memory | Build lớn, test rò rỉ bộ nhớ, xử lý dữ liệu không giới hạn | OOM kill, runner hoặc dịch vụ khác bị ảnh hưởng |
| Disk | Workspace, dependency, log, image layer, cache, artifact | Hết dung lượng, build thất bại, dịch vụ hệ thống bị gián đoạn |
| Inode | Tạo số lượng lớn file nhỏ hoặc thư mục | Không thể tạo file mới dù còn dung lượng byte |
| Process/PID | Fork bomb, worker không dừng, tiến trình con mồ côi | Hết PID, runner không thể tạo tiến trình mới |
| Network | Download/upload không giới hạn, retry dày, kết nối kéo dài | Bão hòa băng thông, cạn connection hoặc ảnh hưởng dịch vụ nội bộ |
| Thời gian | Job treo, chờ vô hạn, retry không giới hạn | Chiếm runner và kéo dài hàng đợi |
| Concurrency | Nhiều job cùng chạy, workflow tạo job liên tục | Quá tải pool và tăng chi phí |
| GPU hoặc thiết bị chuyên dụng | Job giữ thiết bị hoặc phân bổ quá nhiều tác vụ | Thiếu năng lực cho workload khác |
| Log và artifact | In output liên tục, tạo artifact rất lớn | Tăng chi phí lưu trữ, làm chậm giao diện và truyền dữ liệu |

Cần xem xét cả mức tiêu thụ tức thời và tích lũy. Một job dùng CPU cao trong thời gian ngắn có thể hợp lệ; hàng trăm job cùng làm vậy có thể làm nghẽn pool. Một file tạm nhỏ không nguy hiểm, nhưng hàng nghìn lần chạy không cleanup có thể làm đầy đĩa sau nhiều ngày.

## 3. Xác định ngân sách tài nguyên cho từng loại job

Không nên dùng cùng một cấu hình cho mọi workload. Job lint, unit test, build container, integration test, fuzzing và deploy có nhu cầu khác nhau.

Có thể xây dựng profile theo loại tác vụ:

| Profile | Tác vụ | Giới hạn cần chú ý |
|---|---|---|
| Lightweight | Lint, format, kiểm tra metadata | CPU và thời gian thấp; memory và disk nhỏ |
| Unit test | Test nhanh, kiểm tra logic | CPU/memory vừa; timeout cho từng suite |
| Build | Compile, package, tạo image | CPU/memory cao hơn; disk và cache có trần |
| Integration test | Chạy service phụ trợ, database, browser | Memory, PID, network, thời gian và cleanup container |
| Security scan | SAST, SCA, secret scan, image scan | CPU/memory/disk và giới hạn kích thước đầu vào |
| Fuzzing | Sinh và chạy nhiều test case | Thời gian, CPU, memory, dung lượng corpus và số worker |
| Release/publish | Ký và upload artifact | Network, disk tạm, thời gian; concurrency theo release |
| Deploy | Cập nhật môi trường đích | Timeout, số lần retry, concurrency theo service/environment |

Để xác định ngân sách ban đầu:

1. Đo mức sử dụng của job hợp lệ qua nhiều lần chạy đại diện.
2. Xác định mức thông thường và đỉnh sử dụng.
3. Cộng khoảng dự phòng cho biến động hợp lý.
4. Đặt giới hạn cứng cao hơn mức đỉnh đã quan sát nhưng thấp hơn ngưỡng gây ảnh hưởng đến runner.
5. Chạy thử với giới hạn mới và theo dõi timeout, OOM, throttling hoặc lỗi disk.
6. Điều chỉnh theo dữ liệu, không tăng giới hạn chỉ vì một lần chạy bất thường chưa được giải thích.

Ngân sách cần có chủ sở hữu và thời điểm rà soát. Khi build thay đổi lớn hoặc dependency tăng đáng kể, cần đánh giá lại. Không để profile build có quyền sử dụng tài nguyên vô hạn chỉ vì compile đôi khi chậm.

## 4. Giới hạn CPU và kiểm soát mức song song

CPU có thể bị chiếm dụng bởi vòng lặp, compile, test song song, scanner hoặc tiến trình con. Cần phân biệt giới hạn CPU cứng với trọng số chia sẻ:

- **CPU quota/limit:** giới hạn lượng CPU mà nhóm tiến trình được phép sử dụng trong một khoảng thời gian. Khi chạm trần, tiến trình bị throttling.
- **CPU shares/weight:** xác định mức ưu tiên tương đối khi nhiều nhóm cùng cạnh tranh CPU; không nhất thiết tạo ra trần tuyệt đối.
- **CPU affinity:** giới hạn tiến trình vào một tập CPU; hữu ích cho một số workload nhưng không thay thế quota.
- **Worker/concurrency limit:** giới hạn số luồng hoặc tiến trình mà công cụ tự tạo.

Một job chạy compiler với số worker bằng toàn bộ CPU có thể làm runner chậm, đặc biệt khi nhiều job cùng chạy. Cần cấu hình mức song song theo ngân sách được cấp thay vì để công cụ tự phát hiện toàn bộ CPU của máy host.

Các biện pháp:

- Đặt CPU quota ở container hoặc cgroup.
- Cấp CPU request/weight để scheduler phân bổ công bằng.
- Giới hạn số worker của compiler, test runner và scanner.
- Tránh chạy nhiều bước CPU-bound song song trong cùng job nếu không cần.
- Theo dõi CPU throttling, run queue và thời gian chờ.
- Dùng pool riêng cho tác vụ nặng hoặc có thời gian chạy dài.
- Giới hạn số job nặng chạy đồng thời trên cùng host.

CPU throttling có thể làm job hợp lệ vượt timeout. Nếu hiện tượng này xảy ra thường xuyên, cần xem xét ngân sách và mức concurrency tổng thể, không đơn giản tăng timeout vô hạn.

## 5. Giới hạn memory và ngăn OOM

Memory là tài nguyên cần giới hạn chặt vì một job có thể làm ảnh hưởng toàn bộ runner nếu dùng chung host. Các nguyên nhân thường gặp gồm memory leak, tải file lớn vào RAM, xử lý archive không giới hạn, test song song quá nhiều hoặc tiến trình con không dừng.

Biện pháp:

- Đặt memory limit cho container hoặc cgroup.
- Đặt request phù hợp để scheduler không xếp quá nhiều workload lên cùng node.
- Giới hạn số worker và kích thước batch trong test/build.
- Đặt giới hạn kích thước file đầu vào, archive và dữ liệu test.
- Theo dõi memory peak, OOM kill, swap và tốc độ tăng memory.
- Tránh cấp phát buffer theo kích thước do người dùng hoặc artifact cung cấp mà không kiểm tra.
- Đảm bảo tiến trình bị OOM không để lại workload nền hoặc trạng thái deploy không rõ ràng.

OOM kill có thể làm job thất bại đột ngột. Cần lưu metadata về job, container và thời điểm để xác định nguyên nhân. Không nên tự động retry vô hạn một job bị OOM vì mỗi lần chạy có thể tiếp tục tiêu thụ tài nguyên và tạo thêm tải.

Ví dụ Kubernetes Job có request và limit:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: ci-check
spec:
  activeDeadlineSeconds: 1800
  backoffLimit: 1
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: verify
          image: ci-runner-image
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
              ephemeral-storage: "2Gi"
            limits:
              cpu: "2"
              memory: "4Gi"
              ephemeral-storage: "6Gi"
~~~

Đây là cấu hình minh họa. Giá trị cần được hiệu chỉnh theo workload và năng lực node. Request giúp scheduler lập kế hoạch; limit là trần tài nguyên theo cơ chế Kubernetes và runtime. Cần theo dõi OOMKilled, eviction và tình trạng node.

## 6. Giới hạn disk, inode và dung lượng tạm

Runner thường tích lũy dữ liệu ở workspace, dependency cache, container layer, test report, log, artifact và thư mục tạm. Hết dung lượng có thể khiến job thất bại và ảnh hưởng cả dịch vụ hệ điều hành.

Cần giới hạn:

- Dung lượng workspace cho mỗi job.
- Dung lượng ephemeral storage của container hoặc pod.
- Kích thước cache và thời gian lưu.
- Kích thước log và artifact.
- Dung lượng image layer và build cache.
- Số inode hoặc số lượng file nếu hệ thống hỗ trợ quota.
- Dung lượng thư mục tạm và dữ liệu test.

Các biện pháp:

1. Dùng workspace riêng theo job và xóa sau khi hoàn tất.
2. Giới hạn kích thước artifact và chỉ upload file cần thiết.
3. Dùng cache có key và retention rõ ràng; không lưu toàn bộ workspace.
4. Đặt quota cho build cache và dọn cache theo chính sách.
5. Giới hạn kích thước archive trước khi giải nén.
6. Phát hiện archive có tỷ lệ nén bất thường hoặc số lượng entry quá lớn.
7. Theo dõi dung lượng byte và inode.
8. Đặt ngưỡng cảnh báo trước khi volume gần đầy.
9. Không để log verbose hoặc test output không giới hạn.
10. Dùng volume tạm thời và hủy sau job nếu dữ liệu không cần giữ.

Không chỉ kiểm tra dung lượng trống. Một runner có thể còn nhiều GB nhưng hết inode do tạo hàng triệu file nhỏ. Cần theo dõi cả hai loại giới hạn nếu hệ thống file hỗ trợ.

## 7. Giới hạn số tiến trình và ngăn fork bomb

Một job có thể tạo rất nhiều tiến trình hoặc để lại tiến trình con chạy nền. Điều này có thể làm cạn PID, tăng context switching hoặc khiến runner không thể khởi tạo bước mới.

Biện pháp:

- Đặt PID limit ở container/cgroup.
- Giới hạn process count hoặc job object tương đương trên Windows.
- Không cho job không tin cậy quyền quản trị host hoặc quyền thoát khỏi container.
- Theo dõi số tiến trình và cây tiến trình của mỗi job.
- Dừng toàn bộ process group hoặc container khi job kết thúc.
- Không chỉ kết thúc tiến trình shell cha; cần xác minh tiến trình con đã dừng.
- Hạn chế quyền tạo namespace hoặc thay đổi cgroup nếu không cần.
- Dùng runner tạm thời cho workload có mức tin cậy thấp.

PID limit giúp giới hạn số tiến trình nhưng không thay thế cô lập. Nếu nhiều job dùng chung user hoặc namespace, cần đảm bảo một job không thể điều khiển tiến trình của job khác.

Trên Windows, có thể dùng Job Objects để nhóm tiến trình và áp giới hạn tài nguyên, đồng thời cấu hình hành vi kết thúc toàn bộ nhóm khi job bị dừng. Cần kiểm thử agent runner thực sự gắn mọi tiến trình con vào job object; nếu tiến trình có thể thoát nhóm, giới hạn sẽ không bao phủ đầy đủ.

## 8. Giới hạn network và quyền truy cập dịch vụ

Job có thể chiếm băng thông bằng download/upload lớn, tạo quá nhiều kết nối hoặc retry liên tục. Với runner trong mạng nội bộ, một job bị xâm nhập còn có thể dùng network để quét hoặc truy cập dịch vụ không liên quan.

Kiểm soát cần kết hợp giới hạn tài nguyên và chính sách mạng:

- Giới hạn egress theo domain, IP range hoặc service cần thiết.
- Dùng proxy hoặc gateway có rate limit và audit khi phù hợp.
- Đặt timeout cho kết nối, DNS, download và upload.
- Giới hạn kích thước tải về và tải lên.
- Cấu hình retry với backoff và số lần tối đa.
- Hạn chế số kết nối đồng thời tới registry và dịch vụ nội bộ.
- Không cho runner không tin cậy truy cập metadata endpoint hoặc mạng quản trị nếu không cần.
- Dùng network namespace hoặc network policy theo pool runner.
- Theo dõi băng thông, số kết nối, lỗi DNS và request rate.

Không nên mở toàn bộ mạng nội bộ chỉ để một job tải dependency. Xác định endpoint cần thiết, dùng mirror hoặc registry được phê duyệt và chặn truy cập ngoài phạm vi. Với job xử lý pull request từ fork, egress cần được xem xét kỹ vì mã có thể cố gửi dữ liệu ra ngoài.

## 9. Đặt timeout ở nhiều lớp

Timeout ngăn job chờ vô hạn hoặc chiếm runner quá lâu. Một timeout tổng thể ở workflow chưa đủ nếu một bước có thể treo, một lệnh có thể retry mãi hoặc một container có thể tiếp tục chạy sau khi job kết thúc.

Nên đặt các giới hạn riêng:

| Lớp | Mục tiêu |
|---|---|
| Queue deadline | Giới hạn thời gian job chờ runner trước khi hết hạn hoặc được cảnh báo |
| Job timeout | Giới hạn tổng thời gian thực thi job |
| Step timeout | Giới hạn lệnh hoặc bước có nguy cơ treo |
| Network timeout | Giới hạn thời gian kết nối, đọc và ghi |
| Test timeout | Giới hạn suite hoặc test case riêng |
| Build timeout | Giới hạn compile, package và tạo image |
| Deployment timeout | Giới hạn rollout và chờ health check |
| Cleanup timeout | Giới hạn thời gian dọn tài nguyên sau khi dừng |
| Cancellation grace period | Cho tiến trình thời gian kết thúc an toàn trước khi bị kill cưỡng bức |

Timeout cần dựa trên thời gian chạy bình thường và có khoảng dự phòng. Đặt quá ngắn làm gián đoạn công việc hợp lệ; đặt quá dài làm giảm khả năng phát hiện job treo. Theo dõi percentile thời gian chạy và tách thời gian chờ queue khỏi thời gian thực thi để chẩn đoán đúng vấn đề.

Ví dụ cấu hình job timeout ở mức workflow:

~~~yaml
jobs:
  verify:
    timeout-minutes: 30
    steps:
      - name: Unit tests
        timeout-minutes: 15
        run: ./scripts/test.sh
~~~

Cú pháp và hỗ trợ timeout theo step phụ thuộc nền tảng CI/CD. Nếu nền tảng không hỗ trợ timeout riêng cho step, dùng timeout của hệ điều hành hoặc công cụ bao quanh lệnh và bảo đảm tín hiệu dừng được truyền đến toàn bộ process tree.

## 10. Hủy job và dọn tiến trình con đúng cách

Khi timeout hoặc người vận hành hủy workflow, runner cần dừng toàn bộ tác vụ liên quan. Chỉ dừng shell cha có thể để lại tiến trình con, container, service test hoặc download tiếp tục chạy.

Một cơ chế dừng tốt gồm:

1. Gửi tín hiệu graceful shutdown cho tiến trình hoặc process group.
2. Cho một khoảng thời gian ngắn để tiến trình đóng file, lưu trạng thái cần thiết và giải phóng lock.
3. Kết thúc cưỡng bức tiến trình còn lại sau grace period.
4. Dừng container và sidecar do job tạo.
5. Thu hồi credential và session của job nếu nền tảng hỗ trợ.
6. Xóa workspace, file tạm và volume theo chính sách.
7. Xác nhận process tree và tài nguyên đã biến mất.
8. Ghi kết quả cleanup và nguyên nhân hủy.

Cleanup cần chạy trong đường thành công, lỗi, timeout và cancellation. Tuy nhiên, cleanup trong shell trap không bảo đảm chạy khi máy host mất điện, agent bị kill hoặc tiến trình bị OOM. Vì vậy, cần có garbage collector hoặc tác vụ dọn dẹp độc lập ở lớp runner/orchestrator để phát hiện tài nguyên mồ côi.

Không dùng lệnh kill rộng theo tên tiến trình trên runner dùng chung vì có thể dừng nhầm job khác. Gắn tiến trình và container với job ID, cgroup, namespace hoặc Job Object để chỉ dừng đúng phạm vi.

## 11. Giới hạn concurrency và chống quá tải hàng đợi

Một workflow hợp lệ vẫn có thể làm quá tải nền tảng nếu tạo quá nhiều job cùng lúc. Concurrency cần được giới hạn ở nhiều cấp:

- Theo repository: tránh một dự án tạo toàn bộ tải lên pool.
- Theo branch hoặc workflow: tránh nhiều lần chạy trùng cùng một thay đổi.
- Theo service/environment: tránh hai lần deploy đồng thời.
- Theo nhóm hoặc tenant: chia sẻ năng lực công bằng.
- Theo runner pool: giới hạn tổng số job nặng hoặc job không tin cậy.
- Toàn nền tảng: giữ đủ capacity cho tác vụ quan trọng và vận hành.

Có thể dùng hàng đợi với giới hạn số job chạy, giới hạn pending job và chính sách ưu tiên. Khi vượt quota, hệ thống nên xếp hàng, từ chối có kiểm soát hoặc báo rõ lý do, thay vì để runner tự quá tải.

Ví dụ cấu hình concurrency dạng khái niệm:

~~~yaml
concurrency:
  group: repository-workflow-ref
  cancel-in-progress: true
~~~

Cấu hình trên minh họa ý tưởng chỉ giữ một lần chạy đang hoạt động cho cùng nhóm khóa và hủy lần cũ khi có lần mới. Không áp dụng cancel-in-progress cho mọi workflow: release, migration hoặc deploy có thể cần chạy đến trạng thái an toàn trước khi thay thế. Chọn khóa concurrency theo mục tiêu và bảo đảm tác vụ có thể hủy an toàn.

## 12. Quota, fairness và bảo vệ trước lạm dụng

Quota giúp phân bổ năng lực và ngăn một repository hoặc người dùng chiếm phần lớn runner pool. Có thể áp dụng:

- Số job đồng thời tối đa theo repository hoặc nhóm.
- Số job pending tối đa.
- Tổng CPU/memory được phép dùng theo tenant.
- Giới hạn phút runner hoặc chi phí theo chu kỳ.
- Giới hạn số lần chạy workflow trong một khoảng thời gian.
- Rate limit cho manual trigger và API tạo workflow.
- Giới hạn kích thước artifact, log, cache và dữ liệu tải lên.
- Ưu tiên riêng cho pipeline release hoặc xử lý sự cố.

Fairness không có nghĩa mọi job có cùng mức ưu tiên. Cần phân loại workload quan trọng, workload thử nghiệm và workload không tin cậy. Tuy nhiên, không để một nhóm có thể chiếm toàn bộ capacity bằng cách tạo nhiều job nhỏ hoặc retry liên tục.

Khi áp dụng quota, cần có cơ chế ngoại lệ được phê duyệt và hết hạn. Không tạo bypass vĩnh viễn cho nhóm thường xuyên vượt quota; thay vào đó, đánh giá nhu cầu tài nguyên và điều chỉnh kiến trúc hoặc năng lực pool.

## 13. Tách runner pool theo mức tin cậy và đặc tính workload

Một pool runner duy nhất phục vụ mọi loại job có thể tạo ra noisy neighbor và rủi ro lan truyền. Nên tách pool theo mức tin cậy và nhu cầu:

| Pool | Workload | Kiểm soát |
|---|---|---|
| Untrusted PR | Pull request từ fork hoặc mã chưa review | Runner tạm thời, không secret, network hạn chế, quota thấp |
| General CI | Lint, unit test, build thông thường | Quota theo job, concurrency và cleanup |
| Heavy build | Compile lớn, container build, security scan nặng | Host phù hợp, giới hạn CPU/memory/disk, queue riêng |
| Release | Ký và publish artifact | Chỉ workflow được bảo vệ, credential riêng, audit tăng cường |
| Deployment | Deploy staging/production | Network và identity theo môi trường, approval, concurrency theo service |

Không để job không tin cậy chạy trên cùng host hoặc cùng user với job có quyền ký, publish hoặc deploy nếu chưa có ranh giới cô lập đủ mạnh. Runner tạm thời giúp giảm tồn dư nhưng vẫn cần giới hạn tài nguyên trong thời gian job hoạt động.

Pool chuyên dụng có thể làm giảm hiệu suất sử dụng nếu quá phân mảnh. Theo dõi utilization và hàng đợi để điều chỉnh kích thước pool, nhưng giữ nguyên ranh giới tin cậy và giới hạn tài nguyên.

## 14. Giới hạn đầu vào có thể tạo tải bất thường

Một số tác vụ tiêu thụ tài nguyên lớn do đầu vào bất thường. Ví dụ:

- Archive có tỷ lệ nén cực cao hoặc chứa hàng triệu entry.
- Repository có lịch sử rất lớn hoặc submodule lồng nhau.
- Dependency script tạo tiến trình hoặc tải dữ liệu không giới hạn.
- Test tạo dữ liệu ngẫu nhiên không có giới hạn.
- Scanner phân tích file quá lớn hoặc định dạng phức tạp.
- Artifact upload không có giới hạn kích thước.
- Log flood tạo hàng GB output.
- Retry loop gọi API liên tục.

Biện pháp:

- Đặt giới hạn kích thước request, file, archive và artifact.
- Kiểm tra số lượng entry trước khi giải nén.
- Dùng timeout và giới hạn tài nguyên cho bước xử lý dữ liệu.
- Hạn chế số lần retry và dùng backoff.
- Giới hạn số worker và độ sâu xử lý đệ quy.
- Chỉ checkout lịch sử cần thiết khi không ảnh hưởng yêu cầu kiểm tra.
- Dùng registry/mirror có cache và rate limit.
- Giới hạn output log và lưu phần cần thiết cho chẩn đoán.
- Chặn định dạng hoặc nguồn đầu vào không cần thiết.

Đầu vào lớn không nhất thiết độc hại; có thể là thay đổi hợp lệ của dự án. Hãy thiết lập giới hạn dựa trên nhu cầu và cung cấp đường nâng quota có kiểm soát khi dự án có lý do chính đáng.

## 15. Cleanup workspace, cache, container và tài nguyên mồ côi

Cleanup là phần của chính sách tài nguyên, không phải thao tác phụ sau build. Cần biết tài nguyên nào do job tạo và ai chịu trách nhiệm thu hồi.

Danh sách cần kiểm tra:

- Workspace và thư mục checkout.
- File tạm, credential file và socket.
- Container, pod, sidecar và network namespace.
- Volume, mount, loop device và disk image.
- Process, process group và service nền.
- Cache và build cache.
- Artifact tạm chưa được publish.
- Port, lock file và tài nguyên test.
- Credential, session token và runner registration.
- Log hoặc dump có thời hạn lưu.

Gắn nhãn hoặc metadata job ID cho tài nguyên để cleanup có thể xác định đúng chủ sở hữu. Tài nguyên không có owner hoặc thuộc job đã kết thúc cần được xử lý theo TTL. Với tài nguyên production hoặc dữ liệu cần giữ, phải có chính sách riêng, không xóa chỉ dựa vào tuổi.

Tác vụ dọn dẹp định kỳ nên có chế độ quan sát trước khi xóa, log về đối tượng được chọn và giới hạn phạm vi. Không chạy cleanup bằng lệnh xóa rộng có thể ảnh hưởng job đang hoạt động.

## 16. Quan sát và phát hiện công việc chiếm dụng kéo dài

Cần kết hợp metric ở cấp host, runner, container, job và workflow để biết nguồn gây tải.

| Chỉ số | Ý nghĩa | Dấu hiệu cần xem xét |
|---|---|---|
| CPU usage/throttling | Mức dùng CPU và thời gian bị giới hạn | Một job liên tục chạm quota hoặc nhiều job cùng tranh CPU |
| Memory peak/OOM | Đỉnh bộ nhớ và sự kiện OOM | Memory tăng liên tục, OOM lặp lại |
| Disk/inode usage | Dung lượng và số inode | Workspace/cache tăng không giảm |
| PID/process count | Số tiến trình theo job | Process count tăng bất thường hoặc không giảm sau hủy |
| Network bytes/connections | Băng thông và kết nối | Upload/download lớn, retry hoặc kết nối kéo dài |
| Job duration | Thời gian thực thi | Vượt percentile bình thường hoặc chạy lâu không tiến triển |
| Queue wait | Thời gian chờ runner | Queue tăng dù số job hợp lệ không đổi |
| Cancellation latency | Thời gian từ yêu cầu hủy đến khi dừng | Process tiếp tục tồn tại sau cancel |
| Runner utilization | Mức sử dụng pool | Một pool luôn đầy hoặc có host bị lệch tải |
| Orphan resources | Container/file/volume không gắn job đang hoạt động | Tài nguyên tồn tại sau khi run kết thúc |

Thiết lập cảnh báo theo ngưỡng và xu hướng. Một job build nặng có thể sử dụng CPU cao nhưng tiến triển bình thường; cần kết hợp CPU với thời gian, log tiến độ và trạng thái process. Một job treo có thể dùng ít CPU nhưng giữ lock, network connection hoặc runner slot. Không chỉ cảnh báo theo CPU.

## 17. Xử lý job treo hoặc vượt giới hạn

Khi job vượt timeout hoặc quota, quy trình cần nhất quán:

1. Ghi nhận job ID, repository, actor, trigger, runner, thời gian bắt đầu và tài nguyên đang dùng.
2. Xác định job có đang thực hiện thao tác không thể ngắt an toàn hay không, đặc biệt với deploy và migration.
3. Gửi cancellation hoặc timeout signal theo cơ chế nền tảng.
4. Chờ grace period có giới hạn để tiến trình kết thúc an toàn.
5. Dừng process tree, container hoặc pod còn tồn tại.
6. Thu hồi credential và session theo khả năng hệ thống.
7. Cleanup workspace, volume và cache tạm.
8. Xác nhận runner trở về trạng thái sẵn sàng và tài nguyên đã được giải phóng.
9. Ghi nguyên nhân: timeout, quota, OOM, disk full, network stall hay cancellation.
10. Quyết định có cho phép retry hay cần sửa workflow/đầu vào trước.

Không tự động retry job bị hủy do vượt quota mà không giới hạn số lần. Retry có thể tạo vòng lặp làm tải tăng thêm. Với deploy hoặc migration, cần kiểm tra trạng thái hệ thống đích trước khi chạy lại để tránh thực hiện thao tác hai lần.

## 18. Ví dụ cấu hình giới hạn runner

### 18.1 Docker container

Một runner hoặc job container có thể được giới hạn CPU, memory và PID:

~~~bash
docker run --rm \
  --cpus=2 \
  --memory=4g \
  --memory-swap=4g \
  --pids-limit=256 \
  --network=ci-job-network \
  ci-runner-image
~~~

Các giá trị chỉ là ví dụ. Cần đặt CPU và memory theo profile workload; giới hạn PID phải đủ cho công cụ hợp lệ nhưng chặn việc tạo tiến trình không kiểm soát. Network nên là mạng riêng có policy egress. Cần xác minh container runtime và host thực sự áp dụng các giới hạn này, đồng thời cleanup container và volume khi job kết thúc.

### 18.2 Kubernetes Job

Kubernetes có thể đặt requests, limits, active deadline và số lần retry. Ví dụ ở phần memory cho thấy cấu hình tài nguyên; các trường bổ sung có thể gồm:

~~~yaml
spec:
  activeDeadlineSeconds: 1800
  backoffLimit: 1
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: verify
          image: ci-runner-image
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              cpu: "2"
              memory: "4Gi"
~~~

Đặt deadline cho toàn Job để ngăn workload chạy vô hạn. Với CronJob, có thể dùng concurrencyPolicy phù hợp để tránh các lần chạy định kỳ chồng lấn. Cần xác minh pod bị kết thúc, volume tạm được thu hồi và không còn process hoặc tài nguyên mồ côi.

### 18.3 Workflow timeout và concurrency

Một workflow CI có thể đặt timeout cho job và giới hạn concurrency theo repository/ref. Cần lựa chọn chính sách hủy theo tính chất tác vụ. Kiểm tra mã thường có thể hủy lần chạy cũ khi commit mới đến; release, deploy và migration cần cơ chế dừng an toàn và kiểm tra trạng thái trước khi chạy lại.

Ví dụ cấu hình:

~~~yaml
jobs:
  test:
    timeout-minutes: 30
    steps:
      - name: Run tests
        timeout-minutes: 20
        run: ./scripts/test.sh

concurrency:
  group: ci-checks
  cancel-in-progress: true
~~~

Đây là ví dụ khái niệm; cú pháp và phạm vi concurrency phụ thuộc nền tảng. Nhóm khóa thực tế nên bao gồm định danh repository, workflow và ref phù hợp. Không dùng cùng một group cho các tác vụ không được phép hủy lẫn nhau.

## 19. Những sai lầm thường gặp

- **Chỉ đặt timeout tổng:** tiến trình con hoặc container vẫn tiếp tục chạy sau khi job kết thúc.
- **Chỉ dùng CPU shares:** không có trần tuyệt đối khi một job cần bị giới hạn.
- **Không đặt memory limit:** một job có thể gây OOM trên toàn host.
- **Chỉ theo dõi dung lượng byte:** bỏ qua inode và số lượng file.
- **Không giới hạn PID:** script có thể tạo quá nhiều tiến trình.
- **Dùng runner dùng chung cho mã không tin cậy và release:** tăng nguy cơ noisy neighbor và truy cập chéo.
- **Retry vô hạn:** làm sự cố hoặc quá tải trầm trọng hơn.
- **Hủy shell cha nhưng không dừng process tree:** để lại tiến trình nền và tài nguyên mồ côi.
- **Cleanup chỉ chạy khi thành công:** bỏ sót lỗi, timeout, cancel và mất agent.
- **Dùng concurrency không phù hợp:** hủy nhầm release hoặc cho phép deploy đồng thời.
- **Không giới hạn log và artifact:** tạo tải disk và chi phí lưu trữ ngoài dự kiến.
- **Không đo queue và cancellation latency:** không biết runner đang nghẽn ở đâu.
- **Cho phép job tự nâng giới hạn:** làm vô hiệu hóa chính sách tài nguyên ở lớp workflow.
- **Không kiểm tra sau khi thay đổi giới hạn:** job hợp lệ bị OOM hoặc timeout liên tục.

## 20. Tiêu chí hoàn thành một vòng bảo vệ tài nguyên runner

Một runner pool hoặc workflow có thể được xem là có kiểm soát tài nguyên khi:

1. Mỗi loại job có profile tài nguyên và chủ sở hữu rõ ràng.
2. CPU, memory, disk, inode và PID có giới hạn ở lớp runner/container/orchestrator.
3. Network và kích thước đầu vào được giới hạn theo nhu cầu.
4. Job, step, network call và cleanup có timeout phù hợp.
5. Concurrency và quota được áp dụng theo repository, nhóm, pool và môi trường.
6. Workload không tin cậy được cô lập khỏi runner có quyền cao.
7. Cancellation dừng toàn bộ process tree và thu hồi tài nguyên.
8. Cleanup xử lý cả success, failure, timeout, cancellation và agent failure.
9. Có metric cho resource usage, queue, OOM, throttling, disk, PID và orphan resource.
10. Retry có giới hạn và không lặp lại thao tác không an toàn.
11. Kiểm thử chứng minh job vượt giới hạn bị dừng và job khác không bị ảnh hưởng.
12. Có quy trình xem xét ngoại lệ và điều chỉnh quota dựa trên bằng chứng.

Nếu chưa thể áp dụng giới hạn cứng ở một lớp, hãy ghi rõ khoảng trống, phạm vi ảnh hưởng và biện pháp bù trừ. Không xem cảnh báo giám sát là thay thế cho giới hạn thực thi khi một job có thể làm cạn tài nguyên trước khi người vận hành phản ứng.

## 21. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ thiết kế giới hạn tài nguyên và vận hành runner:

- **Docker documentation – Resource constraints:** cách giới hạn CPU, memory và tài nguyên container.
- **Kubernetes documentation – Resource Management for Pods and Containers:** requests, limits và quản lý tài nguyên.
- **Kubernetes documentation – Jobs và CronJobs:** deadline, retry và chính sách chạy định kỳ.
- **GitHub Actions documentation – Workflow syntax:** timeout, concurrency và giới hạn workflow.
- **Linux cgroup documentation:** cơ chế kiểm soát tài nguyên tiến trình.
- **NIST SP 800-53 Rev. 5:** các kiểm soát về capacity, availability, audit và bảo vệ hệ thống.
- **OWASP CI/CD Security Cheat Sheet:** rủi ro và biện pháp bảo vệ runner, pipeline và workload.

Cú pháp và hành vi giới hạn phụ thuộc hệ điều hành, container runtime, orchestrator và nhà cung cấp CI/CD. Hãy kiểm tra tài liệu phiên bản đang dùng, xác minh giới hạn ở lớp thực thi và thử nghiệm cả đường timeout, OOM, cancellation lẫn cleanup. Mục tiêu là giữ cho mỗi job nằm trong ngân sách được phép và bảo đảm runner trở lại trạng thái sạch sau khi công việc kết thúc.
