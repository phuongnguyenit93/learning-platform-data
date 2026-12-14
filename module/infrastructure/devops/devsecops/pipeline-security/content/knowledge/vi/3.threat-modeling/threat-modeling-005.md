# Nguy cơ chiếm bí mật từ mã được thực thi trong job

Một job CI/CD có thể cần đọc mã nguồn, cài dependency, chạy test, biên dịch hoặc đóng gói phần mềm. Những thao tác này thường thực thi mã do repository, contributor hoặc nhà cung cấp bên ngoài kiểm soát. Nếu job đồng thời được cấp secret, token hoặc quyền truy cập dịch vụ nội bộ, mã độc có thể sử dụng chính quyền hợp lệ của job để đọc và đưa bí mật ra ngoài.

Đây là một rủi ro quan trọng trong **DEVSECOPS_PIPELINE_SECURITY** vì pipeline kết nối mã nguồn với registry, hệ thống cloud và môi trường triển khai. Mô hình đe dọa cần xem xét cả cách mã được đưa vào job, thời điểm secret được cung cấp, quyền của danh tính chạy job, khả năng truy cập mạng và nơi dữ liệu đầu ra được lưu. Mục tiêu là ngăn mã chưa được thẩm định tiếp cận bí mật, giảm phạm vi ảnh hưởng nếu job bị kiểm soát và phát hiện kịp thời hành vi sử dụng credential bất thường.

## 1. Xác định tài sản cần bảo vệ

Secret không chỉ là mật khẩu. Trong pipeline, các tài sản nhạy cảm thường gồm:

| Tài sản | Ví dụ | Tác động nếu bị chiếm |
|---|---|---|
| Token quản lý mã nguồn | Token đọc/ghi repository, token tạo release | Đọc mã riêng tư, sửa workflow, tạo tag hoặc phát hành thay đổi trái phép |
| Credential cloud | Access key, token workload, thông tin xác thực dịch vụ | Truy cập storage, compute, database hoặc tài nguyên cloud ngoài phạm vi build |
| Khóa ký | Khóa ký package, container image hoặc artifact | Tạo chữ ký giả khiến artifact độc hại trông như được phát hành hợp lệ |
| Credential registry | Token publish package hoặc image | Đưa package bị thay thế vào registry và ảnh hưởng downstream consumer |
| Secret môi trường | Mật khẩu database, API key, certificate | Truy cập hệ thống thử nghiệm hoặc sản xuất |
| Dữ liệu nội bộ | Source riêng tư, cấu hình, log, artifact và metadata triển khai | Lộ thông tin kiến trúc, mã độc quyền hoặc dữ liệu vận hành |
| Danh tính và quyền của job | GITHUB_TOKEN, OIDC identity, service account | Dùng quyền của pipeline để thực hiện hành động ngoài mục đích ban đầu |

Ngoài giá trị bí mật, cần bảo vệ **tính sẵn có và tính toàn vẹn** của pipeline. Kẻ tấn công có thể xóa artifact, thay đổi release, sửa kết quả kiểm tra hoặc làm gián đoạn triển khai để che giấu việc chiếm credential.

## 2. Xác định tác nhân và giả định tin cậy

Không nên giả định chỉ người ngoài mới có thể tạo đầu vào nguy hiểm. Các tác nhân hoặc nguồn đe dọa thường gặp gồm:

- **Contributor từ fork:** có thể kiểm soát mã, test, tên branch, tiêu đề pull request và một phần cấu hình trong branch của họ.
- **Contributor nội bộ bị chiếm tài khoản:** kẻ tấn công có thể gửi pull request hoặc thay đổi branch bằng quyền của tài khoản hợp lệ.
- **Dependency hoặc action bên thứ ba bị xâm nhập:** mã được tải trong quá trình build có thể thực thi trong cùng job với secret.
- **Người có quyền sửa workflow:** có thể thay đổi trigger, quyền job, nơi secret được đưa vào hoặc bước tải artifact.
- **Mã ứng dụng hoặc test bị cài cắm:** một thay đổi độc hại có thể chờ đến khi test, build hoặc script hậu xử lý chạy mới tìm cách đọc môi trường.
- **Runner hoặc công cụ build bị xâm nhập:** tiến trình khác trong môi trường thực thi có thể quan sát workspace, biến môi trường, file tạm hoặc credential có sẵn.

