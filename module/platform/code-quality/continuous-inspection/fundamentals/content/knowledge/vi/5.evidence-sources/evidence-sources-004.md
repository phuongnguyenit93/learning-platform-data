# Kết quả kiểm tra chuẩn mã và định dạng

Trong quy trình đánh giá chất lượng mã liên tục, kết quả kiểm tra chuẩn mã và định dạng là một nguồn bằng chứng giúp nhóm biết phần mã thay đổi có tuân theo quy ước đã thống nhất hay không. Các kiểm tra này thường chạy trước commit, trong pull request (PR) và trong CI để phát hiện sớm những điểm không nhất quán như thụt lề, dấu ngoặc, thứ tự import, cách đặt tên hoặc quy tắc tổ chức mã.

Những kết quả đó giúp mã dễ đọc, giảm tranh luận lặp lại trong review và làm cho các thay đổi có phong cách nhất quán. Tuy nhiên, cần hiểu rõ phạm vi của bằng chứng: một tệp được định dạng đúng chưa chắc đã có logic đúng; một bộ kiểm tra chuẩn mã đạt cũng không chứng minh tính năng đáp ứng yêu cầu nghiệp vụ. Vì vậy, nhóm cần kết hợp chúng với phân tích tĩnh, kiểm thử tự động và đánh giá mã thủ công.

## 1. Chuẩn mã và định dạng mã là gì?

**Chuẩn mã (coding standards/conventions)** là tập quy ước mà nhóm thống nhất để mã nguồn có cấu trúc, cách đặt tên và cách thể hiện nhất quán. Chuẩn mã có thể quy định:

- Cách đặt tên biến, hàm, lớp, hằng số, package và module.
- Quy tắc tổ chức tệp, thư mục, import và thứ tự khai báo.
- Cách dùng dấu ngoặc, dấu chấm phẩy, khoảng trắng, xuống dòng và thụt lề.
- Giới hạn độ dài dòng, kích thước hàm hoặc cách chia khối lệnh.
- Cách viết comment, tài liệu API và thông báo lỗi.
- Các mẫu sử dụng ngôn ngữ hoặc thư viện mà nhóm khuyến nghị hay không cho phép.

**Định dạng mã (code formatting)** là phần quy ước liên quan đến cách trình bày văn bản mã nguồn, chẳng hạn khoảng trắng, thụt lề, dấu ngoặc, xuống dòng và cách đặt dấu phẩy. Định dạng thường có thể được tự động chuẩn hóa bằng formatter.

Hai khái niệm có phần giao nhau nhưng không hoàn toàn giống nhau. Formatter chủ yếu quyết định cách mã được trình bày. Linter hoặc công cụ kiểm tra quy tắc có thể đánh giá thêm cách đặt tên, import không dùng, mẫu cú pháp không mong muốn hoặc quy ước sử dụng API. Một số quy tắc chuẩn mã cần hiểu cấu trúc cú pháp nên không thể giải quyết chỉ bằng cách định dạng lại văn bản.

Ví dụ, hai đoạn mã sau có thể biểu diễn cùng một hành vi nhưng cách trình bày khác nhau:

```javascript
function total(items){let sum=0;for(const item of items){sum+=item.price;}return sum;}
```

Sau khi định dạng:

```javascript
function total(items) {
  let sum = 0;

  for (const item of items) {
    sum += item.price;
  }

  return sum;
}
```

Formatter giúp bố cục dễ đọc và nhất quán. Nhưng nếu `items` có thể chứa phần tử không có `price`, việc định dạng không phát hiện hay sửa được lỗi dữ liệu đó. Đây là lý do kết quả format cần được xem như một loại bằng chứng riêng trong hệ thống chất lượng.

## 2. Các loại công cụ kiểm tra

Nhóm thường kết hợp một số loại công cụ sau:

