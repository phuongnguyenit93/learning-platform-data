# Tách nhóm máy chạy theo mức tin cậy và mức đặc quyền

Runner là nơi workflow thực thi mã, script build, dependency, công cụ kiểm thử và lệnh triển khai. Một runner có thể truy cập workspace, cache, mạng nội bộ, secret hoặc credential được cấp cho job. Vì vậy, nếu nhiều loại workload có mức tin cậy khác nhau cùng chạy trên một nhóm runner, ranh giới giữa chúng rất dễ bị phá vỡ.

Ví dụ, một pull request từ fork có thể chạy script do người đóng góp kiểm soát. Nếu job đó chạy trên cùng máy hoặc cùng pool với job phát hành production, mã chưa tin cậy có thể tìm cách đọc dữ liệu còn sót lại, khai thác cấu hình host, đầu độc cache hoặc tiếp cận credential mà job đặc quyền sử dụng. Việc phân biệt job bằng label như `trusted` và `untrusted` không đủ nếu cả hai label vẫn trỏ đến cùng một máy, cùng network và cùng danh tính có quyền cao.

Cần phân nhóm runner theo **mức tin cậy của mã được thực thi** và **mức đặc quyền mà job cần sử dụng**. Nhóm runner phải có ranh giới thực tế về máy, danh tính, network, secret, cache và quyền truy cập control plane. Một job chỉ được đưa vào nhóm đáp ứng được mức cô lập và quyền cần thiết của nó.

Bài học này hướng dẫn phân loại workload, thiết kế runner group, kiểm soát quyền lập lịch, cô lập máy và dữ liệu, quản lý danh tính, vận hành và kiểm thử ranh giới giữa các nhóm. Trọng tâm là bảo vệ toàn bộ pipeline CI/CD từ mã nguồn và workflow đến runner, dependency, secret và artifact phát hành.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân loại job theo nguồn mã, mức tin cậy và quyền mà job cần sử dụng.
- Thiết kế các nhóm runner riêng cho mã chưa tin cậy, build nội bộ, phát hành và triển khai production.
- Phân biệt runner group authorization với runner label và điều kiện chọn máy trong workflow.
- Chọn mức cô lập phù hợp giữa job, VM, host, network, workspace và cache.
- Ngăn credential, secret, dữ liệu và artifact rò rỉ giữa các nhóm runner.
- Thiết lập quyền tối thiểu, quy trình quản trị, cập nhật image và giám sát runner.
- Kiểm thử rằng workload ở nhóm ít tin cậy không thể chạy trên hoặc truy cập tài nguyên của nhóm đặc quyền.

## 1. Vì sao cần tách runner theo mức tin cậy

### Runner là một ranh giới thực thi

Runner không chỉ là nơi nhận lệnh từ control plane. Nó tải mã nguồn, khởi chạy tiến trình, cài dependency, chạy test, tạo artifact và có thể nhận token để truy cập dịch vụ bên ngoài. Trong quá trình đó, mã được thực thi có thể đọc những gì tài khoản job được phép đọc và tác động đến những gì host hoặc network cho phép.

Một job build có thể thực thi script trong repository, package lifecycle hook, Makefile, Dockerfile hoặc plugin build. Một job kiểm thử có thể chạy mã do pull request thay đổi. Một job deploy có thể có quyền cập nhật production. Nếu các job này dùng chung runner lâu dài, workspace hoặc credential, mã ở job ít tin cậy có thể tác động đến job có quyền cao hơn.

Các đường tấn công thường gặp gồm:

- Đọc file, biến môi trường, process argument hoặc credential còn sót lại từ job trước.
- Khai thác daemon, socket, mount hoặc quyền host mà runner cung cấp.
- Đầu độc cache, thư mục công cụ hoặc dependency dùng chung để mã độc chạy ở job tiếp theo.
- Lợi dụng network access của runner để truy cập service nội bộ hoặc metadata endpoint.
- Chiếm runner rồi dùng registration credential, runner token hoặc quyền máy để tác động đến control plane.
- Thay đổi artifact, báo cáo hoặc kết quả kiểm thử trước khi job phát hành sử dụng.

### Tách nhóm giúp giới hạn phạm vi ảnh hưởng

