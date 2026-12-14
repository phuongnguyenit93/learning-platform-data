# Đầu vào từ nhánh, fork, yêu cầu hợp nhất và hệ thống ngoài

Trong module **DEVSECOPS_PIPELINE_SECURITY**, ranh giới tin cậy bắt đầu ngay khi pipeline nhận một sự kiện hoặc một thay đổi mã. Nhánh, fork, pull request, tag phát hành, webhook và lệnh kích hoạt từ hệ thống ngoài đều có thể làm pipeline chạy. Tuy nhiên, việc một sự kiện hợp lệ về mặt cú pháp hoặc được nền tảng CI tiếp nhận không chứng minh rằng mã, người gửi hay dữ liệu đi kèm sự kiện đó đáng tin cậy.

Một pipeline an toàn phải xác định được **ai hoặc hệ thống nào tạo đầu vào, đầu vào đến từ repository và ref nào, nội dung nào sẽ được thực thi, quyền nào được cấp cho job và điều kiện nào cho phép chuyển sang giai đoạn có đặc quyền cao hơn**. Đây là nền tảng để bảo vệ toàn bộ chuỗi CI/CD từ mã nguồn và định nghĩa workflow đến runner, secret, artifact và bước triển khai.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt mức độ tin cậy của nhánh nội bộ, nhánh chưa được bảo vệ, fork, pull request, tag và sự kiện từ hệ thống ngoài.
- Nhận diện các trường thông tin của sự kiện cần kiểm tra trước khi chạy mã hoặc cấp quyền cho job.
- Thiết kế workflow xử lý mã chưa tin cậy với token giới hạn, runner cách ly và không có secret nhạy cảm.
- Bảo vệ webhook, lệnh dispatch và luồng sự kiện giữa các workflow bằng xác thực, kiểm tra phạm vi, chống phát lại và kiểm soát dữ liệu.
- Liên kết kết quả kiểm tra với commit cụ thể và chỉ cho phép phát hành sau khi đầu vào, danh tính, artifact và chính sách đã được xác minh.

## 1. Sự kiện kích hoạt không phải là bằng chứng tin cậy

CI/CD thường được kích hoạt bởi một sự kiện: push, pull request, tạo tag, phát hành package, bình luận trên yêu cầu hợp nhất, webhook từ hệ thống quản lý công việc hoặc yêu cầu chạy workflow từ một dịch vụ khác. Sự kiện chỉ mô tả điều đã xảy ra theo góc nhìn của nền tảng phát sinh sự kiện. Pipeline phải tự xác định sự kiện đó có được phép dẫn đến hành động cụ thể hay không.

Ví dụ, một pull request có thể đến từ thành viên nội bộ hoặc từ fork công khai. Cả hai đều có thể hợp lệ và đều cần được kiểm tra, nhưng mã trong pull request vẫn là đầu vào chưa được tin cậy cho đến khi đáp ứng quy trình review và policy của repository đích. Tương tự, một webhook có chữ ký hợp lệ chứng minh thông điệp được gửi từ hệ thống giữ secret tương ứng; điều đó không tự động chứng minh nội dung của thông điệp an toàn hoặc người khởi tạo có quyền triển khai production.

Hãy tách ba câu hỏi:

1. **Tính xác thực của sự kiện:** Sự kiện có thực sự đến từ nền tảng hoặc danh tính được chấp nhận không?
2. **Mức độ tin cậy của nội dung:** Mã, ref, artifact và dữ liệu do sự kiện tham chiếu có được phép thực thi hoặc sử dụng không?
3. **Quyền của hành động tiếp theo:** Sự kiện và nội dung đó có đủ điều kiện để nhận token, secret, runner hoặc quyền triển khai nào?

Không nên suy ra câu trả lời cho cả ba câu hỏi từ một dấu hiệu đơn lẻ như tên nhánh `main`, nhãn `trusted`, tài khoản người gửi hay trạng thái workflow thành công.

## 2. Mô hình hóa nguồn gốc đầu vào

Trước khi chạy một job, pipeline cần ghi nhận và kiểm tra ngữ cảnh của sự kiện. Tùy nền tảng, tên trường có thể khác nhau, nhưng các thông tin quan trọng thường gồm:

| Thuộc tính | Ý nghĩa | Cách sử dụng an toàn |
|---|---|---|
| Event type | Loại sự kiện: push, pull request, release, dispatch, webhook... | Chỉ cho phép những loại sự kiện được định nghĩa cho workflow đó. |
| Actor / initiator | Người hoặc danh tính đã khởi tạo sự kiện | Kiểm tra quyền cần thiết; không dùng riêng tên tài khoản làm bằng chứng mã an toàn. |
| Source repository | Repository chứa mã hoặc dữ liệu đầu vào | Phân biệt repository gốc với fork; kiểm tra định danh repository theo allowlist. |
| Target repository | Repository nhận pull request hoặc đích xử lý | Xác minh đây là repository và dự án mà workflow dự kiến phục vụ. |
| Head ref và head SHA | Nhánh và commit ở phía nguồn | Gắn kết quả kiểm tra với SHA cụ thể; không chỉ tin tên nhánh có thể thay đổi. |
| Base ref và base SHA | Nhánh và commit đích của thay đổi | Kiểm tra thay đổi đang hướng tới nhánh/mốc nào và policy tương ứng. |
| Workflow identity | Workflow, phiên bản định nghĩa và nguồn gọi workflow | Xác định workflow có được quản lý và phê duyệt hay không. |
| Approval / environment | Phê duyệt và môi trường mà job muốn truy cập | Chỉ cấp quyền sau khi điều kiện bảo vệ của môi trường được thỏa mãn. |
| Payload / parameters | Dữ liệu bổ sung từ webhook, dispatch hoặc bình luận | Kiểm tra schema, kiểu, kích thước, phạm vi và cách sử dụng trước khi xử lý. |

Một bản ghi quyết định nên giữ được liên kết giữa event ID, actor, source/target repository, head/base SHA, workflow identity, kết quả kiểm tra và quyết định cấp quyền. Khi điều tra sự cố, các trường này giúp xác định chính xác đầu vào nào đã kích hoạt job và job đã sử dụng dữ liệu nào.

### Dùng định danh bất biến cho quyết định bảo mật

Tên nhánh và tag là tham chiếu có thể thay đổi. Một nhánh có thể nhận commit mới, bị force-push hoặc bị xóa rồi tạo lại. Một tag có thể bị di chuyển nếu repository không khóa tag. Vì vậy:

- Dùng commit SHA để xác định nội dung đã được kiểm tra.
- Gắn status check, review và attestation với đúng SHA mà chúng đánh giá.
- Khi cần kiểm tra trạng thái nhánh được bảo vệ, truy vấn policy của nền tảng hoặc dùng claim đáng tin cậy do nền tảng cung cấp; không tự suy luận từ chuỗi tên nhánh.
- Với release tag, hạn chế quyền tạo, sửa và xóa tag; xác minh tag trỏ tới commit được phép phát hành.
- Nếu ref thay đổi sau khi kiểm tra, chạy lại các kiểm tra bắt buộc cho SHA mới trước khi merge hoặc deploy.

Việc dùng SHA không thay thế review hay policy. Nó bảo đảm rằng kết quả kiểm tra đang nói về một nội dung xác định, thay vì một tên tham chiếu có thể trỏ sang nội dung khác.

## 3. Nhánh nội bộ và nhánh được bảo vệ

Nhánh trong repository chính thường có mức tin cậy cao hơn fork bên ngoài vì quyền tạo và sửa nhánh được quản lý bởi thành viên repository. Tuy nhiên, không phải mọi nhánh nội bộ đều đáng tin như nhau. Nhánh thử nghiệm có thể chứa mã chưa review, tài khoản cộng tác viên có thể bị chiếm quyền và một thành viên có quyền push có thể vô tình đưa cấu hình nguy hiểm vào pipeline.

Nhánh được bảo vệ là một trạng thái policy cần được nền tảng SCM thực thi. Các biện pháp phổ biến gồm:

- Yêu cầu pull request và review trước khi merge vào nhánh chính hoặc nhánh phát hành.
- Yêu cầu số lượng review phù hợp, review từ CODEOWNERS cho workflow, script release, IaC và tệp cấu hình bảo mật.
- Hủy hiệu lực approval cũ khi có commit mới hoặc yêu cầu review lại đối với thay đổi quan trọng.
- Bắt buộc các status check cụ thể, gắn với SHA đang được merge.
- Giới hạn force-push, xóa nhánh và quyền bypass policy; audit mọi lần bypass.
- Bảo vệ tag phát hành và giới hạn ai có quyền tạo release.
- Dùng merge queue nếu cần xác minh lại thay đổi trên trạng thái kết hợp mới nhất của nhánh đích.

Không nên cấp secret production chỉ vì workflow được kích hoạt từ một nhánh có tên giống `main`. Quyết định cấp quyền phải dựa trên trạng thái bảo vệ do SCM xác nhận, workflow được phê duyệt, commit cụ thể và policy của environment.

## 4. Fork và mã từ bên ngoài repository

Fork là bản sao repository do một chủ sở hữu khác kiểm soát. Người tạo fork có thể sửa mã ứng dụng, workflow, script build, test, cấu hình dependency và các tệp mà pipeline sẽ đọc. Một pull request từ fork vì vậy là một nguồn đầu vào chưa tin cậy, ngay cả khi người gửi có thiện chí hoặc nội dung thay đổi trông nhỏ.

Khi workflow chạy trên pull request từ fork, mã độc có thể tìm cách:

- Đọc token và biến môi trường được job cấp.
- Trích xuất secret từ tiến trình, file cấu hình, cache hoặc log.
- Gửi dữ liệu ra mạng ngoài hoặc truy cập dịch vụ nội bộ mà runner nhìn thấy.
- Sửa script test hoặc build để tạo kết quả kiểm tra giả.
- Làm bẩn workspace, cache hoặc runner dùng chung để ảnh hưởng job tiếp theo.
- Thay đổi artifact trung gian hoặc tạo đầu ra có nội dung không tương ứng với mã đã review.

Vì vậy, job kiểm tra pull request từ fork cần có cấu hình riêng:

1. Dùng token chỉ đọc repository khi có thể; không cấp quyền ghi hoặc quyền quản trị theo mặc định.
2. Không cung cấp secret production, khóa ký, credential cloud hoặc token publish cho job thực thi mã từ fork.
3. Chạy trên runner cách ly, ưu tiên runner dùng một lần; không dùng chung máy hoặc workspace với job phát hành.
4. Giới hạn kết nối mạng và quyền truy cập vào hệ thống nội bộ.
5. Kiểm soát cache giữa các mức độ tin cậy; không để job từ fork ghi cache mà job phát hành tin cậy sử dụng như đầu vào.
6. Gắn kết quả test với head SHA và base SHA; chạy lại khi một trong các commit thay đổi.
7. Chỉ chuyển sang job có đặc quyền sau khi thay đổi đã qua review, merge theo policy và workflow có thể xác minh đúng commit đã được chấp nhận.

### Ví dụ cấu hình job chỉ đọc

Ví dụ dưới đây minh họa cách khai báo quyền tối thiểu cho một workflow GitHub Actions xử lý pull request. Cần thay SHA giữ chỗ bằng commit đầy đủ đã được kiểm tra và điều chỉnh theo nhu cầu thực tế của repository:

```yaml
name: Validate pull request

on:
  pull_request:
    types: [opened, synchronize, reopened]

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout pull request revision
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Run validation
        run: ./scripts/validate.sh
```

Ví dụ này thể hiện một số nguyên tắc: quyền mặc định chỉ đọc, checkout không lưu credential vào cấu hình Git, và job không tham chiếu secret. Runner vẫn phải được cách ly phù hợp; `ubuntu-latest` chỉ là nhãn runner của dịch vụ, không tự chứng minh mọi rủi ro đã được xử lý. Nếu script validation thực thi mã do pull request kiểm soát, cần giả định mã đó có thể hành xử độc hại.

### Cẩn trọng với workflow chạy trong ngữ cảnh repository gốc