| Công cụ | Vai trò | Ví dụ kết quả |
|---|---|---|
| Formatter | Chuẩn hóa cách trình bày mã theo cấu hình | Dòng bị đổi thụt lề, dấu ngoặc hoặc xuống dòng |
| Linter | Kiểm tra quy tắc cú pháp, phong cách và một số mẫu mã đáng ngờ | Biến chưa dùng, import không dùng, quy tắc đặt tên bị vi phạm |
| Bộ kiểm tra kiểu | Phát hiện cách dùng kiểu dữ liệu không phù hợp hoặc thiếu an toàn theo hệ kiểu | Giá trị có kiểu không tương thích, truy cập thuộc tính không hợp lệ |
| Bộ kiểm tra chuẩn dự án | Áp dụng quy ước riêng của tổ chức hoặc codebase | Thiếu annotation, sai cấu trúc package, vi phạm quy tắc API nội bộ |
| Hook và plugin của IDE | Chạy một phần kiểm tra ngay khi lưu hoặc commit | Cảnh báo tại dòng đang sửa, tự định dạng tệp |

Ví dụ công cụ phổ biến theo hệ sinh thái gồm Prettier hoặc Black cho định dạng, ESLint hoặc Ruff cho linting, Checkstyle cho Java, gofmt cho Go và các plugin kiểm tra chuẩn trong IDE. Danh sách này chỉ minh họa; dự án nên chọn công cụ phù hợp với ngôn ngữ, framework và quy ước hiện hành.

Không nên giả định một formatter thay thế hoàn toàn linter, hoặc một linter kiểm tra được mọi tiêu chuẩn kiến trúc. Trước khi đưa công cụ vào CI, hãy xác định rõ loại vấn đề mà nó chịu trách nhiệm phát hiện và tránh cấu hình hai công cụ báo trùng một vấn đề theo những cách khó hiểu.

## 3. Chế độ kiểm tra và chế độ tự sửa

Nhiều formatter và linter hỗ trợ hai kiểu vận hành:

- **Check mode (chế độ kiểm tra):** đọc mã, đối chiếu với cấu hình và báo tệp nào chưa đạt. Công cụ thường trả mã thoát khác 0 nếu có vi phạm.
- **Fix mode (chế độ tự sửa):** tự động cập nhật những vấn đề mà công cụ có thể sửa an toàn, chẳng hạn khoảng trắng, dấu phẩy hoặc import theo quy tắc.

Trong quá trình phát triển, lập trình viên có thể chạy fix mode để chuẩn hóa mã rồi xem lại diff. Trong CI, check mode thường phù hợp hơn vì CI cần xác minh nội dung commit đã tuân thủ quy ước. Nếu CI tự sửa tệp trong workspace nhưng không đưa thay đổi đó vào commit, kết quả có thể gây nhầm lẫn: pipeline báo đã sửa nhưng kho mã vẫn chứa phiên bản cũ.

Một luồng sử dụng tham khảo:

1. Lập trình viên viết hoặc chỉnh sửa mã.
2. IDE hoặc pre-commit hook chạy formatter ở chế độ tự sửa nếu nhóm cho phép.
3. Lập trình viên xem diff sau khi formatter thay đổi tệp và chạy linter.
4. Commit chứa cả thay đổi chức năng và phần định dạng đã được chấp nhận.
5. CI chạy lại formatter ở chế độ check cùng các quy tắc lint bắt buộc.
6. Nếu kiểm tra thất bại, tác giả sửa mã hoặc cập nhật cấu hình thông qua quy trình được phê duyệt rồi đẩy commit mới.

Không nên để hook cục bộ trở thành bằng chứng duy nhất. Hook có thể chưa được cài, bị bỏ qua hoặc chạy với phiên bản khác. CI cần thực hiện lại các kiểm tra bắt buộc trên revision thực tế để kết quả có thể kiểm chứng.

## 4. Cấu hình chuẩn mã cần được quản lý như mã nguồn