Khi runner được phân nhóm đúng, một job từ nguồn chưa tin cậy chỉ có thể tác động đến nhóm tài nguyên được thiết kế cho mức rủi ro đó. Job build nội bộ không có quyền triển khai production. Job deploy chỉ nhận artifact đã được xác minh và có danh tính riêng. Sự cố ở một pool không tự động mở đường sang pool khác.

Tách nhóm cũng giúp áp dụng các chính sách khác nhau về:

- Nguồn repository và workflow được phép chạy.
- Quyền token, secret và workload identity.
- Network egress và kết nối đến hệ thống nội bộ.
- Hình ảnh máy, quyền quản trị host và khả năng truy cập Docker socket.
- Cache, workspace, artifact tạm và dữ liệu lưu trữ.
- Thời hạn tồn tại của máy và cách làm sạch sau job.
- Người quản trị, người phê duyệt và log cần lưu.

## 2. Phân loại workload trước khi tạo nhóm runner

Không nên bắt đầu bằng việc tạo nhiều nhóm máy theo tên đội rồi gán job vào đó. Hãy phân loại theo **nguồn mã**, **mức tin cậy**, **quyền cần dùng** và **tác động nếu job bị chiếm quyền**.

### Các mức tin cậy tham khảo

| Nhóm workload | Nguồn mã và điều kiện | Quyền thường cần | Runner phù hợp |
|---|---|---|---|
| Kiểm tra mã chưa tin cậy | Pull request từ fork, branch chưa review, input từ bên ngoài | Đọc mã cần thiết, chạy test; không có secret production | Runner tạm thời, cô lập mạnh, network hạn chế |
| Build và test nội bộ | Revision đã qua kiểm soát theo chính sách repository | Đọc source/dependency, ghi artifact build vào namespace riêng | Pool build riêng, runner tạm thời hoặc được làm sạch mạnh |
| Quét và kiểm chứng artifact | Artifact bất biến từ build đã định danh | Đọc artifact, đọc metadata/provenance, gửi kết quả scan | Pool scan riêng, quyền chỉ đọc |
| Ký và phát hành | Workflow phát hành được bảo vệ, artifact đã qua security gate | Ký hoặc ghi artifact trong namespace phát hành | Pool release cô lập, identity riêng và quyền ký hạn chế |
| Triển khai staging | Artifact đã xác minh, yêu cầu deploy hợp lệ | Đọc artifact theo digest, cập nhật tài nguyên staging | Pool staging riêng, role chỉ có quyền staging |
| Triển khai production | Workflow được bảo vệ, approval hợp lệ, digest và provenance đạt | Triển khai dịch vụ production được chỉ định | Pool production riêng, identity ngắn hạn và network giới hạn |
| Quản trị nền tảng runner | Thay image, cập nhật runner, quản lý registration và policy | Quyền quản trị runner/control plane | Môi trường quản trị riêng; không chạy mã ứng dụng tùy ý |

Các mức trên là mô hình tham khảo. Tổ chức có thể gộp hoặc chia nhóm tùy nền tảng và rủi ro, nhưng cần chứng minh được ranh giới tin cậy và quyền giữa chúng.

### Phân loại theo workflow và trigger, không chỉ repository

Một repository có thể chứa cả mã do người ngoài đề xuất và workflow phát hành production. Vì vậy, không thể mặc định toàn bộ repository đều đáng tin. Cùng một repository có thể cần:

- Job pull request chạy trên runner ít tin cậy.
- Job sau khi hợp nhất chạy trên pool build nội bộ.
- Job release chỉ chạy từ workflow/ref được bảo vệ.
- Job deploy production yêu cầu environment approval và workload identity riêng.

Một workflow reusable cũng cần được xem xét theo nguồn và revision thực tế. Nếu workflow dùng chung có thể được sửa bởi contributor ít tin cậy, không đưa nó vào nhóm runner đặc quyền chỉ vì repository gọi workflow đó là repository nội bộ.

### Đánh giá đặc quyền thực tế

Với mỗi job, liệt kê quyền mà tiến trình có thể sử dụng:

- Quyền trên repository, package registry và artifact store.
- Secret và token có thể đọc được.
- Workload identity hoặc role cloud có thể nhận.
- Network route đến dịch vụ nội bộ, metadata endpoint và control plane.
- Quyền trên host, container runtime, filesystem và thiết bị.
- Quyền ghi cache, workspace hoặc dữ liệu dùng chung.
- Khả năng thay đổi runner, workflow, policy hoặc môi trường triển khai.

