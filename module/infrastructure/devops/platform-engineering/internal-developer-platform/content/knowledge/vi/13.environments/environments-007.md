# Giữ khả năng tái tạo môi trường từ đầu vào có phiên bản

Internal Developer Platform (IDP) giúp lập trình viên tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một môi trường phát triển hoặc kiểm thử chỉ có thể được tạo lại đáng tin cậy khi tổ chức biết chính xác những đầu vào nào đã tạo ra nó: mã nguồn, template, module Infrastructure as Code (IaC), provider, image, dependency, cấu hình, policy và các tham chiếu đến dịch vụ bên ngoài.

Nếu các đầu vào này dùng nhãn có thể thay đổi như `latest`, phụ thuộc vào giá trị mặc định không được ghi nhận hoặc được chỉnh sửa thủ công ngoài quy trình, hai lần tạo môi trường từ cùng một yêu cầu có thể cho kết quả khác nhau. Khi đó, lỗi khó tái hiện, môi trường giữa các nhóm không đồng nhất và việc phục hồi sau sự cố trở nên chậm. IDP cần quản lý đầu vào như các phiên bản có thể truy vết, lưu lại cấu hình hiệu lực và cung cấp quy trình tái tạo có thể kiểm chứng.

## 1. Hiểu thế nào là tái tạo môi trường

Tái tạo môi trường là khả năng tạo lại một môi trường từ một tập đầu vào được xác định và lưu giữ. Mục tiêu không phải lúc nào cũng là tạo ra từng byte giống hệt hạ tầng cũ. Với dịch vụ cloud hoặc thành phần managed service, một số thuộc tính do nhà cung cấp quản lý có thể thay đổi theo thời gian. Điều cần đạt là mức tái tạo phù hợp với mục đích sử dụng và được mô tả rõ.

Có thể phân biệt ba mức:

| Mức | Ý nghĩa | Ví dụ |
|---|---|---|
| Tái tạo cấu hình (configuration reproducibility) | Tạo lại cùng cấu hình mong muốn và cùng phiên bản đầu vào đã khai báo | Cùng module IaC, profile, provider và policy version |
| Tái tạo chức năng (functional reproducibility) | Môi trường mới hoạt động tương đương theo các kiểm tra và hành vi đã xác định | API có cùng contract, kết nối và khả năng xử lý như môi trường tham chiếu |
| Tái tạo chính xác (bit-for-bit reproducibility) | Tạo ra artifact hoặc đầu ra giống hệt về nội dung nhị phân | Build có dependency khóa phiên bản, toolchain và quy trình xác định |

Không phải mọi môi trường đều có thể hoặc cần tái tạo bit-for-bit. Một database managed service có thể nhận bản vá của nhà cung cấp trong khi vẫn giữ engine version tương thích. Một IP address hoặc hostname được cấp mới có thể khác. Hãy xác định thuộc tính nào cần giữ nguyên, thuộc tính nào chỉ cần tương đương về chức năng và thuộc tính nào được phép thay đổi.

## 2. Xác định đầy đủ đầu vào tạo nên môi trường

Muốn tái tạo được, cần biết những thành phần nào ảnh hưởng đến kết quả. Chỉ lưu mã nguồn và file IaC thường chưa đủ.

| Nhóm đầu vào | Nội dung cần quản lý | Ví dụ định danh hoặc phiên bản |
|---|---|---|
| Mã nguồn | Commit, tag hoặc revision đã được chọn | Git commit SHA |
| Template dịch vụ | Cấu trúc project và quy tắc khởi tạo | Template ID và version |
| Module IaC | Định nghĩa tài nguyên và module phụ thuộc | Module version hoặc immutable commit |
| Provider và toolchain | Provider cloud, Terraform/OpenTofu, plugin và CLI | Version constraint cùng lock file |
| Image nền và artifact | Image hệ điều hành, container, package hoặc binary | Image digest, artifact checksum |
| Dependency ứng dụng | Package, library và dependency bắc cầu | Lock file và checksum |
| Cấu hình môi trường | Profile, region, network mode, feature flags và tham số | Environment manifest version |
| Policy | Quy tắc bảo mật, quota và kiểm soát | Policy ID và version |
| Dữ liệu khởi tạo | Schema migration, seed dataset hoặc snapshot được phép | Migration revision, snapshot ID |
| Dịch vụ bên ngoài | API, DNS, certificate, managed service và endpoint | Resource ID, API version hoặc reference có phiên bản |
| Secret | Tham chiếu và quy tắc phiên bản secret | Secret reference và version ID |

