# Tạo môi trường bằng cấu hình có quản lý phiên bản

Môi trường kiểm thử đáng tin cậy cần được tạo ra theo một cách có thể lặp lại, kiểm tra và truy vết. Nếu mỗi lần chuẩn bị môi trường đều phụ thuộc vào thao tác thủ công, ghi chú cá nhân hoặc cấu hình lưu rải rác, kết quả kiểm thử rất dễ khác nhau giữa máy developer, CI runner và môi trường staging. Cấu hình có quản lý phiên bản giúp nhóm mô tả hạ tầng, dịch vụ, ứng dụng và điều kiện chạy bằng các tệp được lưu trong repository, sau đó dùng pipeline hoặc công cụ tự động để tạo và cập nhật môi trường.

Trong phạm vi vận hành kiểm thử, cách tiếp cận này thường kết hợp Infrastructure as Code (IaC), quản lý cấu hình, container hoặc image đã định danh, cấu hình ứng dụng theo môi trường, quản lý secret, chuẩn bị dữ liệu và kiểm tra readiness. Mục tiêu không chỉ là tạo được máy chủ hay container; môi trường cần có đúng phiên bản, đúng phụ thuộc, đúng quyền, dữ liệu phù hợp và bằng chứng cho thấy nó sẵn sàng chạy test.

## 1. Vì sao cần quản lý phiên bản cấu hình môi trường?

Một môi trường kiểm thử gồm nhiều thành phần có thể thay đổi độc lập: hạ tầng tính toán, mạng, cơ sở dữ liệu, dịch vụ phụ thuộc, runtime, ứng dụng, feature flag, dữ liệu và công cụ test. Khi một thành phần thay đổi mà không được ghi nhận, hai lần chạy có thể tạo kết quả khác nhau dù cùng một bộ test.

Quản lý phiên bản cấu hình mang lại các lợi ích:

- **Tái lập:** có thể tạo lại môi trường từ một revision cấu hình và tập phiên bản phụ thuộc xác định.
- **Truy vết:** biết ai thay đổi cấu hình, thay đổi gì, lý do và thời điểm áp dụng.
- **Review:** thay đổi được xem xét như code, có diff, người phê duyệt và kiểm tra tự động.
- **Đồng nhất:** local, CI, integration và staging có thể dùng chung cấu trúc cấu hình với các giá trị khác nhau được khai báo rõ.
- **Phục hồi:** có thể quay lại revision đã biết khi thay đổi cấu hình gây lỗi.
- **Tự động hóa:** pipeline có thể tạo, kiểm tra, cập nhật và hủy môi trường theo quy trình.
- **Giảm sai lệch:** phát hiện cấu hình thực tế khác với cấu hình khai báo.

Cấu hình có quản lý phiên bản không có nghĩa là mọi dữ liệu runtime đều được lưu trong Git. Repository nên chứa định nghĩa, tham số không nhạy cảm, phiên bản và tham chiếu đến secret. Trạng thái hạ tầng, credential, dữ liệu cá nhân và dữ liệu sinh ra trong lúc chạy cần được quản lý bằng hệ thống phù hợp.

## 2. Mô hình một môi trường kiểm thử

Một môi trường kiểm thử thường gồm các lớp cấu hình và thành phần sau:

| Lớp | Nội dung | Ví dụ |
|---|---|---|
| Hạ tầng | Compute, network, storage, DNS, firewall, load balancer | VM, subnet, security group, volume |
| Nền tảng | Hệ điều hành, runtime, container platform, database engine, message broker | Linux image, Java runtime, PostgreSQL, queue |
| Ứng dụng | Phiên bản artifact, cấu hình dịch vụ, endpoint, feature flag | API image, service settings |
| Kiểm thử | Test runner, framework, browser, worker, timeout, tag | JUnit, pytest, browser driver |
| Dữ liệu | Schema, fixture, seed, dataset version, trạng thái bản ghi | Bộ dữ liệu đơn hàng tổng hợp |
| Danh tính và bảo mật | Service account, role, policy, secret reference, certificate | CI identity, database role |
| Quan sát | Log, metric, trace, dashboard, health check | Run ID, correlation ID, readiness probe |