Kết quả kiểm tra chỉ có ý nghĩa khi nhóm biết công cụ đã sử dụng cấu hình nào. Nếu mỗi máy phát triển có cấu hình khác nhau, cùng một tệp có thể đạt trên máy này nhưng thất bại trên máy khác.

Nên lưu các tệp cấu hình và phiên bản công cụ trong kho mã, ví dụ:

- Tệp cấu hình formatter và linter ở thư mục gốc hoặc vị trí được dự án quy định.
- Tệp cấu hình kiểm tra kiểu, import và quy ước riêng.
- File khóa dependency hoặc manifest ghim phiên bản công cụ.
- Script dùng chung để chạy các lệnh kiểm tra tại máy phát triển và trong CI.
- Tài liệu ngắn giải thích quy tắc quan trọng, cách chạy kiểm tra và cách xin ngoại lệ.

Ví dụ cấu hình khái quát:

```yaml
code_quality:
  formatter:
    enabled: true
    mode_in_ci: check
    config: .formatter-config
  linter:
    enabled: true
    config: .linter-config
    fail_on_error: true
  scope:
    source_paths:
      - src/
    exclude_paths:
      - generated/
      - vendor/
```

Đây là cấu trúc minh họa để mô tả ý nghĩa cấu hình, không phải schema chung của formatter hoặc linter. Tên trường và cách loại trừ phụ thuộc công cụ thực tế. Các thư mục như `generated/` hoặc `vendor/` chỉ nên loại trừ khi chính sách dự án quy định rõ; loại trừ quá rộng có thể che khuất mã do nhóm trực tiếp duy trì.

Khi cập nhật phiên bản công cụ hoặc cấu hình, nhóm nên đánh giá tác động trên một nhánh thử nghiệm, xác định số lượng cảnh báo thay đổi và thông báo thời điểm áp dụng. Việc nâng cấp có thể làm phát sinh nhiều kết quả mới dù mã không đổi, vì vậy cần phân biệt thay đổi mã với thay đổi công cụ hoặc rule set.

## 5. Đọc và diễn giải kết quả kiểm tra

Một báo cáo chuẩn mã và định dạng có thể trình bày danh sách tệp, dòng mã, quy tắc, thông điệp, mức độ và trạng thái kiểm tra. Hình thức cụ thể tùy công cụ, nhưng nhóm nên giữ đủ thông tin để tái hiện và xác minh.

Ví dụ báo cáo minh họa:

```text
src/order/OrderService.ts:42:7
  rule: no-unused-vars
  severity: error
  message: 'temporaryTotal' is assigned but never used

src/order/OrderService.ts
  formatter: failed
  message: File does not match the configured formatting rules
```

Kết quả thứ nhất là một vi phạm lint có thể xác định ở vị trí cụ thể. Kết quả thứ hai cho biết toàn bộ tệp không khớp định dạng mong đợi; để tìm khác biệt, tác giả có thể chạy formatter ở chế độ diff hoặc fix trên máy phát triển rồi xem thay đổi.

### Phân loại phát hiện

Khi nhận báo cáo, nên phân loại theo nguyên nhân và cách xử lý:

- **Vi phạm định dạng:** khoảng trắng, thụt lề, dấu ngoặc hoặc xuống dòng không theo formatter. Thường có thể tự sửa và kiểm tra lại.
- **Vi phạm quy ước:** tên định danh, thứ tự import, comment hoặc cấu trúc không tuân theo chuẩn nhóm. Cần sửa mã hoặc làm rõ quy ước nếu quy tắc chưa hợp lý.
- **Cảnh báo về cách viết mã:** biến không dùng, import dư, cấu trúc khó hiểu hoặc mẫu mã có nguy cơ. Cần đánh giá ngữ cảnh và ảnh hưởng trước khi sửa.
- **Lỗi cấu hình hoặc môi trường:** không tìm thấy config, phiên bản công cụ không tương thích, đường dẫn sai hoặc plugin không được tải. Đây là vấn đề của pipeline/cấu hình, không phải bằng chứng rằng mã đã vi phạm chuẩn.
- **Phát hiện không áp dụng:** mã sinh tự động, mã bên thứ ba hoặc trường hợp đặc thù được quy định miễn trừ. Cần có phạm vi loại trừ rõ và lý do được ghi nhận.

