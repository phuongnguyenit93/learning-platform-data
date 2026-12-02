# Lưu lý do thiết kế và các quyết định có ảnh hưởng lâu dài

Mã Infrastructure as Code (IaC) cho biết hạ tầng được mô tả và quản lý như thế nào, nhưng thường không giải thích đầy đủ **vì sao** nhóm chọn cách thiết kế đó. Một module được chia theo môi trường, một state được tách theo ranh giới sở hữu, một tài nguyên được giữ lại khi thay thế hay một chính sách buộc production phải qua phê duyệt đều có thể là kết quả của những cân nhắc quan trọng. Nếu lý do không được lưu lại, người bảo trì sau này có thể hiểu nhầm ý định, đảo ngược quyết định hoặc lặp lại quá trình tranh luận.

Trong module **DEVOPS_IAC_FUNDAMENTALS**, IaC hướng đến mô tả trạng thái hạ tầng mong muốn, quản lý phụ thuộc, state và sai lệch cấu hình để tái tạo môi trường nhất quán. Việc lưu quyết định thiết kế giúp duy trì tính nhất quán đó qua nhiều lần thay đổi, nhiều người tham gia và cả những lần chuyển giao đội ngũ.

## Vì sao cần lưu lý do thiết kế?

Một đoạn mã có thể cho biết một VPC có CIDR cụ thể, nhưng không nói rõ vì sao dải địa chỉ được chọn. Cấu hình có thể tách production thành state riêng, nhưng không cho biết đó là yêu cầu về quyền truy cập, giới hạn blast radius hay quy trình phát hành độc lập. Một pipeline có thể yêu cầu approval trước apply, nhưng không thể hiện yêu cầu kiểm toán nào dẫn đến quyết định đó.

Lưu lý do thiết kế giúp:

- **Giữ lại bối cảnh:** người đọc hiểu vấn đề, ràng buộc và mục tiêu tại thời điểm quyết định.
- **Giảm quyết định lặp lại:** nhóm không phải tìm lại các phương án đã xem xét và lý do đã loại bỏ.
- **Hỗ trợ bảo trì:** khi yêu cầu thay đổi, người bảo trì biết giả định nào cần kiểm tra trước khi sửa mã.
- **Tăng khả năng review:** reviewer đánh giá được một thay đổi có phá vỡ quyết định hoặc ràng buộc đã thống nhất hay không.
- **Hỗ trợ kiểm toán và chuyển giao:** tổ chức có bằng chứng về người quyết định, thời điểm, phạm vi và hệ quả dự kiến.
- **Giảm rủi ro vận hành:** các quyết định về state, backup, quyền, dữ liệu và phục hồi không bị ẩn trong trí nhớ của một cá nhân.

Tài liệu quyết định không thay thế mã cấu hình, kiểm thử hay chính sách đang có hiệu lực. Nó bổ sung bối cảnh để con người hiểu và duy trì những hiện vật đó.

## Quyết định nào nên được ghi lại?

Không cần ghi thành một hồ sơ dài cho mọi lựa chọn nhỏ. Nên lưu lại những quyết định có một hoặc nhiều đặc điểm sau:

- Khó đảo ngược hoặc chi phí thay đổi về sau cao.
- Ảnh hưởng đến kiến trúc, bảo mật, dữ liệu, tính sẵn sàng hoặc chi phí đáng kể.
- Tác động đến nhiều nhóm, nhiều môi trường hoặc nhiều repository.
- Định hình cách tổ chức mã, module, state, backend hoặc quy trình triển khai.
- Tạo ra ràng buộc hoặc giả định mà những thay đổi sau phải tuân theo.
- Có nhiều phương án hợp lý và cần ghi lại vì sao nhóm chọn một phương án.
- Có ngoại lệ so với tiêu chuẩn chung hoặc yêu cầu quản trị của tổ chức.

Ví dụ quyết định đáng lưu trong dự án IaC:

| Chủ đề | Ví dụ quyết định | Vì sao cần lưu |
| --- | --- | --- |
| Phân chia state | Tách state network khỏi state ứng dụng | Ảnh hưởng quyền truy cập, locking, phụ thuộc và quy trình triển khai |
| Cấu trúc repository | Dùng module dùng chung và thư mục cấu hình theo môi trường | Ảnh hưởng cách tái sử dụng và quản lý thay đổi |
| Lựa chọn công cụ | Chọn Terraform hoặc một công cụ native của cloud | Ảnh hưởng ngôn ngữ, provider, state và kỹ năng đội ngũ |
| Quản lý secrets | Lấy bí mật từ secret manager qua workload identity | Ảnh hưởng bảo mật, quyền và cách xoay vòng thông tin xác thực |
| Phê duyệt | Yêu cầu review plan cho production | Ảnh hưởng kiểm soát thay đổi và bằng chứng kiểm toán |
| Dữ liệu | Dùng mã hóa, backup và chính sách retention cụ thể | Ảnh hưởng khôi phục, chi phí và nghĩa vụ lưu trữ |
| Khả năng phục hồi | Chọn vùng dự phòng và mục tiêu RTO/RPO | Ảnh hưởng kiến trúc, chi phí và phương án sự cố |

Những quyết định rất cục bộ, dễ thay đổi và không tạo hệ quả đáng kể có thể chỉ cần comment hoặc tài liệu gần mã. Hãy ưu tiên ghi lại quyết định có giá trị cho người phải hiểu hoặc thay đổi hệ thống trong tương lai.

## ADR: hồ sơ quyết định kiến trúc

**Architecture Decision Record (ADR)** là một bản ghi ngắn mô tả một quyết định kiến trúc cùng bối cảnh và hệ quả của nó. ADR thường được lưu dưới dạng Markdown trong repository để được version control và review như mã nguồn.

Một ADR tốt thường trả lời các câu hỏi:

1. Vấn đề hoặc bối cảnh nào cần quyết định?
2. Những ràng buộc và yêu cầu nào phải đáp ứng?
3. Các phương án chính đã được cân nhắc là gì?
4. Phương án nào được chọn và vì sao?
5. Hệ quả tích cực, đánh đổi và rủi ro của lựa chọn là gì?
6. Quyết định có hiệu lực từ khi nào, ai chịu trách nhiệm và trạng thái hiện tại ra sao?

ADR không cần mô tả mọi bước triển khai. Nó tập trung vào lý do và tác động của quyết định. Hướng dẫn thao tác chi tiết có thể nằm trong README, runbook hoặc tài liệu vận hành liên quan.

## Cấu trúc một ADR thực dụng

Một mẫu đơn giản có thể gồm:

```markdown
# ADR-0007: Tách state network và application

- Status: Accepted
- Date: 2026-12-02
- Decision owners: Platform Engineering
- Scope: Production infrastructure

## Context
Network và application có nhóm sở hữu, quyền truy cập và lịch thay đổi khác nhau.

## Decision
Quản lý network và application bằng hai Terraform state riêng.

## Options considered
- Một state cho toàn bộ môi trường.
- Tách state theo ranh giới sở hữu.
- Tách state theo từng ứng dụng.

## Rationale
Tách state theo ranh giới sở hữu giúp giới hạn quyền ghi và blast radius.

## Consequences
- Cần pipeline điều phối thứ tự triển khai và chia sẻ output.
- Cần quản lý backend, locking và quyền truy cập cho từng state.
- Một số thay đổi xuyên lớp cần phối hợp giữa các nhóm.

## Follow-up
- Thiết lập quyền đọc output tối thiểu.
- Bổ sung kiểm tra dependency trước khi apply application.
```

Đây là ví dụ minh họa nội dung và hình thức. Ngày, chủ sở hữu, phạm vi và trạng thái cần phản ánh quyết định thật của tổ chức. Không sao chép một mẫu với thông tin giả định vào repository production như thể đó là quyết định đã được phê duyệt.

### Ý nghĩa các phần