Một số nền tảng cung cấp loại sự kiện hoặc trigger chạy workflow trong ngữ cảnh của repository đích, nơi có thể có token và secret của repository gốc. Với GitHub Actions, `pull_request_target` là ví dụ cần được hiểu rõ: workflow có thể nhận quyền của repository gốc và đọc ngữ cảnh cơ sở. Nếu workflow này checkout rồi thực thi mã từ head của pull request, mã chưa tin cậy có thể chạy trong job có đặc quyền.

Không dùng trigger đặc quyền để trực tiếp build, chạy test, cài dependency hoặc thực thi script từ pull request chưa tin cậy. Nếu cần tự động gắn nhãn hoặc phản hồi, chỉ xử lý metadata đã được kiểm tra; không checkout và chạy mã của pull request. Các thao tác cần secret hoặc quyền ghi nên nằm trong workflow riêng, được kích hoạt sau khi điều kiện review và merge đã được đáp ứng.

Việc một người review pull request không làm cho mọi lệnh trong workflow trở nên an toàn tự động. Review cần bao gồm thay đổi trong workflow, script, dependency, action và cách job nhận quyền.

## 5. Pull request, merge và merge queue

Pull request là đề xuất kết hợp thay đổi giữa một head revision và một base revision. Pipeline phải hiểu rõ cả hai phía. Nếu chỉ kiểm tra head commit mà không xét base, kết quả có thể không phản ánh trạng thái cuối cùng sau merge. Nếu nhánh đích thay đổi trong khi pull request đang chờ, xung đột hoặc tương tác với thay đổi mới có thể tạo ra một tổ hợp chưa được kiểm tra.

Quy trình an toàn thường có các lớp kiểm tra:

- **Khi mở hoặc cập nhật pull request:** chạy lint, test, SAST, secret scan và kiểm tra dependency trong môi trường cách ly.
- **Trước merge:** xác minh review, CODEOWNERS, status check, trạng thái bảo vệ nhánh và tính mới của approval.
- **Khi nhánh đích thay đổi:** cập nhật hoặc kiểm tra lại merge result theo chính sách của repository.
- **Với merge queue:** chạy kiểm tra trên merge group hoặc commit tổng hợp mà queue sẽ đưa vào nhánh đích; không coi kết quả của head SHA cũ là đủ.
- **Sau merge:** ghi nhận merge commit hoặc commit đích thực tế; tạo artifact từ revision được chấp nhận và gắn provenance với revision đó.

Status check cần được cấu hình sao cho một workflow không tin cậy không thể tự tạo tên check giống check bắt buộc để đánh lừa policy. Chủ sở hữu repository cần xác định nguồn check được chấp nhận, tên job ổn định và cách xử lý khi workflow hoặc app cung cấp check thay đổi.

Nếu pipeline build artifact trước merge để cung cấp kết quả nhanh, artifact đó chỉ nên được xem là đầu ra kiểm thử. Khi phát hành, phải tạo hoặc xác minh artifact từ commit đã merge theo quy trình phát hành đáng tin cậy. Không lấy artifact của pull request chưa được chấp nhận rồi promote thẳng lên production.

## 6. Tag, release và sự kiện phát hành

Tag và release thường kích hoạt các job có quyền publish package, tạo chữ ký hoặc deploy. Đây là điểm chuyển từ kiểm tra mã sang phát hành phần mềm, nên cần policy chặt chẽ hơn push thông thường.

Trước khi cho phép job phát hành chạy, hãy xác minh:

- Tag thuộc repository được phép và theo đúng quy ước phát hành.
- Tag được tạo bởi danh tính có quyền, không bị di chuyển trái phép và trỏ tới commit đã qua review.
- Commit đó đã thỏa mãn các status check bắt buộc và không còn trạng thái kiểm tra lỗi hoặc chưa hoàn tất.
- Workflow phát hành được quản lý, có review và sử dụng action/toolchain đã pin.
- Job publish chỉ nhận credential trong phạm vi package/repository cần ghi; job deploy có environment protection và approval riêng.
- Artifact được gắn digest, SBOM, chữ ký và provenance; việc deploy tham chiếu digest đã xác minh.