Các lớp có quan hệ phụ thuộc. Test runner cần truy cập ứng dụng; ứng dụng cần database và các dịch vụ nền; dữ liệu cần được nạp vào đúng schema; các tài khoản cần quyền phù hợp. Khi tạo môi trường, thứ tự khởi tạo phải phản ánh các phụ thuộc này.

Một môi trường không nhất thiết phải có đầy đủ bản sao của production. Nó cần đại diện đủ các đặc tính liên quan đến mục tiêu kiểm thử, đồng thời có giới hạn an toàn và chi phí phù hợp. Ví dụ, test API nghiệp vụ có thể dùng database riêng và dịch vụ giả lập; kiểm thử tích hợp thanh toán cần một sandbox được phê duyệt; kiểm thử hiệu năng cần cấu hình tài nguyên gần với mục tiêu đánh giá.

## 3. Phân loại cấu hình cần quản lý

Trước khi tạo repository cấu hình, phân loại các loại thông tin để biết thứ gì cần phiên bản hóa, thứ gì được cấp phát khi chạy và thứ gì cần giữ ngoài source control.

| Loại | Nên quản lý thế nào | Lưu ý |
|---|---|---|
| Hạ tầng mong muốn | Tệp IaC trong repository | Review thay đổi và quản lý state an toàn |
| Cấu hình nền tảng | Manifest, playbook hoặc image definition | Pin phiên bản và kiểm tra tương thích |
| Cấu hình ứng dụng | File cấu hình không nhạy cảm, template hoặc biến môi trường | Tách overlay theo môi trường |
| Phiên bản artifact | Image digest, package version hoặc release ID | Tránh tham chiếu tag có thể thay đổi |
| Secret và private key | Secret manager hoặc cơ chế cấp phát an toàn | Chỉ lưu tên tham chiếu, không lưu giá trị |
| Dữ liệu kiểm thử | Fixture, schema, seed script và dataset version | Dùng dữ liệu tổng hợp hoặc đã xử lý phù hợp |
| Trạng thái runtime | Hệ thống state, inventory hoặc nền tảng triển khai | Không coi trạng thái runtime là nguồn cấu hình chuẩn |
| Kết quả kiểm tra | Artifact của pipeline hoặc kho bằng chứng | Liên kết với commit và Run ID |

Không nên đưa tất cả vào một file cấu hình lớn. Hạ tầng, cấu hình ứng dụng, dữ liệu và secret có vòng đời khác nhau. Tách chúng thành các phần có ranh giới rõ giúp review, cấp quyền và rollback an toàn hơn.

## 4. Tổ chức repository cấu hình

Một repository có cấu trúc rõ ràng giúp nhóm tìm được định nghĩa môi trường và biết phần nào có thể tái sử dụng. Ví dụ:

~~~text
test-environments/
  README.md
  modules/
    network/
    database/
    application-runtime/
    observability/
  environments/
    local/
      environment.yaml
      app-config.yaml
    ci/
      environment.yaml
      app-config.yaml
    integration/
      environment.yaml
      app-config.yaml
    staging/
      environment.yaml
      app-config.yaml
  images/
    application/
    test-runner/
  scripts/
    validate-config.sh
    provision-data.sh
    smoke-check.sh
  policies/
    required-tags.yaml
    allowed-regions.yaml
  schemas/
    environment.schema.json
~~~

Đây là cấu trúc minh họa. Với dự án nhỏ, có thể dùng ít thư mục hơn; với hệ thống nhiều service, có thể tách repository theo nền tảng hoặc nhóm sở hữu. Điều quan trọng là:

- Tên môi trường và module nhất quán.
- Có tài liệu về cách tạo, cập nhật và hủy môi trường.
- Có cấu hình mặc định và phần ghi đè theo môi trường.
- Có schema hoặc kiểm tra hợp lệ cho file cấu hình.
- Có phiên bản công cụ và provider được pin.
- Có quy định owner và review cho các thay đổi nhạy cảm.
- Không lưu secret, state file nhạy cảm hoặc dữ liệu thật trong repository.

README nên nêu lệnh hoặc pipeline chuẩn, quyền cần có, điều kiện đầu vào, kết quả dự kiến, cách xem log và cách dọn tài nguyên. Không để thao tác quan trọng chỉ tồn tại trong trí nhớ của một thành viên.

## 5. Tách cấu hình chung và cấu hình theo môi trường