Không phải mọi công cụ đều cung cấp mức độ giống nhau. Nhóm cần ánh xạ mức độ của công cụ vào phân loại nội bộ một cách nhất quán, đồng thời giữ nguyên mã rule và thông điệp gốc để tra cứu khi cần.

### Một kết quả tốt cần có bằng chứng gì?

Để có thể xác minh, báo cáo nên gắn với:

| Thông tin | Vì sao cần |
|---|---|
| Commit hoặc revision | Xác định chính xác mã đã được kiểm tra |
| Đường dẫn và vị trí | Tìm lại đoạn mã có vấn đề |
| Tên công cụ và phiên bản | Biết bộ máy nào đã tạo kết quả |
| Phiên bản cấu hình và rule set | Tái hiện cùng tiêu chuẩn kiểm tra |
| Rule ID và thông điệp | Hiểu điều kiện nào bị vi phạm |
| Mức độ và trạng thái | Ưu tiên xử lý và theo dõi vòng đời phát hiện |
| Thời điểm chạy và trạng thái job | Phân biệt kết quả hiện tại với báo cáo cũ hoặc job lỗi |

Nếu chỉ lưu một thông báo chung như “format failed” mà không có revision, phiên bản công cụ hoặc đường dẫn báo cáo, nhóm sẽ khó xác định nguyên nhân khi kết quả khác nhau giữa các lần chạy.

## 6. Tích hợp kiểm tra chuẩn mã vào commit, PR và CI

Các kiểm tra có thể được bố trí ở nhiều thời điểm, tùy tốc độ và phạm vi:

| Thời điểm | Kiểm tra phù hợp | Mục tiêu |
|---|---|---|
| Khi lưu trong IDE | Formatter và một số lint rule nhanh | Phản hồi ngay tại vị trí đang sửa |
| Trước commit | Formatter check/fix, lint nhanh, kiểm tra whitespace | Giảm lỗi đơn giản trước khi tạo commit |
| Khi mở hoặc cập nhật PR | Bộ kiểm tra chuẩn mã đầy đủ trên phạm vi thay đổi hoặc dự án | Cung cấp bằng chứng cho tác giả và reviewer |
| Trong CI chính | Kiểm tra formatter, lint và các quy tắc bắt buộc với phiên bản đã ghim | Bảo đảm kết quả nhất quán trước khi hợp nhất |
| Theo lịch | Quét toàn bộ codebase và rà soát cấu hình | Tìm vi phạm tồn đọng và xu hướng theo thời gian |

Một pipeline tham khảo:

```mermaid
flowchart TD
    A[Commit hoặc cập nhật PR] --> B[Checkout đúng revision]
    B --> C[Khôi phục dependency và cấu hình]
    C --> D[Formatter check]
    D --> E[Linter và kiểm tra chuẩn mã]
    E --> F{Các kiểm tra đạt?}
    F -- Không --> G[Đính kèm báo cáo và đánh dấu CI thất bại]
    G --> H[Tác giả sửa mã hoặc xử lý cấu hình]
    H --> A
    F -- Có --> I[Chạy phân tích tĩnh và kiểm thử]
    I --> J[Tổng hợp bằng chứng và đánh giá quality gate]
    J --> K[Reviewer xem xét PR]
    K --> L[Đủ điều kiện hợp nhất]
```

Thứ tự thực tế có thể khác. Formatter và linter thường chạy nhanh nên được đặt sớm để phản hồi trước các job tốn thời gian. Một số nhóm chạy lint và test song song. Dù tổ chức theo cách nào, trạng thái cuối phải phản ánh các kiểm tra bắt buộc đã chạy trên cùng revision.

### Ví dụ script dùng chung