Không dùng riêng tên tag như `v1.2.3` để chứng minh nội dung. Hãy xác minh tag object hoặc commit SHA mà release thực sự sử dụng. Nếu hệ thống cho phép xóa và tạo lại tag, cần audit thao tác đó và đánh giá lại mọi artifact đã được tạo từ tag cũ.

## 7. Đầu vào từ hệ thống ngoài

Pipeline có thể nhận sự kiện từ hệ thống quản lý công việc, nền tảng chat, hệ thống phát hiện lỗ hổng, registry package, hệ thống phát hành, công cụ điều phối hoặc dịch vụ triển khai. Ví dụ gồm webhook báo issue đã được phê duyệt, yêu cầu dispatch một workflow, sự kiện package mới, thông báo scan hoàn tất hoặc yêu cầu deploy từ hệ thống release.

Hệ thống ngoài có thể là nguồn đáng tin cậy về một sự kiện nghiệp vụ nhưng không nhất thiết có quyền quyết định mọi hành động trong pipeline. Một ticket ở trạng thái “approved” không tự động chứng minh người phê duyệt có quyền triển khai production. Một thông báo package mới không chứng minh package không bị giả mạo. Một yêu cầu dispatch được xác thực vẫn cần giới hạn workflow, ref, tham số và environment.

### Xác thực webhook và kiểm tra payload

Với webhook, tối thiểu cần:

1. Xác minh chữ ký hoặc cơ chế xác thực do nhà cung cấp hỗ trợ, dùng secret hoặc khóa đúng endpoint.
2. Xác minh loại sự kiện, nguồn gửi, tenant/repository/project và danh tính liên quan theo allowlist.
3. Kiểm tra schema, trường bắt buộc, kiểu dữ liệu, kích thước payload và giá trị nằm trong phạm vi cho phép.
4. Kiểm tra timestamp, event ID hoặc nonce để phát hiện và ngăn phát lại theo khả năng của nhà cung cấp.
5. Xử lý sự kiện theo cách idempotent: cùng một event ID gửi lại không được tạo nhiều lần deploy hoặc publish.
6. Chỉ truyền những trường cần thiết vào workflow; không chuyển toàn bộ payload tùy ý thành câu lệnh hoặc biến môi trường có quyền.
7. Ghi log quyết định xác thực và từ chối, nhưng loại bỏ secret và dữ liệu nhạy cảm khỏi log.

Chữ ký hợp lệ chỉ xác nhận thông điệp được ký bởi bên nắm giữ khóa. Sau bước xác thực vẫn phải kiểm tra quyền của actor, đối tượng được tham chiếu và hành động được yêu cầu. Không cho webhook tự quyết định tên runner, script tùy ý, secret cần đọc hoặc lệnh shell sẽ chạy.

### Dispatch, ChatOps và tham số do người dùng nhập

Các lệnh dispatch và ChatOps thường nhận tham số như tên nhánh, phiên bản, môi trường hoặc lý do phát hành. Các trường này phải được xác thực theo allowlist và policy. Ví dụ, môi trường chỉ được là một trong các giá trị đã khai báo; ref phải thuộc repository và nhánh/tag được phép; phiên bản package phải khớp định dạng hợp lệ và được tra cứu từ nguồn tin cậy.

Không ghép trực tiếp dữ liệu từ payload vào lệnh shell, biểu thức workflow, đường dẫn file hoặc tên secret. Một chuỗi có vẻ vô hại có thể chứa ký tự điều khiển, dấu phân cách, biểu thức hoặc đường dẫn traversal. Hãy dùng API/SDK có tham số tách biệt, truyền dữ liệu qua input đã kiểm tra và mã hóa phù hợp với ngữ cảnh. Khi cần gọi shell, dùng danh sách đối số riêng thay vì nối chuỗi lệnh.

### Luồng giữa các workflow

Workflow được kích hoạt bởi một workflow khác cần xác minh danh tính và nguồn của workflow gọi. Không nên giả định rằng workflow trước đó an toàn chỉ vì nó báo thành công. Nếu workflow trước xử lý pull request hoặc artifact do nguồn không tin cậy tạo ra, workflow sau có quyền cao có thể trở thành đường nâng quyền.

Khi truyền artifact giữa workflow:

- Gắn artifact với run ID, repository, commit SHA và workflow identity đã tạo ra nó.
- Kiểm tra tên, cấu trúc, kích thước và digest trước khi giải nén hoặc sử dụng.
- Tránh giải nén archive có đường dẫn thoát khỏi workspace hoặc chứa symlink nguy hiểm.
- Không thực thi script hoặc binary trong artifact chỉ vì workflow nguồn thành công.
- Chỉ chấp nhận artifact từ workflow/ref/repository được allowlist và từ run đáp ứng policy.
- Với job đặc quyền, xác minh lại provenance và digest trước khi sử dụng artifact.

Đặc biệt, các trigger dạng `workflow_run` hoặc cơ chế tương đương có thể chạy trong ngữ cảnh có quyền cao hơn workflow nguồn. Cần đánh giá kỹ nguồn artifact và không để dữ liệu từ workflow không tin cậy được thực thi trong ngữ cảnh đó.

## 8. Ranh giới tin cậy và luồng xử lý tham chiếu

Sơ đồ dưới đây minh họa cách phân tách đầu vào, kiểm tra và quyền. Các bước kiểm tra pull request chạy trong miền cách ly; chỉ khi thay đổi được chấp nhận và revision được xác định rõ, pipeline mới chuyển sang quy trình build/phát hành có đặc quyền.

```mermaid
flowchart TD
    EXT["Fork / webhook / dispatch / nhánh chưa bảo vệ"] --> EVT["Tiếp nhận sự kiện và xác thực nguồn"]
    EVT --> CTX["Kiểm tra actor, repository, ref, SHA và payload"]
    CTX --> DEC{"Đầu vào được phép xử lý?"}
    DEC -->|Không| DENY["Từ chối, ghi audit"]
    DEC -->|Có, chưa tin cậy| LOW["Job cách ly, token chỉ đọc, không secret"]
    LOW --> TEST["Lint, test, scan và kiểm tra policy"]
    TEST --> REVIEW["Review và bảo vệ nhánh"]
    REVIEW --> MERGE{"Đã merge theo policy?"}
    MERGE -->|Chưa| HOLD["Chờ review hoặc xử lý lại"]
    MERGE -->|Rồi| TRUST["Revision đã chấp nhận / SHA xác định"]
    TRUST --> BUILD["Build trong runner được quản lý"]
    BUILD --> PROV["Digest, SBOM, chữ ký và provenance"]
    PROV --> GATE["Xác minh và security gate"]
    GATE --> DEPLOY["Approval và deploy theo environment"]
    EVT -.-> AUDIT["Audit event và quyết định"]
    TEST -.-> AUDIT
    GATE -.-> AUDIT
    DEPLOY -.-> AUDIT
```

Điểm quan trọng là quyết định tin cậy phải được thực hiện ở từng ranh giới. Một đầu vào được phép chạy kiểm tra không đồng nghĩa nó được phép nhận secret. Một pull request đã review không đồng nghĩa artifact của nó có thể được triển khai nếu chưa build và xác minh theo quy trình phát hành. Một webhook đã xác thực không đồng nghĩa actor được phép chọn bất kỳ môi trường nào.

## 9. Các kịch bản tấn công thường gặp