| Phần | Nội dung cần ghi | Cách viết hữu ích |
| --- | --- | --- |
| ID và tiêu đề | Mã duy nhất và chủ đề quyết định | Ngắn, cụ thể, có thể tìm kiếm |
| Status | Proposed, Accepted, Rejected, Superseded hoặc trạng thái nội bộ tương đương | Nêu rõ quyết định đã có hiệu lực hay chưa |
| Date và owner | Thời điểm và người/nhóm chịu trách nhiệm | Dùng ngày rõ ràng, tên nhóm hoặc vai trò |
| Context | Vấn đề, kiến trúc hiện tại và điều kiện liên quan | Tập trung vào thông tin cần để hiểu quyết định |
| Decision | Lựa chọn được thông qua | Viết như một tuyên bố có thể kiểm chứng |
| Options | Phương án đã cân nhắc | Chỉ ghi các phương án thực sự được xem xét |
| Rationale | Lý do chọn phương án | Liên kết với yêu cầu và ràng buộc cụ thể |
| Consequences | Lợi ích, đánh đổi, rủi ro và việc phát sinh | Ghi cả hệ quả bất lợi và chi phí vận hành |
| Follow-up | Công việc cần hoàn tất sau quyết định | Gắn owner hoặc issue nếu có |
| References | Issue, pull request, policy hoặc tài liệu liên quan | Dùng liên kết ổn định trong hệ thống của tổ chức |

## Ghi lại phương án và đánh đổi

Một ADR hữu ích cần cho biết nhóm đã cân nhắc những lựa chọn nào. Chỉ ghi “chọn phương án A vì tốt hơn” không giúp người đọc đánh giá lại khi bối cảnh thay đổi.

Ví dụ, khi quyết định cách chia Terraform state, có thể cân nhắc:

| Phương án | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Một state lớn cho toàn bộ hạ tầng | Dễ tham chiếu tài nguyên trong cùng graph; ít pipeline hơn | Blast radius lớn, state có thể phình to, quyền ghi khó phân tách |
| Tách theo ranh giới sở hữu | Quyền và trách nhiệm rõ hơn; giới hạn phạm vi thay đổi | Cần chia sẻ output và điều phối thứ tự giữa state |
| Tách state theo từng ứng dụng | Mỗi ứng dụng có thể phát hành độc lập | Có thể lặp cấu hình nền tảng và tăng số backend cần vận hành |

ADR cần ghi lý do phương án được chọn phù hợp với yêu cầu thực tế, chẳng hạn nhóm network có quyền quản lý riêng và production cần giảm phạm vi ảnh hưởng của mỗi lần apply. Đồng thời, phải ghi hệ quả như cần pipeline kiểm tra output trước khi triển khai ứng dụng.

Không cần biến ADR thành báo cáo nghiên cứu dài. Hãy ghi đủ thông tin để người đọc hiểu vì sao phương án được chọn, phương án nào bị loại và điều kiện nào có thể khiến quyết định cần xem xét lại.

## Lưu quyết định gần mã nguồn

ADR thường được đặt trong repository cùng với mã IaC, ví dụ:

```text
infrastructure/
├── environments/
│   ├── development/
│   ├── staging/
│   └── production/
├── modules/
│   ├── network/
│   └── application/
├── docs/
│   ├── decisions/
│   │   ├── 0001-state-backend.md
│   │   ├── 0002-environment-layout.md
│   │   └── 0007-state-boundaries.md
│   └── runbooks/
└── README.md
```

Lưu cùng repository mang lại một số lợi ích:

- Lịch sử quyết định được version control cùng mã và có thể xem qua Git blame hoặc commit history.
- Pull request có thể cập nhật mã và ADR trong cùng một thay đổi.
- Reviewer có thể kiểm tra quyết định có nhất quán với implementation không.
- Nhóm mới tham gia có thể tìm tài liệu ngay tại nơi chứa cấu hình.

Với quyết định áp dụng cho nhiều repository, tổ chức có thể duy trì một repository kiến trúc hoặc một catalog quyết định dùng chung. Khi đó, mã IaC nên liên kết đến bản ghi chuẩn thay vì sao chép nội dung khiến các bản sao nhanh chóng khác nhau.

## Liên kết quyết định với mã IaC và quy trình thay đổi

ADR nên có liên kết hai chiều với hiện vật thực thi khi điều đó giúp truy vết:

- Trong ADR, dẫn đến module, policy, pipeline, pull request hoặc issue triển khai quyết định.
- Trong README của module hoặc tài liệu thiết kế, dẫn đến ADR giải thích ràng buộc quan trọng.
- Trong pull request, nêu ADR mới hoặc ADR bị ảnh hưởng khi thay đổi kiến trúc.
- Trong ticket thay đổi, liên kết quyết định liên quan để người phê duyệt hiểu bối cảnh.

Ví dụ, nếu ADR quy định production phải dùng remote state có locking và mã hóa, module hoặc pipeline có thể chứa cấu hình backend tương ứng; pull request thay backend cần chỉ rõ nó vẫn đáp ứng quyết định đó hay đề xuất thay thế ADR.

Comment trong code nên giải thích điều không thể suy ra trực tiếp từ mã. Không cần lặp lại từng dòng cấu hình trong ADR. Nếu lý do đã được ghi ở ADR, một comment ngắn có thể trỏ đến ID quyết định:

```hcl
# ADR-0007: network state được sở hữu bởi Platform Engineering.
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-iac-state"
    key    = "network/production.tfstate"
    region = "ap-southeast-1"
  }
}
```

Ví dụ này chỉ minh họa cách tham chiếu. Backend, bucket, key và quyền truy cập trong dự án thật phải theo cấu hình được phê duyệt và không nên sao chép nguyên các giá trị minh họa.

## Vòng đời và trạng thái của quyết định

Quyết định kiến trúc không phải lúc nào cũng bất biến. Bối cảnh, nền tảng, quy định hoặc năng lực đội ngũ có thể thay đổi. Thay vì sửa âm thầm lịch sử cũ, hãy lưu trạng thái và quan hệ giữa các quyết định.

Một vòng đời thường gặp:

1. **Proposed:** đề xuất đang được thảo luận, chưa là chuẩn áp dụng.
2. **Accepted:** quyết định đã được chấp thuận và có hiệu lực theo phạm vi ghi rõ.
3. **Rejected:** đề xuất đã được xem xét nhưng không được chọn; giữ lại để biết lý do.
4. **Superseded:** quyết định cũ đã được thay thế bởi một ADR mới.
5. **Deprecated hoặc Retired:** quyết định không còn được khuyến nghị hoặc không còn áp dụng; chỉ dùng nếu quy ước nội bộ phân biệt trạng thái này.

Khi một quyết định bị thay thế, tạo ADR mới giải thích bối cảnh và lựa chọn mới, sau đó cập nhật trạng thái ADR cũ và liên kết đến bản ghi thay thế. Cách này giữ lại lịch sử để hiểu vì sao hệ thống đã đi qua các giai đoạn khác nhau.

Không sửa ADR đã Accepted chỉ để làm cho lịch sử trông như thể nhóm luôn có cùng một lựa chọn. Có thể sửa lỗi chính tả hoặc bổ sung tham chiếu không làm đổi ý nghĩa, nhưng thay đổi nội dung quyết định cần được thể hiện như một quyết định mới hoặc một phiên bản theo quy ước của tổ chức.

## Phân biệt ADR, README, comment và runbook

Các loại tài liệu có mục đích khác nhau và nên bổ trợ cho nhau:

| Hiện vật | Trả lời câu hỏi | Ví dụ nội dung |
| --- | --- | --- |
| ADR | Vì sao chọn thiết kế này? | Lý do tách state, chọn backend, giới hạn quyền |
| README | Thành phần này là gì và dùng như thế nào? | Cách gọi module, đầu vào, đầu ra, cách chạy kiểm tra |
| Code comment | Dòng hoặc khối cấu hình này có ý nghĩa gì đặc biệt? | Giải thích ràng buộc khó suy ra, tham chiếu ADR |
| Runbook | Khi vận hành hoặc có sự cố, cần làm gì? | Phục hồi state, xử lý drift, rollback và escalation |
| Policy | Điều gì được phép hoặc bắt buộc? | Quy tắc mã hóa, vùng triển khai, quyền truy cập |
| Changelog | Phiên bản thay đổi những gì? | Module hoặc interface đã thay đổi qua các lần phát hành |