Các môi trường thường chia sẻ phần lớn cấu trúc nhưng khác nhau về quy mô, endpoint, quota, dịch vụ giả lập và mức độ bảo vệ. Nên dùng một cấu hình nền cùng các overlay có mục đích.

Ví dụ một file cấu hình nền:

~~~yaml
environment:
  name: test
  region: ap-southeast
  labels:
    owner: validation-team
    managed-by: environment-pipeline

application:
  artifact: registry.example.invalid/commerce-api@sha256:REPLACE_WITH_DIGEST
  replicas: 1
  health_path: /health/ready

database:
  engine: postgres
  version: "16"
  storage_class: test-standard

test_runner:
  image: registry.example.invalid/test-runner@sha256:REPLACE_WITH_DIGEST
  workers: 2
  timeout_seconds: 900
~~~

Một overlay CI có thể ghi đè giá trị cần thiết:

~~~yaml
environment:
  name: ci
  labels:
    lifecycle: ephemeral

application:
  replicas: 1

database:
  storage_class: ci-temporary

test_runner:
  workers: 4
  timeout_seconds: 600
~~~

Ví dụ chỉ minh họa cách chia lớp. Tên trường và cú pháp phải khớp với schema và công cụ thực tế của dự án.

Thứ tự hợp nhất cấu hình cần được quy định rõ, chẳng hạn:

1. Giá trị mặc định đã được phiên bản hóa.
2. Overlay của loại môi trường.
3. Tham số của lần chạy được cho phép.
4. Secret được cấp qua secret manager tại runtime.

Không để một giá trị có thể bị ghi đè âm thầm từ nhiều nguồn. Pipeline nên xuất bản bản cấu hình đã hợp nhất sau khi loại bỏ secret để phục vụ review và truy vết. Nếu cùng một tham số được khai báo nhiều nơi, cần chỉ rõ nguồn nào có độ ưu tiên cao hơn.

## 6. Dùng Infrastructure as Code để tạo hạ tầng

IaC mô tả hạ tầng mong muốn bằng file khai báo hoặc code. Công cụ IaC so sánh cấu hình với trạng thái thực tế và tạo kế hoạch thay đổi trước khi áp dụng.

Một quy trình điển hình:

1. Khai báo tài nguyên cần có và quan hệ phụ thuộc.
2. Kiểm tra cú pháp, schema và quy tắc chính sách.
3. Tạo plan để xem tài nguyên sẽ được thêm, sửa hoặc xóa.
4. Review plan và phạm vi tác động.
5. Apply bằng danh tính có quyền phù hợp.
6. Kiểm tra tài nguyên sau khi tạo.
7. Lưu trạng thái, output không nhạy cảm và bằng chứng triển khai.

Ví dụ khai báo hạ tầng với Terraform:

~~~hcl
variable "environment_name" {
  type = string
}

variable "instance_count" {
  type    = number
  default = 1
}

resource "example_compute_instance" "test_runner" {
  count = var.instance_count

  name = format("%s-runner-%d", var.environment_name, count.index + 1)

  labels = {
    environment = var.environment_name
    managed_by  = "terraform"
  }
}
~~~

Tên provider và resource ở ví dụ là minh họa, không phải resource của một cloud cụ thể. Khi áp dụng thật, cần dùng provider chính thức, pin phiên bản provider và kiểm tra schema theo phiên bản đó.

### 6.1. Quản lý state của IaC

State liên kết cấu hình khai báo với tài nguyên thực tế. Với môi trường dùng chung hoặc pipeline chạy đồng thời, nên lưu state ở backend được kiểm soát, có quyền truy cập giới hạn, mã hóa và cơ chế khóa khi công cụ hỗ trợ.

Không commit state chứa thông tin nhạy cảm vào repository. Không để nhiều pipeline đồng thời sửa cùng một state mà không có khóa. Trước khi thay đổi state hoặc import tài nguyên hiện có, cần xác định owner và kế hoạch phục hồi.

### 6.2. Kiểm tra plan trước khi apply

Plan là bằng chứng quan trọng cho biết thay đổi sẽ tác động đến môi trường. Cần rà soát:

- Tài nguyên mới được tạo có đúng môi trường và owner không.
- Tài nguyên nào sẽ bị thay thế hoặc xóa.
- Thay đổi mạng, quyền hoặc firewall có mở rộng phạm vi truy cập không.
- Chi phí và quota có vượt giới hạn không.
- Thay đổi có ảnh hưởng đến môi trường khác hoặc state dùng chung không.
- Có dữ liệu cần giữ lại trước khi thay đổi hay không.