Để giảm khác biệt giữa máy phát triển và CI, dự án có thể cung cấp một script thống nhất:

```json
{
  "scripts": {
    "format:check": "prettier --check .",
    "format:fix": "prettier --write .",
    "lint": "eslint .",
    "quality:check": "npm run format:check && npm run lint"
  }
}
```

Đây là ví dụ cho một dự án JavaScript sử dụng npm và Prettier/ESLint. Dự án khác cần thay bằng lệnh tương ứng, nhưng nên giữ nguyên nguyên tắc: cùng một lệnh kiểm tra được gọi ở máy phát triển và CI; chế độ check không sửa file trong pipeline; phiên bản công cụ được khóa trong dependency lockfile.

## 7. Dùng kết quả làm điều kiện quality gate

Nhóm có thể dùng kết quả kiểm tra chuẩn mã như một điều kiện trong **quality gate**. Ví dụ:

- Không có lỗi lint thuộc nhóm bắt buộc trên mã mới.
- Formatter check phải đạt trên các tệp thuộc phạm vi quản lý.
- Không có lỗi cấu hình khiến kiểm tra bắt buộc bị bỏ qua.
- Các ngoại lệ đã được ghi nhận đúng quy trình.

Quality gate nên ưu tiên những quy tắc có ý nghĩa rõ và có thể sửa với chi phí hợp lý. Nếu một codebase cũ có hàng nghìn vi phạm định dạng, bật chặn toàn bộ ngay lập tức có thể khiến mọi PR bị chặn bởi nợ cũ. Có thể xác lập baseline, xử lý dần phần tồn đọng và yêu cầu mã mới tuân thủ ngay từ đầu.

Baseline cần được xác định rõ: so sánh với nhánh đích, chỉ kiểm tra tệp thay đổi hay dùng một mốc đã thống nhất. Nếu chỉ kiểm tra diff, cần bảo đảm việc đổi tên hoặc di chuyển tệp không làm mất phạm vi kiểm tra. Nếu kiểm tra toàn bộ dự án, cần kế hoạch xử lý cảnh báo cũ để tránh làm giảm khả năng phản hồi của nhóm.

Không nên dùng số lượng cảnh báo đơn thuần làm thước đo chất lượng. Một thay đổi có thể tăng số phát hiện do nâng cấp linter hoặc mở rộng phạm vi phân tích. Cần so sánh cùng phiên bản công cụ, cấu hình và phạm vi, đồng thời phân biệt cảnh báo mới với cảnh báo tồn đọng.

## 8. Xử lý ngoại lệ và mã không thuộc phạm vi

Một số trường hợp có thể cần miễn trừ có kiểm soát, chẳng hạn mã sinh tự động, mã vendor hoặc đoạn mã tương thích với giao thức bên ngoài. Ngoại lệ cần tuân theo nguyên tắc:

1. Xác định chính xác tệp, thư mục hoặc rule được miễn trừ.
2. Ghi lý do kỹ thuật và người chịu trách nhiệm.
3. Giới hạn phạm vi nhỏ nhất; tránh tắt toàn bộ rule chỉ vì một tệp đặc thù.
4. Nếu ngoại lệ có thời hạn, ghi mốc xem xét lại và điều kiện gỡ bỏ.
5. Kiểm tra cấu hình loại trừ để chắc chắn mã do nhóm duy trì vẫn được quét.

Ví dụ, loại trừ thư mục chứa mã sinh tự động có thể hợp lý nếu quy trình sinh mã được kiểm soát và mã đầu vào được kiểm tra. Tuy nhiên, nếu một phần mã nghiệp vụ được đặt nhầm trong thư mục bị loại trừ, vi phạm chuẩn mã ở đó sẽ không xuất hiện trong báo cáo. Chủ sở hữu mã và người quản lý quy tắc cần xem lại phạm vi loại trừ định kỳ.