Danh sách cần điều chỉnh theo loại môi trường. Môi trường kiểm thử tích hợp có thể phụ thuộc vào dataset và dịch vụ giả lập; môi trường production cần thêm artifact đã được phê duyệt, policy, backup và cấu hình phục hồi. Cần ghi nhận cả đầu vào gián tiếp như module gọi module khác hoặc image chứa toolchain được dùng trong build.

## 3. Dùng manifest làm bản mô tả đầu vào có phiên bản

Manifest môi trường là tài liệu có cấu trúc mô tả trạng thái mong muốn và các đầu vào cần thiết để tạo môi trường. Nó có thể được lưu trong repository hoặc registry được quản lý, gắn với một phiên bản rõ ràng và được review như mã nguồn.

Ví dụ manifest rút gọn:

```yaml
apiVersion: platform.example/v1
kind: Environment
metadata:
  name: orders-api-staging
  version: 4
  serviceId: svc-orders-api
spec:
  environment: staging
  source:
    repository: git.example/commerce/orders-api
    revision: 8c42a1f7
  template:
    id: web-service
    version: 2.4.1
  infrastructure:
    module: platform/database-service
    version: 3.2.1
    profile: standard
    region: ap-southeast-1
  runtime:
    image: registry.example/orders-api@sha256:abcdef0123456789
    packageLock: package-lock.json
  policy:
    baseline: platform-default
    version: 7
  configuration:
    featureSet: staging-v3
    secretRefs:
      - name: orders-api-db
        ref: vault://commerce/orders-api/staging-db
        version: 12
```

Đây là ví dụ cấu trúc khái niệm; schema và tên trường thực tế do nền tảng công bố. Manifest không nên chứa password, token hoặc private key. Nó lưu tham chiếu đến secret cùng phiên bản hoặc quy tắc phiên bản cần thiết. Các giá trị được cấp tự động như resource ID có thể được lưu trong trạng thái triển khai hoặc inventory, tách khỏi phần đầu vào khai báo.

Manifest cần có schema version để nền tảng biết cách diễn giải. Khi schema thay đổi, cần quy định migration hoặc compatibility. Không nên thay đổi ý nghĩa trường cũ mà không tăng phiên bản hoặc cung cấp bước chuyển đổi.

## 4. Pin phiên bản thay vì phụ thuộc vào nhãn thay đổi

Một nguồn gây mất khả năng tái tạo phổ biến là tham chiếu đến phiên bản không cố định. Ví dụ `latest`, `stable`, `main` hoặc một version range quá rộng có thể trỏ đến nội dung khác ở lần chạy tiếp theo.

Nên pin các thành phần quan trọng:

- Module IaC và module con bằng version đã phát hành hoặc commit bất biến.
- Provider và plugin bằng version constraint phù hợp cùng lock file chứa checksum.
- Container image bằng digest thay vì chỉ dùng tag có thể bị ghi đè.
- Package ứng dụng bằng lock file, checksum và registry đáng tin cậy.
- Template và golden path bằng version cụ thể.
- Policy bằng version hoặc revision đã được phê duyệt.
- Artifact triển khai bằng digest bất biến.

Ví dụ Terraform có thể dùng version constraint và commit lock file:

```hcl
terraform {
  required_version = "~> 1.9.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 5.82.0"
    }
  }
}
```

File `.terraform.lock.hcl` được tạo và lưu cùng mã IaC để ghi nhận provider selection và checksum. Version constraint xác định dải phiên bản được phép, còn lock file giúp lần khởi tạo sau chọn đúng provider đã khóa. Không nên xóa lock file chỉ để giải quyết một lỗi cài đặt mà chưa hiểu tác động.