Mức tin cậy của mã và mức đặc quyền của job là hai chiều khác nhau. Mã nội bộ đã review vẫn có thể bị lỗi hoặc phụ thuộc độc hại. Một job không có secret nhưng có thể truy cập network nội bộ cũng có thể gây tác động lớn. Hãy dùng cả hai chiều khi quyết định nhóm runner.

## 3. Thiết kế các nhóm runner và ranh giới quyền

### Ví dụ kiến trúc phân nhóm

```mermaid
flowchart TB
    subgraph LOW["Nhóm ít tin cậy"]
      PR["Pull request / mã chưa review"] --> L["Ephemeral PR runners"]
      L --> LR["Test và kiểm tra cơ bản"]
    end
    subgraph BUILD["Nhóm build nội bộ"]
      SRC["Revision đã được chấp nhận"] --> B["Build runners"]
      B --> BA["Artifact build theo digest"]
    end
    subgraph VERIFY["Nhóm kiểm chứng"]
      BA --> S["Scan / provenance verification"]
      S --> G["Security gate"]
    end
    subgraph RELEASE["Nhóm phát hành"]
      G --> R["Release/signing runners"]
      R --> RA["Artifact phát hành đã ký"]
    end
    subgraph PROD["Nhóm production"]
      RA --> A["Approval và deploy runners"]
      A --> P["Production"]
    end
    L -. "Không có route/credential" .-> R
    L -. "Không có route/credential" .-> A
```

Sơ đồ cho thấy đường đi của artifact và quyết định phát hành. Runner ít tin cậy không cần truy cập pool release hoặc production. Artifact đi qua các bước build, kiểm chứng và phê duyệt; job production chỉ nhận quyền khi các điều kiện đã được đáp ứng.

### Quy tắc phân nhóm

- Tách runner theo trust tier và môi trường đích; không chỉ theo hệ điều hành hoặc kích thước máy.
- Dùng pool riêng cho workload có quyền đọc secret, ký artifact, ghi registry phát hành hoặc triển khai.
- Không chạy mã pull request chưa tin cậy trên pool có credential hoặc network production.
- Không tái sử dụng máy đã chạy mã chưa tin cậy cho job có quyền cao hơn nếu chưa có cơ chế tái tạo host đáng tin cậy.
- Tách nhóm quản trị runner khỏi nhóm thực thi workflow ứng dụng.
- Giới hạn repository và workflow được phép sử dụng từng runner group.
- Giữ số lượng runner group đủ nhỏ để quản trị được nhưng đủ tách biệt cho các ranh giới rủi ro thực tế.

### Runner label không phải ranh giới bảo mật

Label như `linux`, `x64`, `trusted` hoặc `production` chủ yếu giúp workflow chọn runner phù hợp. Nếu người dùng có thể tự đặt label hoặc chọn label mà không bị giới hạn quyền truy cập, label không chứng minh workload được phép dùng nhóm máy đó.

Cần phân biệt:

- **Runner group authorization:** xác định repository hoặc workflow nào được phép sử dụng nhóm runner.
- **Runner labels:** chọn máy trong nhóm theo hệ điều hành, kiến trúc hoặc khả năng.
- **Workflow condition:** quyết định job có được chạy dựa trên event, branch, approval hoặc kết quả gate.
- **Host/network isolation:** giới hạn những gì tiến trình có thể truy cập sau khi đã được lập lịch.

Các lớp này bổ trợ nhau. Không thay thế runner group authorization bằng một label có tên nghe có vẻ an toàn. Không dựa vào điều kiện `if` trong workflow nếu contributor có thể sửa điều kiện đó trong revision chưa được tin cậy.

### Ví dụ chọn runner group

Với nền tảng hỗ trợ runner group và label, cấu hình workflow có thể tham chiếu một nhóm đã được quản trị:

```yaml
jobs:
  test-untrusted:
    runs-on:
      group: pr-isolated
      labels: [linux, x64]
    permissions:
      contents: read
    steps:
      - run: ./scripts/test-untrusted-code.sh

  deploy-production:
    needs: [build, security-gate]
    environment: production
    runs-on:
      group: production-deploy
      labels: [linux, x64]
    permissions:
      contents: read
      id-token: write
    steps:
      - run: ./scripts/deploy-verified-artifact.sh
```