Các giả định cần ghi rõ trong threat model:

1. Bất kỳ mã nào chạy từ pull request chưa được thẩm định đều có thể thực hiện hành động tùy ý trong giới hạn quyền của job.
2. Dependency, action và script tải từ bên ngoài là đầu vào thực thi, trừ khi đã có biện pháp xác minh và kiểm soát.
3. Secret được đưa vào môi trường của một tiến trình có thể bị tiến trình đó đọc. Che giá trị trong log không ngăn được việc đọc hoặc truyền secret qua kênh khác.
4. Runner dùng chung có thể chứa trạng thái hoặc dữ liệu từ job trước nếu không được làm sạch và cô lập đúng cách.
5. Quyền của token và workload identity có thể bị lạm dụng trong thời gian credential còn hiệu lực.

## 3. Mô tả luồng dữ liệu và ranh giới tin cậy

Luồng thường gặp bắt đầu từ sự kiện pull request hoặc push, đi qua control plane của hệ thống CI, đến runner, sau đó truy cập secret store hoặc dịch vụ bên ngoài. Runner thực thi mã, tạo log và artifact; các đầu ra này có thể được tải lên registry hoặc chuyển sang job khác.

~~~mermaid
flowchart LR
    A["Contributor / Pull request"] --> B["Repository và workflow"]
    B --> C["CI control plane"]
    C --> D["Runner / Job"]
    E["Dependency và action"] --> D
    F["Secret store / Token"] --> D
    D --> G["Log / Cache / Artifact"]
    D --> H["Network / API bên ngoài"]
    G --> I["Registry / Job tiếp theo"]
    D --> J["Audit và telemetry"]
~~~

Các ranh giới cần đánh giá:

| Ranh giới | Câu hỏi đe dọa | Kiểm soát chính |
|---|---|---|
| Contributor → repository | Ai có thể đưa mã hoặc thay đổi workflow? | Review, branch protection, CODEOWNERS và kiểm soát quyền bypass |
| Event → workflow | Sự kiện nào chạy workflow nào, với revision cấu hình nào? | Trigger rõ ràng, phân tách workflow PR và release, kiểm tra điều kiện |
| Workflow → runner | Job được cấp token, secret, quyền hệ điều hành và network nào? | Quyền tối thiểu, runner cô lập, environment protection |
| Dependency/action → job | Mã bên thứ ba có thể thực thi trong job không? | Pin revision, kiểm tra nguồn, allowlist và cập nhật có kiểm soát |
| Secret store → job | Job nào có thể lấy bí mật và trong khoảng thời gian nào? | Secret scope hẹp, credential ngắn hạn, OIDC claim policy |
| Runner → đầu ra | Mã chạy có thể ghi secret vào log, cache hoặc artifact không? | Không đưa secret vào đầu ra, kiểm soát upload, phân quyền artifact |
| Runner → network | Job có thể gửi dữ liệu đến endpoint nào? | Egress policy, proxy kiểm soát, allowlist khi phù hợp |

Ranh giới quan trọng nhất thường là lúc mã chưa tin cậy được thực thi trong một job có secret. Tuy nhiên, chỉ tách job là chưa đủ nếu job không tin cậy vẫn dùng runner có trạng thái, cache chung hoặc mạng nội bộ có quyền rộng.

## 4. Chuỗi tấn công điển hình

Một chuỗi tấn công có thể diễn ra theo các bước sau:

1. Kẻ tấn công gửi pull request hoặc tác động để một dependency/action độc hại được đưa vào quá trình build.
2. Workflow checkout mã và chạy test, script build, hook cài đặt package hoặc action bên thứ ba.
3. Job được cấp secret dưới dạng biến môi trường, file cấu hình, token hoặc credential có thể lấy qua danh tính của job.
4. Mã độc đọc giá trị bí mật hoặc yêu cầu token bằng quyền của workload identity.
5. Mã độc tìm cách đưa dữ liệu ra ngoài qua network, log, artifact, cache hoặc một dịch vụ mà job được phép ghi.
6. Kẻ tấn công sử dụng credential để đọc dữ liệu, sửa repository, publish package, truy cập cloud hoặc thay đổi môi trường triển khai.

~~~mermaid
flowchart TD
    A["Mã chưa thẩm định đi vào job"] --> B["Job thực thi test / build / dependency"]
    B --> C{"Job có secret hoặc quyền nhạy cảm?"}
    C -->|Không| D["Phạm vi ảnh hưởng bị giới hạn"]
    C -->|Có| E["Mã độc đọc secret hoặc lấy token"]
    E --> F["Đưa dữ liệu qua network, log, cache hoặc artifact"]
    F --> G["Lạm dụng credential ở hệ thống khác"]
    G --> H["Đọc dữ liệu / sửa mã / publish / deploy"]
~~~

Đây là mô hình khái quát để nhận diện điểm kiểm soát. Một cuộc tấn công thực tế có thể bỏ qua một số bước, dùng credential tạm thời hoặc khai thác quyền của runner thay vì lấy một secret tĩnh.

## 5. Phân tích theo STRIDE

STRIDE giúp nhóm xem xét nhiều kiểu tác động thay vì chỉ tập trung vào việc đọc secret.

| Nhóm | Cách thể hiện trong pipeline | Câu hỏi cần đặt ra |
|---|---|---|
| Spoofing – giả mạo | Workflow hoặc runner giả danh builder; token hoặc danh tính bị dùng bởi tiến trình khác | Dịch vụ nhận token xác minh issuer, audience, subject và repository chưa? |
| Tampering – sửa đổi | Sửa workflow, cache, artifact, log hoặc package sau build | Có xác minh digest, chữ ký và quyền ghi không? |
| Repudiation – chối bỏ | Không xác định được job, actor hoặc revision đã truy cập secret | Log có liên kết event, commit, workflow, job và danh tính không? |
| Information Disclosure – lộ thông tin | Secret bị đọc và truyền qua log, network, artifact hoặc cache | Job nào thấy secret? Egress và upload được kiểm soát ra sao? |
| Denial of Service – từ chối dịch vụ | Job tiêu thụ runner, xóa artifact hoặc làm hỏng pipeline | Có quota, giới hạn quyền và cơ chế phục hồi không? |
| Elevation of Privilege – leo thang đặc quyền | Token đọc được dùng để lấy token ghi hoặc truy cập cloud | Có tách quyền theo job và giới hạn audience/scope không? |

Với chủ đề này, Information Disclosure và Elevation of Privilege thường có mức ưu tiên cao, nhưng Tampering cũng có thể gây hậu quả nghiêm trọng nếu credential bị dùng để thay thế artifact hoặc workflow.

## 6. Đánh giá rủi ro theo kịch bản

Có thể dùng ma trận đơn giản để xếp thứ tự xử lý. Mức độ dưới đây là ví dụ định tính; nhóm cần điều chỉnh theo giá trị tài sản, khả năng khai thác, mức phơi nhiễm và khả năng phát hiện trong môi trường thực tế.

| Kịch bản | Khả năng | Tác động | Ưu tiên ban đầu |
|---|---|---|---|
| Pull request chưa thẩm định chạy trong job có token ghi repository | Cao nếu workflow cấp quyền rộng | Sửa mã, workflow hoặc release | Rất cao |
| Dependency có hook cài đặt chạy khi secret đang hiện diện | Trung bình đến cao tùy chuỗi cung ứng | Lộ token, khóa hoặc credential cloud | Rất cao |
| Job test ghi secret vào log hoặc artifact | Trung bình | Bí mật tồn tại lâu trong hệ thống lưu trữ | Cao |
| Runner dùng chung để lộ file hoặc credential giữa các job | Phụ thuộc cấu hình runner | Chiếm dữ liệu và quyền của job kế tiếp | Cao |
| OIDC trust policy cho phép repository/branch/workflow quá rộng | Phụ thuộc cấu hình identity provider | Nhận credential cloud vượt phạm vi | Rất cao |
| Job không tin cậy có quyền outbound rộng | Thường gặp nếu không có egress policy | Truyền dữ liệu ra endpoint ngoài | Cao |