Pin phiên bản không có nghĩa là giữ mãi phiên bản cũ. Nền tảng cần có quy trình nâng cấp định kỳ, kiểm thử tương thích, cập nhật manifest và lưu lịch sử phiên bản đã dùng. Khi có bản vá bảo mật khẩn cấp, có thể cần chủ động tạo phiên bản manifest mới và tái tạo môi trường theo quy trình ưu tiên.

## 5. Tái tạo artifact và dependency của ứng dụng

Hạ tầng giống nhau chưa chắc tạo ra ứng dụng giống nhau nếu dependency hoặc build tool thay đổi. Build cần được gắn với commit nguồn, toolchain, dependency lock file và tham số build.

Các thực hành quan trọng gồm:

- Dùng lock file cho package manager và kiểm tra checksum khi tải dependency.
- Pin phiên bản compiler, runtime, build tool và base image.
- Dùng image digest hoặc artifact digest trong manifest triển khai.
- Tạo artifact một lần trong pipeline và promote cùng artifact qua các môi trường.
- Lưu metadata build như commit SHA, build ID, toolchain version và dependency report.
- Hạn chế phụ thuộc vào package registry không kiểm soát hoặc nội dung có thể bị thay đổi sau khi phát hành.

Không nên build lại từ source ở mỗi môi trường nếu mục tiêu là promote cùng một bản đã kiểm tra. Ví dụ, build một container image cho `dev`, chạy kiểm thử, sau đó promote đúng digest sang `staging` và `production`. Cấu hình môi trường có thể khác, nhưng artifact ứng dụng cần được nhận diện rõ và không bị thay bằng tag mới.

## 6. Tách cấu hình môi trường khỏi artifact

Artifact nên chứa mã và dependency cần thiết để chạy. Cấu hình thay đổi theo môi trường nên được cung cấp khi triển khai hoặc khi ứng dụng khởi động, theo một hợp đồng rõ ràng.

Ví dụ, cùng một image `orders-api@sha256:...` có thể được chạy ở `dev` và `staging` với endpoint database, mức logging hoặc feature flag khác nhau. Các cấu hình này cần có schema, nguồn quản lý và phiên bản để môi trường có thể tái tạo.

Không nên đóng cứng endpoint production hoặc secret vào image. Cũng không nên sửa image sau khi build để phù hợp từng môi trường, vì khi đó digest không còn đại diện cho cùng một artifact. Hãy lưu cấu hình theo môi trường trong manifest hoặc hệ thống quản lý cấu hình và kiểm tra policy trước khi áp dụng.

## 7. Quản lý secret và dữ liệu bên ngoài một cách có thể tái lập

Secret là một trường hợp đặc biệt. Lưu giá trị secret trong manifest hoặc Git có thể giúp tái tạo về mặt cơ học nhưng tạo rủi ro lộ thông tin. Cách phù hợp là lưu tham chiếu và kiểm soát quyền truy cập.

Tùy yêu cầu, manifest có thể tham chiếu:

- Phiên bản secret cố định để tái tạo đúng một lần kiểm thử hoặc điều tra.
- Alias được quản lý như `current` để môi trường nhận giá trị mới sau khi xoay vòng.
- Một snapshot hoặc bản sao secret được tạo theo quy trình an toàn cho môi trường thử nghiệm.

Hai cách đầu có đặc tính khác nhau. Pin version giúp kết quả có thể tái hiện chính xác hơn nhưng cần quản lý vòng đời và khả năng thu hồi. Alias giúp xoay vòng dễ dàng nhưng cùng một manifest có thể nhận giá trị secret khác theo thời gian. Nên xác định lựa chọn theo mục tiêu, quyền và thời hạn sử dụng; không đưa secret production vào môi trường phát triển.

Dữ liệu khởi tạo cũng cần được quản lý. Một database thử nghiệm có thể cần schema migration và bộ dữ liệu seed đã phiên bản. Nếu dùng snapshot, cần biết snapshot ID, thời điểm tạo, schema version, nguồn dữ liệu và quy trình loại bỏ dữ liệu nhạy cảm. Dữ liệu có thể thay đổi liên tục nên đôi khi chỉ có thể tái tạo cấu trúc và dữ liệu mẫu, không thể tái tạo toàn bộ trạng thái tại một thời điểm.