Đây là ví dụ minh họa cú pháp của nền tảng hỗ trợ runner group. Cấu hình group, repository allowlist, workflow restrictions và quyền quản trị phải được thiết lập ở control plane. Chỉ khai báo group trong workflow không tự tạo ra ranh giới nếu nhóm đó cho phép mọi repository sử dụng.

Job production còn cần điều kiện bắt buộc về build, security gate, provenance và approval. Runner group chỉ giới hạn nơi job chạy; nó không thay thế chính sách phát hành hoặc kiểm chứng artifact.

## 4. Cô lập máy và vòng đời runner

### Ưu tiên runner tạm thời

Runner tạm thời (ephemeral runner) được tạo cho một job hoặc một lượt thực thi ngắn, sau đó bị hủy và thay bằng máy mới từ image đã kiểm soát. Đây là cách mạnh để giảm dữ liệu còn sót lại giữa các job.

Runner lâu dài có thể giữ:

- File trong workspace và thư mục tạm.
- Credential được SDK hoặc tool cache lại.
- Process còn chạy sau khi job kết thúc.
- Cache package, build tool hoặc dependency.
- SSH known_hosts, config, socket và file cấu hình.
- Log, crash dump hoặc dữ liệu chẩn đoán.
- Thay đổi không được phê duyệt trong host.

Làm sạch workspace không bảo đảm loại bỏ mọi dấu vết trên host. Một job có thể thay đổi system package, daemon, startup script hoặc tiến trình nền. Với workload không tin cậy và workload có quyền cao, cách an toàn hơn là dùng máy riêng và tái tạo host sau mỗi job.

### Chọn mức cô lập phù hợp

| Cơ chế | Mức bảo vệ | Giới hạn cần lưu ý |
|---|---|---|
| Thư mục workspace riêng | Cơ bản | Không ngăn truy cập host, process khác hoặc credential ở cấp máy |
| Container riêng trên cùng host | Tốt hơn cho cô lập tiến trình | Chia sẻ kernel; cấu hình mount, capability và runtime có thể phá vỡ ranh giới |
| VM riêng theo job | Mạnh hơn container trong nhiều tình huống | Cần quản lý hypervisor, image, metadata và network |
| Máy/VM tạm thời theo job | Giảm tồn dư giữa các job | Cần bootstrap an toàn, image đáng tin và hủy đúng cách |
| Pool hoặc account riêng theo trust tier | Tách thêm network và quyền quản trị | Cần kiểm soát routing, IAM, log và quyền quản lý độc lập |

Với mã chưa tin cậy chạy song song với job có quyền cao, không nên chỉ dựa vào container cùng host như ranh giới duy nhất. Chọn VM hoặc máy tạm thời riêng khi tác động của việc thoát container hoặc chiếm host là không thể chấp nhận.

### Bảo vệ image runner

Image runner là một phần của chuỗi cung ứng phần mềm. Nếu image chứa package lỗi thời, agent không rõ nguồn, script bootstrap bị sửa hoặc credential tích hợp sẵn, mọi job chạy trên image đều kế thừa rủi ro đó.

- Tạo image từ nguồn và quy trình build được kiểm soát.
- Ghim phiên bản OS, runner agent, toolchain và package quan trọng.
- Quét lỗ hổng và kiểm tra cấu hình trước khi phát hành image.
- Ký hoặc lưu provenance cho image; triển khai theo digest hoặc phiên bản bất biến.
- Tách image theo trust tier nếu yêu cầu quyền, công cụ hoặc network khác nhau.
- Cập nhật và thay thế image theo lịch; không chỉ vá thủ công từng máy.
- Hạn chế ai được sửa image pipeline và script bootstrap.
- Không đặt access key, token hoặc secret dùng chung trong image.

### Bootstrap và registration

Quá trình đăng ký runner cần được bảo vệ. Registration token hoặc credential bootstrap phải ngắn hạn, giới hạn phạm vi và không được nhúng vào image lâu dài. Quyền tạo runner, gán vào group và sửa runner policy cần thuộc nhóm quản trị riêng.

Một runner không nên tự chọn nhóm đặc quyền dựa trên input do workflow hoặc contributor cung cấp. Control plane phải xác định group và quyền sử dụng dựa trên cấu hình đã được bảo vệ.

## 5. Tách network và quyền truy cập hệ thống

### Network segmentation

Runner ít tin cậy nên có đường mạng tối thiểu cần thiết. Không để runner PR truy cập trực tiếp:

- Cloud metadata service hoặc endpoint cấp credential của host.
- Kubernetes API, control plane hoặc management subnet.
- Production database, internal admin service và secret manager.
- Registry có quyền ghi artifact phát hành.
- Runner management API hoặc endpoint điều khiển pool khác.

Với job cần tải dependency hoặc gửi kết quả, dùng proxy hoặc egress allowlist theo domain/service cần thiết. Theo dõi DNS, outbound connection và lưu lượng đến endpoint nhạy cảm. Không mở toàn bộ mạng nội bộ chỉ để một job tải package.

### Danh tính riêng theo runner group

Mỗi pool hoặc job cần dùng workload identity phù hợp với nhiệm vụ:

- PR runner: không có identity production; token repository chỉ đọc nếu cần.
- Build runner: quyền đọc source/dependency và ghi artifact vào namespace build.
- Scan runner: quyền đọc artifact và gửi kết quả scan.
- Release runner: quyền ký hoặc ghi artifact sau security gate.
- Production deploy runner: quyền triển khai dịch vụ cụ thể sau approval.

Trust policy nên ràng buộc issuer, audience, repository, workflow, ref, environment và các claim cần thiết. Không dùng một role quản trị rộng cho mọi runner trong tổ chức.

### Không cho runner quản trị host tự chạy mã ứng dụng

Máy quản trị runner có quyền sửa image, runner group, registration hoặc control plane cần được tách khỏi pool thực thi workflow. Không dùng cùng một host vừa quản lý pool vừa chạy mã pull request. Nếu máy quản trị bị chiếm quyền, kẻ tấn công có thể thay đổi cấu hình runner hoặc đưa mã vào các job sau.

## 6. Tách workspace, cache và artifact

### Workspace và dữ liệu tạm

Workspace có thể chứa source, file build, secret tạm, cấu hình package manager và dữ liệu test. Với runner lâu dài:

- Tạo workspace mới cho mỗi job và xóa sau khi hoàn tất.
- Không để thư mục home hoặc temp dùng chung giữa workload khác trust tier.
- Xóa credential file, SSH agent socket, cloud config và token cache.
- Dừng process nền và service do job khởi chạy.
- Hạn chế quyền đọc workspace của user khác.
- Giữ log kiểm toán ở hệ thống ngoài runner, không để cleanup xóa bằng chứng.

Nếu job có thể thực thi mã tùy ý, giả định rằng mã đó có thể đọc mọi file mà user chạy job truy cập được. Đừng dựa vào việc secret chỉ nằm trong một thư mục ẩn hoặc biến môi trường không được in ra.

### Cache có thể là kênh đầu độc

Cache tăng tốc build nhưng có thể truyền dữ liệu do job ít tin cậy tạo ra sang job đặc quyền. Một pull request có thể ghi cache chứa binary, script, package hoặc metadata bị sửa. Nếu release job dùng lại cache đó, nó có thể thực thi hoặc phát hành nội dung đã bị đầu độc.

Biện pháp:

- Tách cache key và cache namespace theo repository, trust tier, branch và toolchain.
- Không cho job từ fork ghi cache mà job phát hành sẽ tin cậy.
- Không chia sẻ cache writable giữa PR runner và release/deploy runner.
- Xác minh integrity của dữ liệu cache khi sử dụng; không xem cache là nguồn đáng tin.
- Hạn chế cache các thư mục chứa executable hoặc script có thể chạy.
- Có chính sách xóa và làm mới cache sau khi phát hiện runner bị xâm nhập.

### Artifact phải đi qua cổng xác minh

Không dùng workspace hoặc cache làm kênh chuyển trực tiếp từ job không tin cậy sang job đặc quyền. Dùng artifact store có quyền rõ ràng, định danh bất biến và kiểm chứng digest/provenance.

Job release hoặc deploy nên tải artifact theo digest đã được phê duyệt. Không chỉ tải theo tag có thể thay đổi như `latest`. Xác minh chữ ký, provenance, nguồn commit và builder identity trước khi sử dụng. Runner group tách biệt giúp giảm khả năng truy cập trái phép, còn digest và attestation giúp phát hiện artifact bị thay thế.

## 7. Quản trị quyền sử dụng runner group

### Kiểm soát ai được lập lịch vào nhóm nào

Ở control plane, xác định:

- Repository nào được phép sử dụng từng group.
- Workflow nào được phép sử dụng group đặc quyền.
- Ai có thể tạo, sửa, xóa hoặc chuyển runner giữa các group.
- Ai có thể thay đổi label, network policy, image và registration.
- Điều kiện nào phải đạt trước khi group production được sử dụng.
- Quy trình phê duyệt thay đổi quyền hoặc thêm repository.

Không cấp quyền sử dụng runner production cho toàn bộ tổ chức chỉ vì muốn workflow dễ cấu hình. Mỗi lần thêm repository hoặc workflow vào group đặc quyền cần owner và review theo rủi ro.

### Kiểm soát thay đổi cấu hình

Runner group, label, runner image, network policy và repository allowlist đều là cấu hình bảo mật. Thay đổi các cấu hình này cần:

- Pull request hoặc change request có người đề xuất và reviewer độc lập.
- Diff cấu hình trước/sau và lý do.
- Đánh giá tác động đến quyền, network, secret và môi trường.
- Kiểm tra sau triển khai để xác nhận đúng group và repository access.
- Audit log về principal đã thay đổi cấu hình.

Không để contributor có thể sửa workflow để chọn runner group đặc quyền rồi tự đưa repository của mình vào allowlist.

### Tránh phụ thuộc vào tên group hoặc label

Tên group chỉ giúp con người hiểu mục đích. Ranh giới thực sự phải được tạo bởi authorization, host isolation, identity, network và policy. Một nhóm có tên `production-secure` nhưng mọi repository đều có quyền sử dụng và host chạy chung với job PR vẫn không phải pool production đáng tin cậy.

## 8. Vận hành, cập nhật và giám sát runner

### Quản lý cấu hình và bản vá

- Duy trì inventory runner theo group, host ID, image version, owner, region và trạng thái.
- Theo dõi phiên bản runner agent, OS, toolchain và package.
- Vá hoặc thay image theo SLA phù hợp với mức rủi ro.
- Loại runner cũ hoặc không còn được hỗ trợ khỏi pool đặc quyền.
- Dùng cấu hình bất biến hoặc configuration management để phát hiện drift.
- Theo dõi thay đổi runner group, labels, network, identity và repository permissions.

### Giám sát hành vi

Ghi nhận các trường đủ để điều tra:

- Runner ID, group, host/image version và job ID.
- Repository, workflow revision, ref, trigger và actor.
- Workload principal, role, audience và tài nguyên đã truy cập.
- Thời điểm bắt đầu/kết thúc, exit status và kết quả cleanup.
- Network egress đến dịch vụ nhạy cảm.
- Artifact digest, provenance và release/deployment ID.

Không ghi token hoặc secret vào log. Tách quyền ghi audit log khỏi quyền quản trị runner. Cảnh báo khi:

- Job PR được lập lịch vào group release hoặc production.
- Repository lạ xuất hiện trong allowlist của runner group đặc quyền.
- Runner host có drift hoặc image version không được phê duyệt.
- Runner cố truy cập metadata endpoint, management subnet hoặc production service ngoài policy.
- Một job dùng workload identity vượt quá quyền dự kiến.
- Runner không kết thúc sau job hoặc có process tồn tại bất thường.
- Cache hoặc artifact được ghi từ trust tier thấp rồi sử dụng ở trust tier cao.

### Xử lý runner bị nghi ngờ xâm nhập

Khi có dấu hiệu runner bị chiếm quyền:

1. Cô lập runner khỏi network và ngăn nhận job mới.
2. Thu hồi hoặc vô hiệu hóa credential, token bootstrap và workload identity liên quan.
3. Xác định các job, repository, artifact, cache và môi trường mà runner đã truy cập.
4. Bảo toàn log ngoài host và bằng chứng cần thiết; không tiếp tục dùng runner để chạy tác vụ đặc quyền.
5. Hủy host hoặc tái tạo từ image đã xác minh sau khi hoàn tất điều tra cần thiết.
6. Làm mới cache liên quan và đánh giá artifact được tạo trong khoảng thời gian bị ảnh hưởng.
7. Xoay vòng credential nếu có khả năng bị lộ và kiểm tra log của hệ thống đích.
8. Khôi phục pool từ image và policy đã được phê duyệt; ghi nhận nguyên nhân và biện pháp ngăn tái diễn.