Đánh giá không nên chỉ dựa vào điểm số. Một secret có quyền publish package hoặc truy cập production có thể cần xử lý ngay cả khi xác suất khai thác được đánh giá thấp. Ghi lại lý do xếp hạng và bằng chứng hỗ trợ để người vận hành có thể xem xét lại.

## 7. Thiết kế kiểm soát phòng ngừa

### 7.1. Không cấp secret cho job chạy mã chưa thẩm định

Workflow kiểm thử pull request nên chạy với quyền đọc tối thiểu và không nhận secret phát hành. Không đưa khóa ký, token publish, credential cloud hoặc mật khẩu môi trường thật vào job chạy mã từ fork hoặc nguồn chưa được review.

Với GitHub Actions, cần phân biệt các sự kiện. Pull request từ fork thường bị giới hạn quyền và không nhận repository secrets theo mặc định, nhưng không nên dựa vào mặc định đó làm biện pháp duy nhất. Pull request từ branch cùng repository có thể có khả năng tiếp cận secret tùy cấu hình; vì vậy phải chủ động không tham chiếu secret trong workflow kiểm thử. Đặc biệt, không dùng pull_request_target để checkout và chạy mã từ pull request trong ngữ cảnh có quyền cao.

### 7.2. Tách job theo chức năng và danh tính

Tách ít nhất các vai trò:

- **Kiểm thử:** đọc source và chạy test; không có quyền publish hoặc deploy.
- **Build và đóng gói:** chạy trong builder được kiểm soát, ghi artifact vào vùng lưu trữ được chỉ định.
- **Publish:** chỉ ghi package hoặc release khi commit và policy đáp ứng điều kiện.
- **Deploy:** dùng danh tính riêng, chỉ tác động đến environment được phê duyệt.

Không truyền credential qua output, cache hoặc artifact thông thường. Nếu job sau cần một credential, hãy để job đó lấy credential từ secret manager hoặc identity provider theo danh tính và điều kiện riêng.

### 7.3. Ưu tiên credential ngắn hạn và workload identity

Thay khóa cloud dài hạn lưu trong repository bằng OIDC federation hoặc cơ chế workload identity khi nền tảng hỗ trợ. Job nhận token định danh ngắn hạn, còn cloud provider kiểm tra claim trước khi cấp quyền.

Trust policy của identity provider cần giới hạn tối thiểu:

- Issuer và audience đúng với hệ thống CI/CD.
- Repository hoặc project chính xác.
- Branch hoặc tag được phép.
- Workflow hoặc environment được phép khi nền tảng cung cấp claim tương ứng.
- Thời hạn token ngắn và quyền cloud chỉ đủ cho thao tác cần thiết.

OIDC không tự động an toàn. Nếu trust policy cho phép mọi repository hoặc mọi branch trong tổ chức, một job không đáng tin vẫn có thể nhận danh tính có quyền rộng. Cần kiểm tra claim thực tế và cấu hình điều kiện ở phía dịch vụ nhận token.

### 7.4. Cô lập runner và giới hạn network

Ưu tiên runner ephemeral được tạo sạch cho từng job. Tách runner xử lý pull request công khai khỏi runner có secret hoặc quyền truy cập mạng nội bộ. Không để job không tin cậy truy cập Docker socket, tài khoản quản trị hoặc file credential của host khi không có nhu cầu được đánh giá.

Giới hạn outbound network cho runner theo nhu cầu: registry dependency, dịch vụ kiểm thử và endpoint CI/CD cần thiết. Nếu không thể dùng allowlist hoàn chỉnh, tập trung kiểm soát DNS/proxy, ghi nhận kết nối bất thường và bảo vệ các endpoint nhận dữ liệu nhạy cảm.