| Kịch bản | Lỗ hổng trong quyết định tin cậy | Kiểm soát cần áp dụng |
|---|---|---|
| Fork gửi pull request chứa script lấy token | Job từ fork được cấp secret hoặc token ghi | Job chỉ đọc, không secret, runner cách ly và không dùng chung cache tin cậy. |
| Pull request sửa workflow để thực thi mã trong ngữ cảnh đặc quyền | Workflow tin cậy checkout và chạy head của pull request | Không chạy mã head trong trigger đặc quyền; review workflow và tách job theo mức quyền. |
| Nhánh phát hành bị force-push sau khi status check đạt | Quyết định dựa vào tên nhánh hoặc SHA cũ | Bảo vệ nhánh, gắn check với SHA, kiểm tra lại revision thực tế trước merge/deploy. |
| Tag release bị di chuyển | Tag được xem là định danh bất biến | Giới hạn quyền tag, xác minh commit SHA và audit thay đổi tag. |
| Webhook cũ được gửi lại | Không kiểm tra event ID hoặc thời điểm | Chống replay, idempotency và thời hạn hợp lệ cho sự kiện. |
| Payload dispatch chèn dữ liệu vào shell | Dữ liệu đầu vào được nối trực tiếp thành lệnh | Kiểm tra schema/allowlist, truyền tham số an toàn và tránh shell interpolation. |
| Workflow đặc quyền dùng artifact từ job không tin cậy | Chỉ kiểm tra workflow nguồn báo thành công | Kiểm tra nguồn artifact, digest, run identity, đường dẫn archive và provenance; không thực thi artifact tùy tiện. |
| Tài khoản cộng tác viên bị chiếm quyền | Danh tính actor được xem là bằng chứng nội dung an toàn | Review độc lập, MFA/SSO theo chính sách, bảo vệ nhánh và phân quyền theo môi trường. |
| Sự kiện package mới tự động kích hoạt deploy | Sự kiện publish được hiểu là phê duyệt phát hành | Xác minh package, nguồn, digest, chữ ký, policy và approval riêng trước deploy. |

Các kịch bản này cho thấy xác thực nguồn gửi, xác minh nội dung và cấp quyền là ba bước khác nhau. Bỏ qua một bước có thể khiến pipeline trở thành đường đưa mã hoặc dữ liệu không tin cậy vào môi trường có đặc quyền.

## 10. Ma trận quyết định quyền theo loại đầu vào

Ma trận dưới đây là mẫu khởi đầu. Tổ chức cần điều chỉnh theo mức độ nhạy cảm của repository, môi trường và loại phần mềm được phát hành.

| Loại đầu vào | Cách xử lý mặc định | Quyền phù hợp | Điều kiện chuyển sang giai đoạn tiếp theo |
|---|---|---|---|
| Pull request từ fork | Xem là mã chưa tin cậy; chạy kiểm tra trong môi trường cách ly | Token chỉ đọc; không secret; không quyền deploy/publish | Review, policy merge và kiểm tra lại revision được chấp nhận. |
| Pull request từ nhánh nội bộ chưa bảo vệ | Xem là thay đổi chưa được chấp nhận | Quyền đọc và runner cách ly theo rủi ro; không cấp secret production | Review bắt buộc, status check và merge theo policy. |
| Push lên nhánh được bảo vệ | Xác minh trạng thái bảo vệ và SHA thực tế | Quyền build phù hợp; quyền publish chỉ ở job riêng | Commit đáp ứng policy; artifact và provenance được xác minh. |
| Tag hoặc release | Xác minh người tạo, quyền tag và commit đích | Quyền publish có phạm vi hẹp; deploy cần environment approval | Chữ ký, digest, provenance và policy phát hành hợp lệ. |
| Webhook từ hệ thống đã tích hợp | Xác thực chữ ký, nguồn, event ID và payload | Chỉ quyền cho hành động đã allowlist | Actor/đối tượng đủ thẩm quyền và mọi điều kiện nghiệp vụ được đáp ứng. |
| Dispatch hoặc ChatOps | Xác thực người gọi và kiểm tra từng tham số | Quyền giới hạn theo actor, ref và environment | Approval bổ sung cho hành động nhạy cảm; audit đầy đủ. |
| Artifact từ workflow khác | Kiểm tra nguồn, run, SHA, digest và nội dung | Không thực thi mặc định; quyền đọc artifact giới hạn | Provenance và policy xác minh đạt trước khi promote/deploy. |

Khi không xác định được nguồn, SHA, danh tính hoặc phạm vi quyền, pipeline nên dừng hành động có đặc quyền và ghi lại lý do. Quy trình xử lý thủ công cần có người chịu trách nhiệm, dấu vết phê duyệt và thời hạn rõ ràng.

## 11. Kiểm tra, giám sát và bằng chứng kiểm toán

Để có thể chứng minh rằng quyết định xử lý đầu vào là đúng, pipeline nên lưu bằng chứng có thể liên kết xuyên suốt:

- Event ID, loại sự kiện, thời điểm và nguồn gửi.
- Actor hoặc service identity, repository nguồn và repository đích.
- Head/base ref và SHA, merge SHA hoặc tag object/commit SHA tương ứng.
- Workflow identity, phiên bản workflow, trigger và quyền của từng job.
- Kết quả xác thực webhook, kiểm tra payload, allowlist và chống replay.
- Runner identity, mức cách ly, quyền token và danh sách secret được phép truy cập (không ghi giá trị secret).
- Review, approval, status check và kết quả policy tại thời điểm quyết định.
- Artifact digest, SBOM, chữ ký, provenance và kết quả xác minh.
- Quyết định từ chối, chờ duyệt, merge, publish hoặc deploy cùng danh tính người phê duyệt.

Log cần được bảo vệ khỏi việc sửa hoặc xóa bởi job đang được kiểm toán. Không ghi raw secret, webhook signing key, token hoặc payload nhạy cảm nếu không có lý do và biện pháp bảo vệ rõ ràng. Nên có cảnh báo khi xuất hiện sự kiện bất thường như workflow đặc quyền được gọi từ ref không mong đợi, actor lạ yêu cầu deploy, tag phát hành bị di chuyển hoặc một event ID được xử lý lặp lại.

Kiểm tra định kỳ cả cấu hình lẫn hành vi thực tế: thử một pull request từ fork, xác nhận job không nhận secret; thay đổi SHA và xác nhận status check được chạy lại; gửi webhook không hợp lệ và xác nhận bị từ chối; gửi lại event ID và xác nhận không tạo tác vụ lặp; thử artifact không đúng digest và xác nhận gate từ chối. Các thử nghiệm phải được thực hiện trong môi trường kiểm soát, không dùng credential hoặc production data thật khi không cần thiết.

## 12. Checklist trước khi cho đầu vào kích hoạt pipeline

- [ ] Đã xác định loại sự kiện, actor, repository nguồn/đích và workflow được phép xử lý.
- [ ] Đã ghi nhận head/base SHA hoặc định danh bất biến tương đương; không quyết định chỉ dựa trên tên nhánh/tag.
- [ ] Nhánh phát hành, tag và workflow nhạy cảm được bảo vệ bằng review, status check và giới hạn quyền bypass.
- [ ] Pull request từ fork hoặc mã chưa duyệt chạy với token chỉ đọc, không có secret nhạy cảm và runner cách ly.
- [ ] Trigger đặc quyền không checkout hoặc thực thi mã chưa tin cậy từ pull request.
- [ ] Payload webhook/dispatch được xác thực, kiểm tra schema, giới hạn giá trị, chống replay và xử lý idempotent.
- [ ] Dữ liệu do người dùng hoặc hệ thống ngoài cung cấp không được nối trực tiếp vào shell, đường dẫn hay biểu thức có quyền.
- [ ] Artifact truyền giữa các workflow được kiểm tra nguồn, run identity, SHA, digest, cấu trúc và provenance.
- [ ] Job publish/deploy có danh tính, token, secret và approval riêng theo environment.
- [ ] Audit ghi đủ sự kiện, quyết định, người phê duyệt và liên kết tới artifact/deployment mà không làm lộ secret.

Nếu một mục chưa đạt, hãy ghi rõ đầu vào liên quan, quyền mà đầu vào đang có, đường tấn công có thể xảy ra, chủ sở hữu kiểm soát và điều kiện cần hoàn thành trước khi bật trigger hoặc mở rộng quyền.

## Kết luận

Nhánh, fork, pull request và hệ thống ngoài là các nguồn đầu vào có mức độ tin cậy khác nhau. Pipeline phải xác thực nguồn, xác định nội dung bằng SHA hoặc digest, kiểm tra actor và payload, cô lập mã chưa được chấp nhận, giới hạn token và secret, rồi mới cho phép chuyển sang build, publish hoặc deploy có đặc quyền. Khi mọi quyết định được gắn với workflow identity, revision, approval và bằng chứng kiểm toán, tổ chức có thể truy vết vì sao một đầu vào được phép chạy và vì sao đầu ra của nó đủ điều kiện đi tiếp trong chuỗi CI/CD.