Với một vi phạm không thể tự sửa an toàn, tác giả nên trao đổi với reviewer và chủ sở hữu mã. Nếu quy tắc không phù hợp, cần đưa bằng chứng cho người quản lý quy tắc xem xét thay đổi cấu hình. Không nên thêm suppression hoặc annotation miễn trừ chỉ để làm CI đạt mà không có lý do và phê duyệt theo chính sách.

## 9. Những sai lệch thường gặp khi đọc kết quả

| Sai lệch | Vì sao không chính xác | Cách diễn giải phù hợp |
|---|---|---|
| Formatter đạt nghĩa là mã đúng | Formatter chỉ chuẩn hóa cách trình bày | Cần thêm test, phân tích tĩnh và review |
| Không có lint warning nghĩa là không có lỗi | Rule set chỉ kiểm tra các mẫu đã cấu hình | Xem phạm vi rule, ngôn ngữ và giới hạn công cụ |
| CI không tìm thấy tệp nghĩa là không có vi phạm | Có thể job chưa tạo artifact hoặc đường dẫn sai | Xác minh trạng thái job và báo cáo đầu vào |
| Chạy formatter tự sửa trong CI là đủ | File trong workspace có thể khác nội dung commit | Chạy check mode và yêu cầu tác giả commit thay đổi |
| Tắt rule là cách xử lý cảnh báo nhanh | Có thể làm mất khả năng phát hiện cho toàn dự án | Xác minh cảnh báo, sửa mã hoặc tạo ngoại lệ hẹp có lý do |
| Số cảnh báo giảm luôn chứng minh chất lượng tăng | Có thể do đổi phiên bản, config hoặc phạm vi quét | So sánh cùng điều kiện và theo dõi phát hiện mới/tồn đọng riêng |

Một hệ thống tốt cần hiển thị cả trạng thái thành công, thất bại và chưa có dữ liệu. Nếu formatter job bị bỏ qua hoặc linter không khởi chạy, pipeline không nên trình bày kết quả như thể toàn bộ mã đã đạt chuẩn.

## 10. Checklist kiểm tra chuẩn mã và định dạng cho PR

- [ ] Quy ước chuẩn mã và định dạng được lưu trong kho mã hoặc tài liệu dự án có phiên bản.
- [ ] Formatter và linter được ghim phiên bản, dùng cấu hình thống nhất.
- [ ] Tác giả đã chạy formatter fix/check và xem lại diff sau khi tự sửa.
- [ ] CI chạy formatter ở chế độ check trên đúng revision.
- [ ] Linter và các quy tắc bắt buộc đã chạy trên phạm vi được xác định.
- [ ] Báo cáo chỉ rõ rule, tệp, vị trí, mức độ và thông điệp của phát hiện.
- [ ] Lỗi cấu hình, thiếu artifact và job bị bỏ qua được phân biệt với kết quả đạt.
- [ ] Ngoại lệ có phạm vi, lý do, người chịu trách nhiệm và phê duyệt phù hợp.
- [ ] Baseline và cách xác định mã mới được thống nhất để không bỏ sót vi phạm mới.
- [ ] Reviewer xem xét những vấn đề về khả năng đọc và quy ước mà công cụ không đánh giá được.

## Kết luận

Kết quả kiểm tra chuẩn mã và định dạng là bằng chứng cho biết mã đã tuân theo những quy ước trình bày và quy tắc phong cách được cấu hình hay chưa. Formatter chuẩn hóa cách trình bày; linter và bộ kiểm tra chuẩn mã phát hiện thêm các vi phạm quy tắc; CI xác minh các kiểm tra đó trên revision thực tế; báo cáo lưu lại rule, vị trí, phiên bản công cụ và cấu hình để có thể tái hiện. Khi được quản lý nhất quán và kết hợp với phân tích tĩnh, kiểm thử cùng review, nguồn bằng chứng này giúp PR dễ đọc hơn, giảm lỗi quy ước lặp lại và cải thiện chất lượng mã mới theo thời gian.