## 8. Phân biệt manifest, state và dữ liệu được cấp phát

Manifest mô tả đầu vào và trạng thái mong muốn. State hoặc inventory ghi nhận tài nguyên thực tế đã được tạo cùng định danh và quan hệ của chúng. Hai loại dữ liệu này có vai trò khác nhau.

| Thành phần | Vai trò | Cách quản lý |
|---|---|---|
| Manifest | Mô tả điều người dùng yêu cầu và phiên bản đầu vào | Version control, review, schema validation |
| IaC state | Ánh xạ cấu hình quản lý với tài nguyên thực tế | Backend an toàn, locking, backup và phân quyền |
| Resource inventory | Ghi nhận ID, endpoint, owner và trạng thái tài nguyên | Đồng bộ từ cloud/API và service catalog |
| Execution record | Ghi lại lần chạy, kết quả, log tham chiếu và module version | Lưu theo request ID và retention policy |

Không thể tái tạo môi trường chỉ bằng cách sao chép state file. State thường chứa metadata nhạy cảm và tham chiếu tài nguyên; nó không thay thế manifest hay module. Cũng không nên xóa state để “tạo lại từ đầu” khi tài nguyên vẫn tồn tại, vì có thể làm mất liên kết quản lý và gây tạo trùng.

Với Terraform hoặc công cụ tương tự, backend state cần có locking hoặc cơ chế tránh hai lần apply đồng thời, versioning/backup và quyền truy cập tối thiểu. Việc khôi phục state phải theo runbook, đối chiếu với tài nguyên thực tế và ghi audit.

## 9. Tạo môi trường qua pipeline có thể truy vết

Quy trình tái tạo nên chạy qua pipeline hoặc workflow được quản lý thay vì thao tác thủ công không có dấu vết. Mỗi lần chạy cần lưu manifest version, source revision, module và provider version, artifact digest, policy version, người yêu cầu, thời điểm và kết quả.

Một pipeline tham khảo:

```mermaid
flowchart TD
    A[Chọn manifest version] --> B[Kiểm tra schema và đầu vào]
    B --> C[Resolve module, provider, image và dependency đã pin]
    C --> D[Kiểm tra quyền và policy]
    D --> E[Render / IaC plan]
    E --> F[Policy check trên cấu hình dự kiến]
    F --> G[Approval nếu cần]
    G --> H[Provision / deploy]
    H --> I[Health check và kiểm tra chức năng]
    I --> J[Lưu provenance và execution record]
```

Pipeline nên có chế độ `plan` hoặc preview để người dùng biết tài nguyên nào sẽ được tạo hoặc thay đổi trước khi thực thi. Với production hoặc thay đổi có tác động lớn, approval cần gắn với nội dung plan và artifact cụ thể. Nếu manifest hoặc plan thay đổi sau approval, cần đánh giá lại.

## 10. Giữ tính xác định và kiểm soát phụ thuộc theo thời gian

Ngay cả khi mọi phiên bản được pin, kết quả vẫn có thể thay đổi do phụ thuộc bên ngoài. Ví dụ: API cloud thay đổi hành vi, image registry xóa artifact, certificate hết hạn, DNS được cập nhật hoặc managed database được nhà cung cấp vá.

Để kiểm soát các yếu tố này:

- Ghi nhận region, account/project, API version và loại dịch vụ được sử dụng.
- Dùng registry có retention phù hợp cho image và package cần tái tạo.
- Ghi lại digest, checksum hoặc snapshot reference của đầu vào bên ngoài khi có thể.
- Kiểm tra tính sẵn có của module, artifact và package trước khi bắt đầu provisioning.
- Mô tả các phụ thuộc không thể pin và cách xác minh tương thích.
- Lưu thời điểm thực thi để đặt kết quả trong đúng bối cảnh thời gian.

Không phải mọi đầu vào đều bất biến. Với thành phần managed service, cần lưu phiên bản engine, cấu hình, region và các tùy chọn bảo trì mà nhà cung cấp công bố. Nếu nhà cung cấp tự động cập nhật thành phần nền, mục tiêu nên là tái tạo chức năng trong phạm vi tương thích, không hứa rằng toàn bộ trạng thái nội bộ sẽ giống hệt.