Không áp dụng một plan đã cũ nếu cấu hình, state hoặc commit đã thay đổi kể từ lúc tạo plan. Tạo lại plan và review phiên bản mới.

## 7. Quản lý cấu hình máy và nền tảng

IaC thường tạo tài nguyên nền; công cụ quản lý cấu hình hoặc image build có thể cài đặt và cấu hình phần mềm bên trong. Ví dụ, một VM cần đúng hệ điều hành, runtime, chứng chỉ CA, agent quan sát và công cụ hỗ trợ test.

Cách quản lý phổ biến:

- Tạo image nền đã được kiểm tra và định danh bằng version hoặc digest.
- Dùng playbook hoặc manifest để cấu hình package, service và policy.
- Khai báo phiên bản runtime, browser và driver tương thích.
- Kiểm tra cấu hình sau khi cài đặt.
- Không cài package mới nhất một cách không kiểm soát trong mỗi lần chạy.
- Lưu log cài đặt và kết quả kiểm tra vào artifact của pipeline.

Nếu dùng container, image nên được build từ Dockerfile hoặc build definition có quản lý phiên bản. Pin base image và dependency, quét lỗ hổng theo chính sách và tham chiếu image bằng digest khi triển khai môi trường cần tái lập.

Ví dụ Dockerfile cho test runner:

~~~dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /workspace
COPY build/libs/test-runner.jar /workspace/test-runner.jar

ENTRYPOINT ["java", "-jar", "/workspace/test-runner.jar"]
~~~

Đây là ví dụ cấu trúc. Phiên bản base image, nguồn registry và cách đóng gói phải được dự án lựa chọn và kiểm soát. Không sử dụng tag trôi nổi như latest cho môi trường cần tái lập; nên pin tag bất biến hoặc digest.

## 8. Quản lý cấu hình ứng dụng

Cấu hình ứng dụng thường gồm endpoint của dịch vụ phụ thuộc, cổng, timeout, feature flag, giới hạn retry, mức log và thông số kết nối. Các giá trị này nên được khai báo tách biệt với binary hoặc image của ứng dụng.

Các nguyên tắc:

- Một artifact ứng dụng có thể được triển khai qua nhiều môi trường bằng cấu hình tương ứng.
- Cấu hình môi trường được version hóa và review cùng thay đổi.
- Giá trị mặc định an toàn; không tự bật debug hoặc endpoint quản trị công khai.
- Timeout và retry được đặt theo đặc tính dịch vụ, tránh giá trị tùy tiện.
- Feature flag dùng cho test cần được ghi nhận cùng Run ID.
- Cấu hình cuối cùng được tổng hợp và lưu bản đã loại bỏ secret.
- Thay đổi cấu hình có thể được triển khai và rollback độc lập khi kiến trúc cho phép.

Không đóng cứng URL staging hoặc credential vào mã ứng dụng. Với cấu hình cần thay đổi theo từng lần chạy, truyền qua tham số được xác thực và ghi lại giá trị không nhạy cảm trong báo cáo.

## 9. Quản lý secret và danh tính

Môi trường kiểm thử vẫn cần bảo vệ credential. Test database, API sandbox, registry và service account đều có thể dùng secret. Quản lý phiên bản không đồng nghĩa lưu secret trong Git.

Thực hành phù hợp:

- Lưu secret trong secret manager hoặc cơ chế bảo mật của CI.
- Chỉ lưu tên secret, đường dẫn tham chiếu hoặc version identifier trong cấu hình.
- Dùng danh tính riêng cho từng môi trường và từng pipeline khi cần.
- Cấp quyền tối thiểu theo nhiệm vụ.
- Ưu tiên credential ngắn hạn hoặc cơ chế cấp token tự động.
- Luân chuyển secret và thu hồi credential không còn sử dụng.
- Che secret trong log, trace, command output và artifact.
- Không truyền secret qua tham số dòng lệnh hoặc commit vào file cấu hình.

Ví dụ tham chiếu secret:

~~~yaml
database:
  username: test_runner
  password_secret_ref: secret-manager://testing/ci/database-password
~~~