### 7.5. Bảo vệ dependency, action và workflow

Pin action bên thứ ba bằng commit SHA đầy đủ; khóa dependency bằng lockfile; dùng registry được phê duyệt; kiểm tra checksum hoặc chữ ký khi có. Review thay đổi trong workflow, script build, Dockerfile, file manifest và cấu hình quyền bằng chủ sở hữu phù hợp. Việc pin phiên bản cần đi kèm quy trình cập nhật để không giữ mã dễ tổn thương vô thời hạn.

## 8. Ví dụ phân tách job kiểm thử và triển khai

Ví dụ dưới đây minh họa cấu trúc GitHub Actions. Thay placeholder của action bằng commit SHA đầy đủ đã được rà soát, cấu hình environment protection và trust policy OIDC theo repository thực tế. Các script được gọi phải được kiểm tra và không được giả định là an toàn chỉ vì chúng nằm trong repository.

~~~yaml
name: verify-and-deploy

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          persist-credentials: false
      - name: Run tests without release secrets
        run: ./ci/test.sh

  deploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: test
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Obtain short-lived deployment identity
        run: ./ci/request-identity.sh
      - name: Verify artifact provenance and deploy
        run: ./ci/verify-and-deploy.sh
~~~

Các điểm bảo vệ trong ví dụ:

- Job test không khai báo secret và chỉ có quyền đọc source. Mã test vẫn chạy trên runner nên runner phải được cô lập.
- Job deploy chỉ chạy sau khi job test thành công và khi sự kiện là push vào branch main.
- Environment production cần cấu hình branch được phép và phê duyệt theo mức rủi ro.
- Quyền id-token: write chỉ được cấp cho job deploy. Phía cloud phải xác minh claim của token trước khi cấp quyền.
- Script deploy cần lấy đúng artifact đã được tạo, kiểm tra digest và provenance trước khi triển khai. Không tải một gói mới theo tag có thể thay đổi.
- Với hệ thống thực tế, nên tách build/publish/deploy rõ hơn nếu chúng có chủ sở hữu, runner hoặc quyền khác nhau.

Điều kiện branch trong YAML không thay thế branch protection. Nếu workflow hoặc script có thể bị thay đổi mà không được review, kẻ tấn công có thể sửa cả điều kiện kiểm soát. Hãy bảo vệ workflow bằng review và policy ở cấp repository.

## 9. Phát hiện hành vi lấy cắp bí mật

Phòng ngừa cần đi cùng khả năng phát hiện. Log và cảnh báo nên giúp xác định job nào đã truy cập credential, sử dụng credential ở đâu và liệu có hành vi bất thường sau đó.

Các tín hiệu cần theo dõi:

- Job chạy từ fork hoặc branch chưa được bảo vệ nhưng lại yêu cầu quyền ghi, secret hoặc OIDC token.
- Thay đổi bất thường trong workflow trigger, permissions, secret reference, environment hoặc runner label.
- Một job kiểm thử thực hiện kết nối outbound đến domain hoặc địa chỉ không nằm trong danh sách sử dụng thông thường.
- Token được sử dụng từ IP, vùng địa lý, user agent hoặc thời điểm khác với hoạt động bình thường của pipeline.
- Credential dùng cho build xuất hiện trong thao tác API không liên quan, ví dụ thay đổi repository, tạo release hoặc truy cập storage.
- Log, artifact hoặc cache có dấu hiệu chứa chuỗi secret hoặc file cấu hình nhạy cảm.
- Runner có tiến trình, file thực thi, kết nối mạng hoặc thay đổi hệ thống ngoài baseline.

Telemetry nên liên kết được event ID, repository, commit SHA, workflow revision, job ID, runner identity, danh tính token, thời điểm và hành động đích. Không ghi giá trị secret thô vào log để phục vụ điều tra; ghi metadata định danh và kết quả truy cập theo cơ chế an toàn của nền tảng.