Đừng dùng ADR làm hướng dẫn thao tác từng bước. Đừng dùng README để lưu một lịch sử quyết định dài không có trạng thái. Đừng để một comment đơn lẻ trở thành nơi duy nhất lưu lý do của một lựa chọn ảnh hưởng nhiều nhóm.

## Những nội dung không nên đưa vào ADR

ADR thường được lưu trong Git và có thể được nhiều người đọc. Vì vậy:

- Không ghi mật khẩu, token, private key, connection string chứa bí mật hoặc dữ liệu nhạy cảm.
- Không chép nội dung state hoặc plan có thể chứa giá trị bí mật.
- Không đưa thông tin cá nhân hoặc chi tiết sự cố bị giới hạn truy cập nếu không cần thiết.
- Không ghi suy đoán như sự thật đã xác nhận; phân biệt giả định, bằng chứng và quyết định.
- Không đưa chi tiết triển khai thay đổi liên tục nếu chúng phù hợp hơn với README hoặc runbook.

Nếu quyết định liên quan đến dữ liệu nhạy cảm, hãy mô tả loại dữ liệu, yêu cầu bảo vệ và cơ chế được chọn ở mức phù hợp; đặt thông tin vận hành nhạy cảm trong hệ thống có phân quyền riêng.

## Quy trình tạo và duy trì ADR

Một quy trình nhẹ có thể được tích hợp vào pull request:

1. **Nhận diện quyết định:** xác định thay đổi có ảnh hưởng lâu dài, nhiều nhóm hoặc rủi ro đáng kể không.
2. **Tập hợp bối cảnh:** ghi vấn đề, yêu cầu, ràng buộc và bằng chứng liên quan.
3. **So sánh lựa chọn:** ghi các phương án thực sự khả thi cùng ưu và nhược điểm.
4. **Đề xuất quyết định:** nêu phương án, lý do và hệ quả dự kiến.
5. **Review và phê duyệt:** mời đúng người sở hữu kiến trúc, bảo mật, vận hành hoặc nhóm chịu ảnh hưởng.
6. **Lưu cùng thay đổi:** merge ADR cùng hoặc trước implementation theo quy trình của tổ chức.
7. **Liên kết và theo dõi:** cập nhật README, issue hoặc runbook liên quan; theo dõi các việc cần hoàn tất.
8. **Rà soát khi bối cảnh đổi:** tạo ADR thay thế khi giả định hoặc yêu cầu quan trọng không còn đúng.

```mermaid
flowchart TD
    A[Phát hiện quyết định có ảnh hưởng lâu dài] --> B[Ghi bối cảnh và ràng buộc]
    B --> C[So sánh các phương án]
    C --> D[Đề xuất ADR]
    D --> E[Review và phê duyệt]
    E --> F{Được chấp thuận?}
    F -- Chưa --> G[Sửa đề xuất hoặc ghi nhận Rejected]
    G --> C
    F -- Có --> H[Merge ADR và triển khai]
    H --> I[Liên kết mã, pipeline và runbook]
    I --> J{Bối cảnh thay đổi?}
    J -- Có --> K[Tạo ADR thay thế]
    K --> H
    J -- Chưa --> I
```

Không phải thay đổi nào cũng cần một hội đồng phê duyệt. Phạm vi review nên tương xứng với ảnh hưởng của quyết định. Một thay đổi module nhỏ có thể chỉ cần reviewer sở hữu module; quyết định ảnh hưởng đến dữ liệu production, quyền quản trị hoặc kiến trúc dùng chung cần đúng các bên chịu trách nhiệm.

## Ví dụ: quyết định về backend state

Giả sử nhóm đang dùng local state trên máy của một kỹ sư. Khi nhiều người và pipeline cần cùng quản lý production, nhóm cân nhắc:

- Tiếp tục dùng local state và quy định một người thực hiện apply.
- Chuyển sang remote backend có mã hóa, phân quyền và locking.
- Dùng một dịch vụ thực thi tập trung quản lý state và quyền apply.

ADR cần ghi bối cảnh cộng tác, nguy cơ ghi đè state, yêu cầu audit, khả năng phục hồi và mô hình quyền. Nếu chọn remote backend, hệ quả có thể gồm chi phí lưu trữ, cấu hình identity, locking, backup và quy trình khôi phục. Nếu chọn nền tảng thực thi tập trung, cần đánh giá nơi lưu state, quyền quản trị nền tảng và cách xuất bằng chứng kiểm toán.