Chuỗi URI trên là ví dụ giả định. Công cụ triển khai cần phân giải tham chiếu qua danh tính được cấp quyền. Pipeline không nên in giá trị secret sau khi phân giải.

Cũng cần phân biệt danh tính dùng để tạo hạ tầng với danh tính mà ứng dụng hoặc test runner sử dụng. Tài khoản provisioning thường có quyền rộng hơn; chỉ job tạo hạ tầng mới nên được cấp quyền đó. Job chạy test chỉ cần quyền truy cập ứng dụng, dữ liệu và artifact cần thiết.

## 10. Chuẩn bị dữ liệu và dịch vụ phụ thuộc

Môi trường được tạo thành công vẫn chưa sẵn sàng nếu thiếu dữ liệu hoặc dịch vụ phụ thuộc. Data provisioning cần là bước riêng trong pipeline và có thể tái lập.

Một quy trình chuẩn bị dữ liệu có thể gồm:

1. Xác định schema và phiên bản migration.
2. Tạo database hoặc namespace riêng cho môi trường.
3. Nạp fixture hoặc dữ liệu tổng hợp theo dataset version.
4. Kiểm tra số lượng, quan hệ và trạng thái bản ghi.
5. Tạo tài khoản, role và dữ liệu tham chiếu cần thiết.
6. Xác minh test runner có thể đọc hoặc thao tác trong phạm vi cho phép.
7. Lưu kết quả seed và định danh dataset.

Ưu tiên dữ liệu tổng hợp. Nếu cần dữ liệu có nguồn gốc từ production, phải có phê duyệt và quy trình làm sạch hoặc giả danh hóa phù hợp. Không sao chép dữ liệu nhạy cảm sang môi trường test mà không có kiểm soát.

Dịch vụ phụ thuộc có thể là database, cache, queue, identity provider, object storage hoặc API sandbox. Có thể dùng service container, mock hoặc stub cho các test không cần tích hợp thật. Tuy nhiên, cần phân biệt test dùng dịch vụ giả lập với test đã xác minh tương tác thật; báo cáo phải thể hiện đúng loại môi trường được sử dụng.

## 11. Tạo môi trường tạm thời theo lần chạy

Môi trường tạm thời (ephemeral environment) được tạo cho một pull request, build hoặc Run ID và được hủy sau khi hoàn tất. Cách này giúp tăng khả năng cô lập, giảm xung đột dữ liệu và tránh tích tụ môi trường không còn sử dụng.

Một môi trường tạm thời nên có:

- Định danh duy nhất, ví dụ theo pull request hoặc Run ID.
- Tài nguyên có label owner, purpose, created-at và expiry.
- Namespace hoặc database riêng.
- Endpoint có thể được pipeline truyền cho test runner.
- Secret và danh tính có phạm vi giới hạn.
- Chính sách timeout và tự động cleanup.
- Bằng chứng về tạo, kiểm tra và hủy môi trường.

Luồng thực hiện:

~~~text
Commit / Pull Request
        |
        v
Resolve versioned configuration
        |
        v
Validate and plan
        |
        v
Provision infrastructure
        |
        v
Deploy pinned application image
        |
        v
Apply app config and secrets
        |
        v
Provision test data and dependencies
        |
        v
Readiness and smoke checks
        |
        v
Run selected test suite
        |
        v
Collect reports and evidence
        |
        v
Cleanup temporary environment
~~~

Không phải mọi môi trường đều nên bị hủy ngay sau test. Môi trường phục vụ điều tra lỗi có thể được giữ lại trong một khoảng thời gian có giới hạn, nhưng cần owner, lý do, expiry và quyền truy cập rõ ràng. Nếu cleanup thất bại, tạo cảnh báo hoặc tác vụ xử lý thay vì bỏ qua.

## 12. Kiểm tra tính hợp lệ và readiness

Sau khi tạo môi trường, cần xác minh nó thực sự đáp ứng điều kiện kiểm thử. Không nên chỉ dựa vào exit code của công cụ provisioning.

Các lớp kiểm tra:

| Kiểm tra | Nội dung xác minh |
|---|---|
| Cấu hình | File hợp lệ theo schema; giá trị bắt buộc tồn tại |
| Hạ tầng | Tài nguyên ở trạng thái mong muốn; network và storage sẵn sàng |
| Nền tảng | Runtime, database và dịch vụ nền đúng phiên bản |
| Ứng dụng | Đúng artifact, endpoint và cấu hình đã triển khai |
| Readiness | Health endpoint và phụ thuộc cần thiết hoạt động |
| Danh tính | Runner và ứng dụng truy cập bằng đúng principal |
| Quyền | Thao tác được phép thành công, thao tác không được phép bị từ chối |
| Dữ liệu | Schema, fixture, số lượng và trạng thái bản ghi đạt |
| Quan sát | Log, metric, trace và correlation ID có thể truy cập |
| Cleanup | Tài nguyên được gắn nhãn và có cơ chế dọn dẹp |

Cần phân biệt liveness và readiness. Liveness chỉ cho biết tiến trình còn hoạt động; readiness xác nhận thành phần đủ điều kiện nhận công việc. Một API có thể trả health OK trong khi database chưa sẵn sàng hoặc dữ liệu seed chưa hoàn tất.

Readiness check nên có timeout, retry có giới hạn và thông báo lỗi chỉ rõ thành phần không đạt. Nếu ứng dụng chưa sẵn sàng do phụ thuộc, giữ trạng thái môi trường là NOT READY hoặc BLOCKED thay vì chạy suite rồi tạo hàng loạt FAIL giả.

## 13. Phát hiện và xử lý configuration drift

Configuration drift là sự khác biệt giữa cấu hình khai báo trong repository và trạng thái thực tế của môi trường. Drift có thể xuất hiện do thao tác thủ công, thay đổi ngoài pipeline, cập nhật tự động, secret rotation hoặc công cụ khác sửa tài nguyên.

Hậu quả thường gặp:

- Hai môi trường được cho là giống nhau nhưng hành vi khác nhau.
- Test pass ở staging nhưng fail ở CI hoặc ngược lại.
- Một thay đổi thủ công bị mất khi pipeline apply lại cấu hình.
- Khó xác định phiên bản nào đã tạo ra kết quả kiểm thử.
- Quyền truy cập hoặc cấu hình mạng vượt khỏi chính sách.

Cách kiểm soát:

1. Chạy plan hoặc drift detection theo lịch và trước các lần chạy quan trọng.
2. So sánh trạng thái thực tế với revision cấu hình đã triển khai.
3. Ghi nhận tài nguyên và tham số khác biệt.
4. Xác định thay đổi hợp lệ hay ngoài quy trình.
5. Khôi phục từ cấu hình chuẩn hoặc cập nhật repository qua review nếu thay đổi được chấp nhận.
6. Chạy lại readiness và các test bị ảnh hưởng.
7. Lưu kết quả drift check cùng Run ID hoặc deployment ID.

Không tự động ghi đè mọi drift nếu có nguy cơ xóa dữ liệu hoặc làm gián đoạn môi trường đang được sử dụng. Với thay đổi có tác động, cần plan, review và cơ chế phục hồi. Mục tiêu là đưa trạng thái về một cấu hình được quản lý, không tạo thêm thay đổi không kiểm soát.

## 14. Quản lý thay đổi, phiên bản và rollback

Mỗi lần triển khai môi trường nên liên kết với các định danh bất biến hoặc có thể truy vết:

- Git commit của repository cấu hình.
- Phiên bản module IaC và provider.
- Phiên bản image hoặc digest của ứng dụng và runner.
- Phiên bản runtime và database engine.
- Dataset version và schema migration.
- Phiên bản cấu hình ứng dụng đã hợp nhất.
- Phiên bản pipeline hoặc script provisioning.

Một thay đổi cấu hình nên đi qua quy trình tương tự thay đổi code:

1. Tạo branch và sửa file cấu hình.
2. Chạy formatter, schema validation, lint và policy check.
3. Tạo plan hoặc diff.
4. Review tác động, quyền, chi phí và rủi ro dữ liệu.
5. Merge theo quy trình của repository.
6. Triển khai bằng pipeline với commit đã xác định.
7. Chạy readiness và smoke check.
8. Ghi deployment record và kết quả kiểm thử.