Secret scanning có thể phát hiện một số credential bị commit hoặc ghi vào artifact, nhưng không phát hiện mọi cách mã độc sử dụng token trong bộ nhớ hoặc truyền dữ liệu qua network. Cần kết hợp audit log của hệ thống CI/CD, cloud identity, registry, network và runner.

## 10. Ứng phó khi nghi ngờ secret bị chiếm

Khi có dấu hiệu job đã đọc hoặc làm lộ bí mật, nhóm vận hành nên:

1. **Khoanh vùng job và luồng phát hành:** tạm dừng workflow hoặc runner liên quan, ngăn job mới nhận credential và giữ lại thông tin điều tra.
2. **Thu hồi credential:** revoke token, xoay khóa, vô hiệu hóa session hoặc trust binding có nguy cơ bị lạm dụng. Nếu dùng OIDC, rà soát và tạm thu hẹp trust policy khi cần.
3. **Xác định phạm vi:** truy vết job, commit, workflow, runner, secret scope, API call, artifact, registry và environment đã bị truy cập.
4. **Bảo toàn bằng chứng:** lưu audit log, workflow revision, runner image metadata, network telemetry, artifact digest và phê duyệt liên quan. Tránh làm sạch runner trước khi thu thập dữ liệu cần thiết.
5. **Đánh giá hậu quả:** kiểm tra repository, package, cloud resource và môi trường triển khai xem có thay đổi trái phép hay không.
6. **Khôi phục có kiểm chứng:** tạo lại credential từ nguồn tin cậy, làm sạch hoặc thay runner, sửa workflow và trust policy, build lại artifact từ commit đã xác minh.
7. **Theo dõi sau khôi phục:** giám sát việc sử dụng credential mới, xác minh digest đã triển khai và đóng các đường truy cập bị khai thác.

Không chỉ xóa secret khỏi log hoặc lịch sử file rồi coi sự cố đã kết thúc. Nếu credential từng bị đọc, cần giả định nó có thể đã bị sao chép và thu hồi hoặc xoay vòng theo phạm vi quyền của nó.

## 11. Checklist threat model cho một job

Trước khi cấp secret hoặc quyền nhạy cảm cho job, hãy trả lời:

- [ ] Job được kích hoạt bởi sự kiện nào? Ai có thể kiểm soát dữ liệu của sự kiện?
- [ ] Workflow và revision nào được thực thi? Ai có thể sửa workflow đó?
- [ ] Job có chạy mã từ pull request, dependency, action hoặc script bên ngoài không?
- [ ] Job có thật sự cần secret không? Có thể thay bằng dữ liệu giả hoặc credential ngắn hạn không?
- [ ] Secret được cấp ở cấp job hay environment? Có thể giới hạn scope và thời gian không?
- [ ] Token có quyền gì? Có thể tách quyền đọc, ghi artifact và deploy không?
- [ ] OIDC trust policy xác minh đúng repository, branch, workflow và environment không?
- [ ] Runner có sạch, cô lập và không dùng chung trạng thái với job có mức tin cậy khác không?
- [ ] Job có thể truy cập network, log, cache, artifact hoặc service nào?
- [ ] Có telemetry để phát hiện việc truy cập và sử dụng credential bất thường không?
- [ ] Có quy trình revoke, rotate, điều tra và build lại khi nghi ngờ bị lộ không?

## Kết luận

Nguy cơ chiếm bí mật xuất hiện khi mã được thực thi có thể tiếp cận secret hoặc danh tính có quyền vượt quá nhu cầu của job. Threat model cần nối được nguồn mã, sự kiện, workflow, runner, secret store, network và nơi lưu đầu ra để thấy rõ đường đi của credential. Cách giảm rủi ro hiệu quả là không cấp bí mật cho job chạy mã chưa thẩm định, tách quyền theo chức năng, dùng runner cô lập, ưu tiên credential ngắn hạn, giới hạn network và xác minh danh tính ở phía dịch vụ nhận token. Audit log và quy trình thu hồi credential giúp phát hiện, khoanh vùng và phục hồi khi lớp phòng ngừa không đủ.