Sau khi quyết định, implementation phải phản ánh đúng lựa chọn: backend được cấu hình, quyền truy cập được cấp, pipeline dùng danh tính phù hợp và runbook mô tả cách xử lý lock hoặc phục hồi. ADR ghi lý do và hệ quả; các hiện vật vận hành ghi cách thực hiện.

## Những sai lầm thường gặp

- **Chỉ ghi lựa chọn, không ghi lý do.** Người đọc không biết yêu cầu nào dẫn đến thiết kế và khó đánh giá khi bối cảnh thay đổi.
- **Ghi mọi chi tiết nhỏ thành ADR.** Quá nhiều bản ghi làm giảm khả năng tìm quyết định quan trọng; dùng comment hoặc README cho lựa chọn cục bộ.
- **Không ghi đánh đổi.** Quyết định nào cũng có hệ quả; chỉ nêu ưu điểm tạo ra kỳ vọng sai lệch.
- **Không cập nhật trạng thái quyết định cũ.** Người đọc có thể tiếp tục áp dụng hướng dẫn đã bị thay thế.
- **Lưu ADR ngoài luồng thay đổi.** Tài liệu dễ không đồng bộ với mã nếu không được review cùng implementation.
- **Nhầm ADR với policy đang thực thi.** ADR giải thích quyết định; policy và pipeline mới là nơi kiểm tra hoặc cưỡng chế quy tắc.
- **Ghi bí mật vào tài liệu.** Markdown trong Git có thể được nhân bản và lưu lịch sử lâu dài; không đưa credential vào ADR.
- **Không chỉ rõ phạm vi và owner.** Người đọc không biết quyết định áp dụng cho môi trường, nhóm hoặc tài nguyên nào.
- **Sửa lịch sử mà không lưu dấu thay đổi.** Khi quyết định đổi, tạo bản ghi thay thế và giữ quan hệ với quyết định trước.

## Bài tập tự kiểm tra

Một nhóm muốn thay đổi cấu trúc repository IaC: chuyển từ một thư mục cho tất cả môi trường sang module dùng chung và thư mục riêng cho development, staging, production. Quyết định này ảnh hưởng đến cách chia state, quyền truy cập và pipeline.

Hãy lập dàn ý ADR với các câu hỏi:

1. Vấn đề của cấu trúc hiện tại là gì? Có bằng chứng nào về trùng lặp, sai lệch hoặc rủi ro quyền hạn?
2. Những phương án nào đã được cân nhắc: giữ nguyên, tách thư mục theo môi trường, tách repository hay kết hợp module dùng chung?
3. Tiêu chí chọn là gì: tái sử dụng, blast radius, quyền, tốc độ phát hành, khả năng review hay chi phí bảo trì?
4. Phương án được chọn có hệ quả gì với remote state, dependency, pipeline và chuyển đổi tài nguyên hiện tại?
5. Ai cần review và phê duyệt? Quyết định có hiệu lực từ thời điểm nào?
6. Khi nào cần xem xét lại quyết định, ví dụ khi số nhóm hoặc nền tảng tăng lên?

Một ADR hoàn chỉnh cần nêu cả lợi ích và đánh đổi, đồng thời liên kết đến pull request triển khai. Sau khi cấu trúc mới được áp dụng, README có thể hướng dẫn cách thêm môi trường; runbook mô tả thao tác chuyển state; policy kiểm tra các yêu cầu bắt buộc. Các tài liệu có vai trò riêng nhưng cùng phản ánh một quyết định đã được thống nhất.

Khi một thay đổi IaC ảnh hưởng lâu dài, hãy lưu **bối cảnh, lựa chọn, lý do và hệ quả** cùng với lịch sử mã nguồn. Một ADR ngắn, rõ và được duy trì tốt giúp người khác hiểu ý định thiết kế, review thay đổi có căn cứ và tiếp tục vận hành hạ tầng mà không phải dựa vào trí nhớ của người đã tạo ra nó.