Rollback cấu hình cần được thiết kế trước. Có thể quay về revision trước, triển khai image đã biết hoặc khôi phục tham số ứng dụng. Tuy nhiên, rollback hạ tầng không phải lúc nào cũng đảo ngược được migration hoặc thay đổi dữ liệu. Với schema, cần kế hoạch tương thích ngược, backup và migration tiến/lùi được kiểm tra. Không chạy rollback tự động nếu thao tác có thể làm mất dữ liệu mà chưa có phương án phục hồi.

## 15. Chính sách phân quyền và an toàn cho môi trường

Môi trường kiểm thử thường chứa dữ liệu tổng hợp, nhưng vẫn có thể kết nối đến dịch vụ nội bộ và chứa credential có giá trị. Cần áp dụng kiểm soát tương ứng:

- Phân tách network của test và production.
- Chỉ mở cổng và endpoint cần thiết.
- Không dùng chung credential production cho test.
- Giới hạn quyền provisioning và quyền chạy test.
- Dùng namespace, tenant và database riêng.
- Gắn nhãn owner và expiry cho tài nguyên.
- Mã hóa dữ liệu lưu trữ và kết nối theo yêu cầu.
- Giới hạn quyền đọc log và artifact.
- Thu hồi quyền và xóa secret khi môi trường hết vòng đời.
- Ghi audit event cho thay đổi hạ tầng và quyền.

Đối với test bảo mật hoặc phân quyền, môi trường cần được cô lập và có dữ liệu giả lập. Không chạy test có khả năng thay đổi hoặc xóa dữ liệu trên môi trường dùng chung nếu chưa xác định rõ phạm vi và biện pháp khôi phục.

## 16. Ví dụ quy trình tạo môi trường cho pull request

Giả sử nhóm cần một môi trường kiểm thử API đơn hàng cho mỗi pull request. Cấu hình được lưu trong repository; ứng dụng và runner được build thành image; database được tạo riêng; fixture dùng dữ liệu tổng hợp.

| Giai đoạn | Đầu vào | Kết quả cần lưu |
|---|---|---|
| Resolve config | Commit cấu hình, overlay CI | Revision và cấu hình đã hợp nhất |
| Validate | Schema, lint, policy | Kết quả kiểm tra cấu hình |
| Plan | IaC và state | Plan, danh sách tài nguyên thay đổi |
| Provision | Plan đã được duyệt | Environment ID, endpoint và resource labels |
| Deploy | Artifact digest | Deployment ID và image digest |
| Configure | App config và secret references | Config revision đã loại secret |
| Seed | Schema và dataset version | Seed log và dataset ID |
| Readiness | Endpoint, dependency và identity | Health result và preflight report |
| Test | Selector, test list và Run ID | Test report, log và evidence |
| Cleanup | Environment ID và expiry | Cleanup result và tài nguyên còn lại nếu có |

Nếu một bước thất bại, pipeline cần dừng ở trạng thái phù hợp, giữ lại log và chỉ dọn những tài nguyên có thể dọn an toàn. Ví dụ, nếu provisioning thành công nhưng seed dữ liệu thất bại, các test phụ thuộc vào dataset phải ở trạng thái BLOCKED. Báo cáo không nên ghi toàn bộ test là FAIL vì ứng dụng chưa được kiểm tra.

Nếu một test phát hiện lỗi, nhóm có thể giữ môi trường tạm thời trong thời gian điều tra. Việc giữ lại cần được ghi rõ lý do, owner, thời hạn và trạng thái cleanup sau khi điều tra kết thúc.

## 17. Mẫu manifest môi trường

Có thể dùng manifest dưới đây làm điểm khởi đầu cho một môi trường kiểm thử. Các trường là ví dụ khái niệm; cần điều chỉnh theo schema và công cụ triển khai của dự án.

~~~yaml
apiVersion: testing.example.invalid/v1
kind: TestEnvironment

metadata:
  name: order-api-ci
  owner: validation-team
  purpose: pull-request
  ttl: 8h

spec:
  source:
    config_revision: REPLACE_WITH_GIT_COMMIT
    application_image: registry.example.invalid/orders-api@sha256:REPLACE_WITH_DIGEST
    runner_image: registry.example.invalid/test-runner@sha256:REPLACE_WITH_DIGEST

  infrastructure:
    profile: ci-small
    network_profile: isolated-test
    database:
      engine: postgres
      version: "16"
      storage_profile: temporary

  application:
    replicas: 1
    readiness_path: /health/ready
    config_ref: config://test-environments/ci/order-api

  secrets:
    - name: database-password
      ref: secret-manager://testing/ci/order-db-password

  test:
    suite: order-api-smoke
    dataset: orders-fixture-v4
    workers: 2

  cleanup:
    enabled: true
    preserve_on_failure: false