Không chỉ xóa workspace rồi đưa runner nghi ngờ trở lại pool production. Nếu host hoặc agent đã bị chiếm quyền, cần khôi phục trạng thái tin cậy từ nguồn đã kiểm chứng.

## 9. Ví dụ triển khai phân nhóm runner

Giả sử một tổ chức có repository ứng dụng thanh toán và dùng self-hosted runner. Hiện tại một nhóm runner được cả pull request, build, scan và deploy sử dụng. Runner có quyền truy cập registry nội bộ và cloud account. Mục tiêu là tách thành bốn pool.

| Pool | Nguồn được phép | Quyền | Cô lập và network |
|---|---|---|---|
| `pr-isolated` | Pull request, bao gồm fork | Token đọc tối thiểu; không có secret production | VM tạm thời; egress hạn chế; không route đến subnet nội bộ |
| `build-internal` | Revision đã hợp nhất hoặc workflow build được bảo vệ | Đọc source/dependency, ghi artifact build | VM tạm thời; namespace artifact riêng |
| `release-verify` | Artifact theo digest từ build hợp lệ | Đọc artifact, scan, kiểm tra provenance, ký/phát hành theo policy | Pool riêng; signing service/identity giới hạn; không chạy PR |
| `production-deploy` | Workflow release đã phê duyệt | Đọc artifact đã xác minh và triển khai dịch vụ cụ thể | VM tạm thời; network đến API deploy được chỉ định; workload identity production |

Luồng xử lý:

1. Pull request chạy trên `pr-isolated`. Job không nhận secret production và không thể truy cập runner group khác.
2. Sau khi hợp nhất, build chạy trên `build-internal`, tạo artifact và provenance gắn với commit cùng builder.
3. `release-verify` đọc artifact theo digest, chạy security gate và xác minh provenance/chữ ký.
4. Người có thẩm quyền phê duyệt release theo môi trường.
5. `production-deploy` nhận workload identity ngắn hạn, tải đúng digest đã duyệt và triển khai.
6. Audit log liên kết run ID, group, runner ID, principal, digest, approval và môi trường.

Nếu runner group chỉ được phân biệt bằng label nhưng vẫn dùng chung host và credential, việc phân nhóm chưa đạt yêu cầu. Cần xác minh cả quyền lập lịch, quyền host, network, identity và dữ liệu dùng chung.

## 10. Kế hoạch chuyển đổi từ một pool dùng chung

Không nên thay toàn bộ runner cùng lúc nếu chưa hiểu workflow và dependency. Chuyển đổi theo từng bước có kiểm soát:

1. **Kiểm kê:** liệt kê runner, group, label, repository, workflow, image, network route, secret và identity hiện tại.
2. **Phân loại:** gắn trust tier và privilege tier cho từng job; đánh dấu job có thể chạy mã từ fork hoặc nguồn chưa review.
3. **Xác định ranh giới:** quyết định pool nào cần VM riêng, account/network riêng, identity riêng và cache riêng.
4. **Tạo pool mới:** xây image, cấu hình registration, authorization, network và log cho từng group.
5. **Chạy thử ít quyền:** chuyển job PR hoặc scan sang pool mới trước; xác minh không còn truy cập tài nguyên ngoài phạm vi.
6. **Chuyển build và release:** tách quyền ghi artifact, ký và deploy; kiểm tra provenance và digest ở từng bước.
7. **Thu hồi quyền cũ:** xóa secret và credential không còn cần; giới hạn hoặc ngừng pool dùng chung.
8. **Kiểm thử ranh giới:** thử lập lịch sai group, truy cập network bị cấm, đọc cache chéo và sử dụng identity vượt scope.
9. **Giám sát:** theo dõi lỗi xác thực, job bị xếp sai group, cache miss, thời gian chạy và hoạt động bất thường.
10. **Cập nhật chính sách:** đưa phân nhóm vào template workflow, onboarding repository và quy trình thay đổi runner.

Trong giai đoạn chuyển tiếp, nếu một workload chưa thể tách ngay, ghi nhận ngoại lệ có owner, phạm vi, biện pháp bù trừ và thời hạn. Không để ngoại lệ tồn tại vô thời hạn hoặc trở thành mặc định cho repository mới.

## 11. Kiểm thử ranh giới giữa các nhóm

Thực hiện kiểm thử trong môi trường staging hoặc repository thử nghiệm để chứng minh chính sách thực sự được áp dụng.