## 11. Kiểm soát drift giữa trạng thái mong muốn và thực tế

Sau khi môi trường được tạo, người dùng hoặc hệ thống khác có thể thay đổi tài nguyên trực tiếp. Configuration drift xảy ra khi trạng thái thực tế khác với manifest hoặc cấu hình được quản lý.

IDP nên thực hiện kiểm tra định kỳ hoặc theo sự kiện để phát hiện drift. Kết quả cần cho biết:

- Tài nguyên và thuộc tính nào đã thay đổi.
- Giá trị mong muốn và giá trị quan sát được.
- Nguồn hoặc thời điểm phát hiện thay đổi.
- Sai lệch có được policy cho phép hay không.
- Mức độ rủi ro và hành động khuyến nghị.

Không phải mọi drift đều cần tự động sửa. Thay đổi tạm thời có approval có thể được ghi nhận như ngoại lệ. Sai lệch về bảo mật như public exposure trái policy cần được xử lý ưu tiên. Trước khi tự động reconcile, nền tảng phải biết hành động có an toàn, có thể lặp và có gây gián đoạn workload hay không.

Manifest có phiên bản giúp xác định cấu hình mong muốn tại thời điểm triển khai. Nếu người dùng thay đổi trực tiếp tài nguyên, nhóm có thể quyết định đưa thay đổi hợp lệ trở lại manifest qua pull request hoặc khôi phục tài nguyên theo quy trình đã công bố.

## 12. Tái tạo và promote môi trường nhất quán

Các môi trường `dev`, `staging` và `production` thường cần cấu hình khác nhau nhưng vẫn phải dựa trên cùng một hợp đồng và nguồn artifact. Không nên sao chép thủ công các file cấu hình rồi để chúng trôi dạt theo thời gian.

Một mô hình phổ biến:

- Dùng chung template, module và artifact đã pin.
- Quản lý cấu hình riêng theo môi trường bằng manifest hoặc overlay có phiên bản.
- Áp dụng policy theo môi trường, chẳng hạn giới hạn dữ liệu, quyền, network và approval.
- Promote cùng artifact digest qua các môi trường.
- Lưu execution record để biết môi trường nào đang chạy artifact và cấu hình nào.

Ví dụ, `dev` có thể dùng profile nhỏ và dữ liệu giả lập; `staging` dùng cấu hình gần production và snapshot đã làm sạch; `production` dùng quota, backup, network và approval nghiêm ngặt hơn. Cả ba vẫn có thể dùng cùng image digest và cùng phiên bản ứng dụng.

## 13. Kiểm chứng khả năng tái tạo

Một manifest có nhiều phiên bản không tự chứng minh môi trường tái tạo được. Cần chạy thử quy trình từ đầu vào đã lưu trong điều kiện xác định và kiểm tra kết quả.

Các kiểm tra hữu ích gồm:

1. Tạo môi trường mới từ manifest version đã chọn.
2. Xác minh module, provider, image và package được resolve đúng digest/version.
3. Kiểm tra cấu hình hạ tầng sau provisioning bằng policy và inventory.
4. Chạy health check, smoke test và integration test phù hợp.
5. Xác minh ứng dụng dùng đúng artifact digest và cấu hình môi trường.
6. Ghi lại thời gian, kết quả, các khác biệt được chấp nhận và phụ thuộc không thể tái tạo chính xác.
7. Hủy môi trường thử nghiệm theo quy trình để tránh rò rỉ tài nguyên và chi phí.

Với môi trường quan trọng, nên diễn tập định kỳ việc tái tạo sau sự cố hoặc từ một tài khoản/vùng dự phòng. Điều này phát hiện các dependency đã mất, credential hết hạn, module không còn truy cập được hoặc hướng dẫn phục hồi đã lỗi thời.

## 14. Ví dụ: tái tạo môi trường staging cho một dịch vụ