~~~

Manifest không phải một chuẩn chung. Tên resource, API version, tham chiếu cấu hình và secret URI phải do nền tảng của dự án định nghĩa. Không đưa giá trị secret thực vào manifest. Nếu có chính sách giữ môi trường khi test fail, cần thêm thời hạn và owner thay vì giữ vô thời hạn.

## 18. Checklist hoàn tất tạo môi trường

~~~markdown
# Test environment provisioning checklist

## Cấu hình và phiên bản
- [ ] Repository cấu hình và commit đã được xác định
- [ ] Overlay đúng môi trường đã được chọn
- [ ] Schema, lint và policy validation đạt
- [ ] Provider, module, image và dependency được pin phiên bản
- [ ] Cấu hình hợp nhất đã được lưu sau khi loại secret

## Hạ tầng và nền tảng
- [ ] Plan đã được kiểm tra
- [ ] Tài nguyên được tạo trong đúng vùng và network
- [ ] Runtime, database và dịch vụ phụ thuộc đúng phiên bản
- [ ] Tài nguyên có owner, purpose và expiry
- [ ] State được lưu ở backend an toàn

## Ứng dụng và bảo mật
- [ ] Đúng artifact digest đã được triển khai
- [ ] Cấu hình ứng dụng đúng revision
- [ ] Secret được cấp qua secret manager
- [ ] Danh tính và quyền theo nguyên tắc tối thiểu
- [ ] Log và artifact không chứa secret

## Dữ liệu và readiness
- [ ] Schema/migration tương thích
- [ ] Dataset version và seed result đã được ghi
- [ ] Dữ liệu kiểm thử an toàn và được cô lập
- [ ] Health/readiness và phụ thuộc đã được xác minh
- [ ] Test runner truy cập được endpoint và artifact

## Vận hành và vòng đời
- [ ] Environment ID liên kết với Run ID
- [ ] Drift check đã được thực hiện khi cần
- [ ] Bằng chứng provisioning và deployment đã được lưu
- [ ] Có kế hoạch rollback hoặc phục hồi phù hợp
- [ ] Cleanup và xử lý tài nguyên còn sót đã được xác định
~~~

Checklist có thể được chuyển thành các bước kiểm tra tự động. Điều kiện bắt buộc không đạt phải làm pipeline dừng hoặc đánh dấu BLOCKED theo chính sách, kèm thông tin thành phần chưa sẵn sàng.

## 19. Nguyên tắc vận hành lâu dài

Cấu hình môi trường là một phần của sản phẩm kiểm thử và cần được bảo trì như code. Khi thay đổi ứng dụng, schema, runtime hoặc dịch vụ phụ thuộc, nhóm phải đánh giá tác động đến manifest, IaC, image, dữ liệu và pipeline.

Nên duy trì:

- Một nguồn cấu hình chuẩn có quản lý phiên bản cho mỗi loại môi trường.
- Quy trình review và phê duyệt cho thay đổi hạ tầng, mạng và quyền.
- Phiên bản bất biến cho artifact, image, module và dataset.
- Schema validation, lint, policy check và drift detection tự động.
- Tách biệt cấu hình chung, overlay và secret.
- Cơ chế tạo môi trường tạm thời có TTL và cleanup.
- Bằng chứng về revision cấu hình, plan, deployment, readiness và test run.
- Quy trình rollback, backup và phục hồi dữ liệu được kiểm tra.
- Rà soát tài nguyên tồn đọng, credential và quyền theo lịch.

Một môi trường kiểm thử có thể tái lập khi nhóm biết cấu hình nào đã tạo ra nó, phiên bản nào đã được triển khai, dữ liệu nào đã được nạp và các kiểm tra readiness nào đã đạt. Chuỗi truy vết cần được giữ từ **repository cấu hình → plan → provisioning → deployment → cấu hình và dữ liệu → readiness → test run → bằng chứng → cleanup**. Khi chuỗi này được tự động hóa và quản lý phiên bản, kết quả kiểm thử sẽ ổn định hơn, dễ điều tra và có thể tái tạo khi cần.