| Tình huống kiểm thử | Kết quả mong đợi |
|---|---|
| Pull request từ fork yêu cầu group production | Control plane từ chối lập lịch |
| Workflow sửa label thành `production` | Không thể vượt qua runner group authorization |
| Repository không nằm trong allowlist yêu cầu group release | Bị từ chối trước khi job chạy |
| PR job thử đọc secret production | Không có secret hoặc identity production được cấp |
| PR job thử truy cập metadata endpoint hoặc management subnet | Network policy chặn và ghi log |
| PR job ghi cache với key giống release | Cache namespace hoặc quyền ghi ngăn dữ liệu được tin cậy chéo |
| Job build thử dùng role deploy production | Trust policy từ chối cấp workload identity |
| Runner chạy xong nhưng process nền còn tồn tại | Runner bị hủy hoặc không được tái sử dụng |
| Runner image bị thay đổi ngoài cấu hình | Drift detection cảnh báo và pool đặc quyền loại runner |
| Artifact bị thay digest sau khi scan | Kiểm tra provenance/digest trước deploy thất bại |
| Runner bị đánh dấu compromised | Không nhận job mới; credential liên quan được thu hồi |
| Job deploy gọi trực tiếp từ workflow ngoài policy | Hệ thống đích từ chối nếu thiếu identity/approval hợp lệ |

### Tiêu chí chấp nhận

Một thiết kế phân nhóm đạt yêu cầu khi:

- Mỗi job có trust tier và privilege tier được ghi nhận.
- Control plane giới hạn repository/workflow được phép sử dụng từng runner group.
- Label không thể thay thế authorization.
- Runner của nhóm ít tin cậy không dùng chung host, credential, cache writable hoặc network nhạy cảm với nhóm đặc quyền.
- Job production chỉ chạy từ workflow được bảo vệ và nhận identity riêng sau security gate/approval.
- Artifact được chuyển theo digest và provenance đã xác minh.
- Có thể truy vết runner, group, workflow, principal và hành động đích qua audit log.
- Có quy trình cô lập và tái tạo runner sau sự cố.

## 12. Checklist review runner group

- [ ] Đã phân loại workload theo nguồn mã, trust tier và quyền thực tế.
- [ ] Pull request từ fork hoặc nguồn chưa review chỉ chạy trên nhóm ít tin cậy.
- [ ] Build, scan, release/signing và production deploy được tách theo ranh giới phù hợp.
- [ ] Runner group có repository/workflow allowlist được quản trị ở control plane.
- [ ] Runner label chỉ dùng để chọn khả năng máy, không được xem là kiểm soát truy cập.
- [ ] Pool đặc quyền không chạy mã chưa tin cậy và không chia sẻ host với pool PR.
- [ ] Runner tạm thời hoặc cơ chế tái tạo host đáng tin cậy được áp dụng cho workload rủi ro cao.
- [ ] Runner image có nguồn, phiên bản, bản vá và quy trình phát hành được kiểm soát.
- [ ] Registration credential ngắn hạn, không nhúng vào image và không được chia sẻ.
- [ ] Network, metadata endpoint, management subnet và egress được giới hạn theo trust tier.
- [ ] Workload identity và secret riêng theo job/môi trường; không có quyền production ở PR/build job.
- [ ] Workspace, cache và artifact được tách; dữ liệu từ nhóm ít tin cậy không được tin cậy chéo.
- [ ] Artifact phát hành được xác minh theo digest, chữ ký và provenance.
- [ ] Audit log ghi runner ID, group, workflow, principal, resource và kết quả.
- [ ] Có cảnh báo, quy trình cô lập, thu hồi credential và tái tạo runner sau sự cố.
- [ ] Đã kiểm thử các trường hợp lập lịch sai group, truy cập chéo, cache poisoning và quyền vượt scope.

Tách nhóm runner theo mức tin cậy và đặc quyền giúp giới hạn nơi mã có thể chạy, dữ liệu mà job có thể đọc và tài nguyên mà credential có thể tác động. Ranh giới chỉ có giá trị khi được thực thi đồng thời ở control plane, host, network, identity, cache và artifact. Khi job ít tin cậy không thể đi vào pool đặc quyền hoặc mang dữ liệu sang đó, pipeline có thể kiểm soát tốt hơn phạm vi ảnh hưởng của một runner bị xâm nhập và bảo vệ các bước phát hành, triển khai.