Nhóm `team-commerce` cần tái tạo `orders-api-staging` để điều tra một lỗi chỉ xuất hiện sau khi triển khai. Nhóm chọn manifest version `4`, trong đó ghi commit nguồn, template `2.4.1`, module IaC `3.2.1`, profile `standard`, image digest, policy version `7` và secret reference phù hợp với staging.

IDP kiểm tra schema, quyền và khả năng truy cập artifact. Pipeline tải đúng module và provider theo lock file, render IaC, đánh giá policy rồi tạo tài nguyên. Secret manager cấp secret staging cho workload identity. Sau khi cấp phát, hệ thống chạy smoke test, kiểm tra kết nối database và đối chiếu cấu hình thực tế với manifest. Execution record lưu các phiên bản đã dùng, request ID và kết quả kiểm tra.

Nếu lần tái tạo mới thất bại vì image digest không còn trong registry, hệ thống báo rõ dependency thiếu và không âm thầm dùng tag mới. Nhóm có thể khôi phục artifact từ registry lưu trữ hoặc tạo manifest version mới sau khi build và kiểm thử lại. Nếu một giá trị cấu hình đã thay đổi hợp lệ, nhóm ghi nhận khác biệt và cập nhật manifest qua quy trình review.

## 15. Đo chất lượng và độ tin cậy của quy trình tái tạo

Một số chỉ số giúp đánh giá khả năng tái tạo:

- Tỷ lệ môi trường tạo thành công từ manifest đã phát hành.
- Thời gian từ lúc yêu cầu đến khi môi trường đạt health check.
- Tỷ lệ đầu vào được pin đầy đủ và không dùng tham chiếu mutable.
- Số lỗi do dependency hoặc artifact không còn sẵn có.
- Số lần drift phát hiện được và thời gian xử lý.
- Tỷ lệ môi trường vượt qua kiểm tra chức năng sau tái tạo.
- Thời gian phục hồi môi trường quan trọng trong diễn tập.
- Số ngoại lệ hoặc thao tác thủ công cần thiết để hoàn tất.

Tỷ lệ tạo thành công cao nhưng phải sửa thủ công nhiều bước vẫn cho thấy hợp đồng chưa đầy đủ. Tỷ lệ drift thấp nhưng hệ thống không kiểm tra được tài nguyên cũng không phải bằng chứng tốt. Cần kết hợp số liệu pipeline, inventory, policy và phản hồi của nhóm phát triển.

## 16. Mẫu rà soát đầu vào có phiên bản

Trước khi công bố một hành trình tạo môi trường, nhóm nền tảng có thể dùng mẫu sau:

| Thành phần | Câu hỏi cần xác định |
|---|---|
| Manifest | Có schema, version và chủ sở hữu rõ ràng không? |
| Source revision | Commit hoặc tag nào tạo nên mã nguồn? |
| Template và module | Đã pin version hoặc immutable commit chưa? |
| Provider và toolchain | Có version constraint và lock file không? |
| Artifact và dependency | Có digest, checksum và lock file không? |
| Cấu hình | Giá trị theo môi trường được quản lý và version hóa ở đâu? |
| Policy | Policy ID/version nào được áp dụng? |
| Secret | Dùng reference nào, pin version hay alias, quyền truy cập ra sao? |
| Dữ liệu | Snapshot, migration hoặc seed data nào cần để tái tạo? |
| State và inventory | State được lưu, khóa, backup và đối chiếu thế nào? |
| Phụ thuộc ngoài | Thành phần nào không thể pin và cách kiểm tra tương thích? |
| Drift | Phát hiện, đánh giá và reconcile theo quy trình nào? |
| Kiểm chứng | Health check, smoke test và tiêu chí tương đương là gì? |
| Provenance | Có lưu người yêu cầu, request ID, phiên bản và kết quả thực thi không? |

Khả năng tái tạo môi trường bắt đầu từ việc quản lý đầy đủ và có phiên bản các đầu vào, sau đó thực thi chúng qua pipeline có kiểm soát và xác minh kết quả. Khi IDP lưu được manifest, artifact, module, policy và cấu hình hiệu lực cùng nguồn gốc, các nhóm có thể tạo lại môi trường để phát triển, kiểm thử, điều tra và phục hồi với ít phụ thuộc vào thao tác thủ công hơn.
