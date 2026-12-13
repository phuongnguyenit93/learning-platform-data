# Chính sách khi thiếu báo cáo hoặc chỉ số không áp dụng

Quality gate chỉ có thể đưa ra quyết định đáng tin cậy khi nhận được dữ liệu hợp lệ cho những điều kiện cần đánh giá. Trong pipeline thực tế, có lúc báo cáo coverage không được tạo, scanner không đọc được file, một module chưa có test, hoặc một chỉ số không phù hợp với loại mã đang phân tích. Nếu hệ thống tự coi dữ liệu thiếu là đạt, gate có thể cho phép hợp nhất một thay đổi chưa được kiểm tra. Nếu coi mọi chỉ số không áp dụng là bằng không hoặc thất bại, gate có thể chặn những thay đổi hợp lệ và tạo ra nhiều ngoại lệ không cần thiết.

Nhóm cần định nghĩa chính sách riêng cho các trạng thái dữ liệu: có giá trị hợp lệ, bằng không, không áp dụng, bị thiếu, không hợp lệ, không đầy đủ và đã lỗi thời. Các trạng thái này có ý nghĩa khác nhau. Đặc biệt, “không có báo cáo” không đồng nghĩa với “chỉ số bằng 0”, còn “không áp dụng” chỉ hợp lệ khi có căn cứ cho thấy phép đo thực sự không phù hợp với phạm vi đó. Chính sách gate phải chỉ rõ khi nào được tiếp tục, khi nào cần chạy lại, khi nào cần review thủ công và khi nào phải chặn thay đổi.

## Vì sao dữ liệu thiếu làm thay đổi ý nghĩa của quality gate?

Quality gate đánh giá một tập điều kiện dựa trên kết quả phân tích và các báo cáo được cung cấp. Ví dụ, gate có thể yêu cầu coverage trên mã mới đạt ngưỡng, không có vulnerability nghiêm trọng mới và duplication nằm trong giới hạn. Mỗi điều kiện cần một nguồn dữ liệu phù hợp.

Giả sử pipeline báo coverage 0%. Có ít nhất hai cách giải thích khác nhau:

- Test đã chạy, báo cáo hợp lệ được tạo và không có dòng mã đủ điều kiện nào được thực thi. Đây có thể là giá trị coverage thực sự bằng 0%.
- Test không chạy hoặc báo cáo coverage không được tạo, nên scanner không có dữ liệu để tính tỷ lệ. Đây là trạng thái thiếu dữ liệu, không phải 0%.

Nếu gate xử lý hai tình huống như nhau, nhóm sẽ không biết hệ thống đang đo chất lượng test hay đang gặp lỗi ở pipeline. Tương tự, một module không có mã mới có thể không có metric coverage mã mới trong lần phân tích đó. Trường hợp này có thể là không áp dụng theo định nghĩa metric, nhưng chỉ khi scanner đã xác nhận phạm vi mã mới rỗng và các bước bắt buộc khác vẫn hoàn tất.

Chính sách dữ liệu rõ ràng giúp gate phân biệt ba câu hỏi:

1. **Giá trị có đạt ngưỡng không?** Đây là đánh giá chất lượng dựa trên dữ liệu hợp lệ.
2. **Có đủ dữ liệu để đánh giá không?** Đây là đánh giá tính đầy đủ và độ tin cậy của pipeline.
3. **Điều kiện có áp dụng cho thay đổi này không?** Đây là đánh giá tính phù hợp của metric với phạm vi.

Không nên gộp ba câu hỏi này thành một phép so sánh số học đơn giản.

## Phân biệt các trạng thái dữ liệu

Trước khi cấu hình hành vi gate, nhóm cần thống nhất ý nghĩa của từng trạng thái. Tên trạng thái trong công cụ có thể khác nhau, nhưng mô hình nghiệp vụ nên đủ rõ để ánh xạ được.

| Trạng thái | Ý nghĩa | Ví dụ | Cách xử lý ban đầu |
|---|---|---|---|
| Có giá trị hợp lệ | Báo cáo đã được tạo và dữ liệu đủ điều kiện đánh giá | Coverage 82% từ test report đúng commit | So sánh với ngưỡng gate |
| Bằng không | Giá trị đo hợp lệ thực sự bằng 0 | Không có dòng nào được thực thi trong phạm vi coverage hợp lệ | Đánh giá theo ngưỡng, thường không đạt nếu yêu cầu coverage lớn hơn 0 |
| Không áp dụng (N/A) | Metric không có ý nghĩa hoặc không thuộc phạm vi được định nghĩa | PR chỉ sửa tài liệu, không có mã nguồn được đo coverage | Áp dụng chính sách N/A đã phê duyệt và lưu lý do |
| Bị thiếu (missing) | Không có dữ liệu hoặc báo cáo cần thiết | Test chưa chạy nên không có coverage XML | Chạy lại hoặc chặn theo mức bắt buộc |
| Không hợp lệ (invalid) | Có file nhưng không thể tin cậy hoặc không đọc được | XML hỏng, schema không đúng hoặc báo cáo sai định dạng | Coi là chưa có bằng chứng; sửa nguồn hoặc bước nhập báo cáo |
| Không đầy đủ (partial) | Chỉ một phần phạm vi được đo | Một module build thất bại, module khác vẫn có report | Hiển thị phạm vi thiếu và áp chính sách theo rủi ro |
| Lỗi thời (stale) | Dữ liệu hợp lệ nhưng không thuộc commit hoặc lần chạy hiện tại | Coverage report được lấy từ artifact của commit trước | Không dùng để quyết định commit hiện tại; tạo báo cáo mới |
| Không xác định (unknown) | Công cụ không thể kết luận trạng thái | Scanner gặp lỗi nội bộ hoặc không xác định được phạm vi | Giữ trạng thái chưa đánh giá và điều tra |

“Không có cảnh báo” cũng cần được phân biệt với “không phân tích được”. Nếu scanner chạy thành công trên toàn bộ phạm vi và không phát hiện issue, đó là kết quả hợp lệ với số issue bằng không. Nếu scanner không chạy hoặc bỏ qua module, số issue bằng không không thể được diễn giải như bằng chứng sạch.

## Quy tắc cốt lõi: không biến dữ liệu thiếu thành kết quả đạt

Khi một điều kiện bắt buộc thiếu dữ liệu, gate không có căn cứ để xác nhận điều kiện đó đạt. Với những kiểm tra bảo vệ rủi ro quan trọng, chính sách thường nên fail closed: trạng thái thiếu hoặc không xác định làm gate không đạt hoặc ở trạng thái chờ, cho đến khi có bằng chứng hợp lệ.

Fail closed không có nghĩa mọi metric N/A đều phải làm pipeline thất bại. Nó có nghĩa không được tự động coi một điều kiện bắt buộc là đạt khi chưa đánh giá được. Một metric thực sự không áp dụng có thể được bỏ qua theo chính sách rõ ràng; một báo cáo bị thiếu do lỗi pipeline thì phải được xử lý như thiếu bằng chứng.

### Fail closed

Fail closed là cách xử lý trong đó hệ thống từ chối cho qua khi không thể xác minh điều kiện bảo vệ. Cách này phù hợp với những kiểm tra có tác động lớn như phân tích bảo mật bắt buộc, kiểm tra lỗ hổng phụ thuộc, xác minh module quan trọng hoặc quality gate được dùng làm điều kiện hợp nhất.

Ví dụ, nếu bước phân tích bảo mật không chạy do lỗi scanner, pipeline không nên hiển thị “đạt” chỉ vì không có vulnerability nào trong kết quả rỗng. Trạng thái cần thể hiện phân tích thất bại hoặc chưa hoàn tất.

### Fail open có kiểm soát

Fail open cho phép quy trình tiếp tục khi một điều kiện không thể đánh giá. Cách này đôi khi cần thiết cho kiểm tra có mức rủi ro thấp, hệ thống không thể chặn phát hành vì một dịch vụ phụ trợ tạm thời, hoặc phạm vi đã được xác định là không áp dụng.

Tuy nhiên, fail open cần được giới hạn rõ: điều kiện nào được phép, trong bao lâu, ai phê duyệt, rủi ro nào được chấp nhận và biện pháp bù đắp nào được áp dụng. Không nên cấu hình mọi lỗi scanner hoặc mọi báo cáo thiếu thành trạng thái đạt chung.

### Trạng thái chờ hoặc chưa đánh giá

Một số nền tảng có trạng thái pending, unknown hoặc error. Đây thường là cách biểu diễn tốt hơn việc ép dữ liệu thiếu vào đạt/không đạt. Chính sách CI có thể giữ PR ở trạng thái chưa đủ điều kiện hợp nhất cho đến khi kiểm tra bắt buộc hoàn tất, hoặc cho phép một ngoại lệ có thời hạn theo quy trình phê duyệt.

Nhóm cần phân biệt trạng thái hiển thị của scanner với quyết định của hệ thống quản lý nhánh. Một scanner có thể báo “analysis failed”, trong khi branch protection phải quyết định trạng thái đó có chặn merge hay không.

## Chính sách theo từng loại dữ liệu

Không nên dùng một quy tắc chung cho tất cả báo cáo. Mức độ quan trọng và cách xác minh khác nhau giữa coverage, phân tích tĩnh, dependency scanning và các chỉ số khác.

### Coverage report bị thiếu

Coverage thường phụ thuộc vào test được thực thi và báo cáo được xuất ra. Nếu report bị thiếu, hãy kiểm tra:

- Task test có được chạy không và có hoàn tất không?
- Công cụ coverage có được kích hoạt và cấu hình đúng không?
- Báo cáo có được tạo tại đường dẫn mà scanner mong đợi không?
- Report có được tạo từ đúng commit và bytecode tương ứng không?
- Có module hoặc test source nào bị bỏ qua không?
- Log có cho thấy report không được nhập hoặc bị từ chối không?

Nếu coverage là điều kiện bắt buộc trên mã mới, thiếu report thường phải khiến gate chưa đạt hoặc chưa đánh giá. Pipeline cần chạy lại bước tạo report hoặc sửa cấu hình. Không nên mặc định coverage bằng 0, vì điều đó làm sai dữ liệu đo; cũng không nên tự coi là N/A chỉ để PR đi qua.

Nếu dự án chưa có test cho một loại module hoặc công cụ coverage không hỗ trợ ngôn ngữ đó, nhóm cần quyết định liệu metric có thực sự không áp dụng hay dự án đang thiếu một lớp kiểm tra cần thiết. N/A chỉ phù hợp khi có căn cứ kỹ thuật và chính sách đã định nghĩa; nếu test là yêu cầu chất lượng nhưng chưa có, đó là thiếu kiểm soát cần được ghi nhận.

### Báo cáo phân tích tĩnh bị thiếu

Nếu scanner không tạo kết quả, không kết nối được máy chủ phân tích hoặc không nhận diện được module, gate không có bằng chứng về bug, code smell và vulnerability trong phạm vi đó. Với phân tích tĩnh bắt buộc, trạng thái này thường phải chặn hợp nhất cho đến khi chạy thành công.

Nếu chỉ một module thất bại, không nên dùng kết quả của các module còn lại để đại diện cho toàn repository. Có thể hiển thị kết quả từng module và trạng thái tổng hợp là partial/failed. Nếu dự án có chính sách cho phép module thử nghiệm tạm thời chưa tham gia gate, ngoại lệ cần ghi rõ module, chủ sở hữu, ngày hết hạn và biện pháp bù đắp.

### Test report bị thiếu hoặc test không chạy

Test report cho biết test nào đã chạy, thành công, thất bại hoặc bị bỏ qua. Không có report có thể do test chưa chạy, test runner lỗi hoặc bước lưu artifact thất bại. Trường hợp này khác với report hợp lệ ghi nhận không có test.

Nếu kiểm thử là điều kiện bắt buộc, không có test report phải được xem là thiếu bằng chứng. Nếu một module không có test theo thiết kế, cần ghi nhận quyết định đó và xác định liệu quality gate có yêu cầu test tối thiểu hoặc kiểm tra thay thế hay không.

### Dependency hoặc security report bị thiếu

Các báo cáo dependency scanning, secret scanning hoặc kiểm tra bảo mật khác có thể bảo vệ những rủi ro mà phân tích source không bao phủ. Nếu báo cáo bảo mật bắt buộc không được tạo, không thể kết luận dự án không có lỗ hổng.

Chính sách nên quy định mức fail closed đối với các bước bảo mật quan trọng. Nếu công cụ phụ trợ tạm thời không khả dụng và tổ chức cho phép phát hành theo ngoại lệ, cần người có thẩm quyền chấp nhận rủi ro, thời hạn khắc phục và kiểm tra thay thế.

### Chỉ số không có ý nghĩa với loại thay đổi

Một số metric có thể không áp dụng trong một số trường hợp. Ví dụ, PR chỉ sửa tài liệu hoặc file cấu hình có thể không có dòng mã Java mới để tính coverage. Module chỉ chứa mã sinh tự động có thể được xử lý theo chính sách riêng đối với duplication.

Tuy nhiên, việc thay đổi loại file hoặc cấu trúc module không tự động làm metric N/A. Scanner cần xác nhận phạm vi thực sự không có đối tượng đo. Nếu có mã nguồn nhưng report bị thiếu, trạng thái là missing; nếu có đối tượng đo nhưng công cụ không hỗ trợ, đó là unsupported/unknown và cần quyết định riêng.

## Quyết định N/A phải có điều kiện rõ ràng

N/A (not applicable) là kết luận rằng một điều kiện không phù hợp với phạm vi đang đánh giá. Nó không phải một cách khác để biểu thị “không biết”, “không có dữ liệu” hoặc “chưa chạy”.

Một metric chỉ nên được đánh dấu N/A khi thỏa các điều kiện đã định nghĩa, chẳng hạn:

1. Phạm vi được xác định chính xác và đã được scanner xử lý thành công.
2. Không có đối tượng đủ điều kiện cho phép đo đó, hoặc loại thay đổi nằm ngoài mục tiêu metric theo chính sách.
3. Không có lỗi build, scanner, import report hoặc checkout khiến dữ liệu biến mất.
4. Các kiểm tra bắt buộc khác vẫn hoàn tất và kết quả được ghi nhận.
5. Lý do N/A có thể được truy vết, và ngoại lệ có người chịu trách nhiệm nếu cần.

Ví dụ, một PR chỉ sửa nội dung README, không thay đổi mã nguồn hoặc test, có thể được miễn điều kiện coverage mã mới nếu scanner xác nhận không có mã mới thuộc phạm vi. Ngược lại, một PR thêm mã Java nhưng coverage report không xuất hiện không đủ điều kiện N/A.

### N/A không phải là 0

Giá trị 0 là kết quả đo có ý nghĩa. Nếu có 50 dòng đủ điều kiện nhưng không dòng nào được test thực thi, coverage là 0%. N/A có nghĩa không có mẫu số phù hợp hoặc phép đo không thuộc phạm vi. Hai trường hợp phải được lưu và hiển thị riêng.

### N/A không phải là ngoại lệ tùy ý

Nếu nhóm muốn bỏ qua một metric cho một module, cần có tiêu chí xác định trước. Ví dụ, chỉ module tài liệu không có source mới được miễn coverage mã nguồn. Không nên cho phép người tạo PR tự chọn N/A chỉ vì metric đang không đạt.

### N/A cần có nguồn xác nhận

Nguồn xác nhận có thể là metadata build, danh sách file thay đổi, kết quả scanner, loại artifact hoặc quy tắc phạm vi đã được phê duyệt. Một chuỗi rỗng trong báo cáo không phải bằng chứng N/A.

## Ma trận chính sách đề xuất

Bảng dưới đây là mô hình tham khảo. Nhóm cần điều chỉnh theo mức rủi ro, công cụ và chính sách branch protection của dự án.

| Điều kiện | Trạng thái dữ liệu | Hành vi gate gợi ý | Bằng chứng hoặc bước tiếp theo |
|---|---|---|---|
| Coverage mã mới bắt buộc | Giá trị hợp lệ | So sánh với ngưỡng | Kiểm tra report và phạm vi |
| Coverage mã mới bắt buộc | Missing / invalid / stale | Không đạt hoặc pending | Tạo lại report trên đúng commit |
| Coverage mã mới | N/A có căn cứ | Bỏ qua điều kiện coverage theo policy | Lưu lý do và phạm vi được miễn |
| Coverage mã mới | Giá trị 0 hợp lệ | Không đạt nếu ngưỡng lớn hơn 0 | Kiểm tra test và các dòng đủ điều kiện |
| Static analysis bắt buộc | Scanner hoàn tất, không có issue | Đạt điều kiện issue | Xác minh toàn bộ module đã được quét |
| Static analysis bắt buộc | Scanner lỗi hoặc phạm vi partial | Không đạt hoặc pending | Sửa lỗi scanner/build và chạy lại |
| Security scan bắt buộc | Report thiếu hoặc stale | Fail closed theo chính sách bảo mật | Chạy lại hoặc xin ngoại lệ có phê duyệt |
| Duplication | Không có mã đủ điều kiện | N/A nếu scanner xác nhận phạm vi rỗng | Lưu kết quả xác nhận phạm vi |
| Complexity | Có mã nhưng không tính được | Unknown/invalid, không tự bỏ qua | Kiểm tra parser, ngôn ngữ và cấu hình |
| Một module tùy chọn | Được miễn có thời hạn | Cho phép tiếp tục theo ngoại lệ | Ghi owner, lý do, hết hạn và kiểm tra bù đắp |

Ma trận cần nêu rõ hành vi gate ở cả trạng thái N/A, missing, invalid và partial. Nếu chỉ định nghĩa ngưỡng cho giá trị số, nhóm vẫn chưa có chính sách cho trường hợp dữ liệu không tồn tại.

## Xây dựng luồng xử lý dữ liệu trong CI

Pipeline nên kiểm tra sự tồn tại, tính hợp lệ và tính đồng bộ của báo cáo trước khi chuyển chúng cho bước đánh giá gate. Một luồng tham khảo:

```mermaid
flowchart TD
    A[Checkout đúng commit] --> B[Build và chạy test]
    B --> C[Tạo source, bytecode và các report]
    C --> D[Kiểm tra report có tồn tại]
    D --> E{Report bắt buộc có đủ?}
    E -->|Không| F[Đánh dấu missing hoặc partial]
    F --> G[Chạy lại hoặc báo lỗi dữ liệu]
    E -->|Có| H[Kiểm tra định dạng và commit nguồn]
    H --> I{Report hợp lệ và mới?}
    I -->|Không| J[Đánh dấu invalid hoặc stale]
    J --> G
    I -->|Có| K[Đánh giá phạm vi và tính áp dụng]
    K --> L{Metric có áp dụng?}
    L -->|Có| M[So sánh giá trị với ngưỡng]
    L -->|Không| N[Xác nhận N/A và lưu lý do]
    M --> O[Tổng hợp điều kiện quality gate]
    N --> O
    O --> P{Tất cả điều kiện bắt buộc được xử lý?}
    P -->|Không| Q[Pending hoặc fail theo policy]
    P -->|Có| R[Trả trạng thái gate và bằng chứng]
```

Các bước cụ thể phụ thuộc công cụ. Một số integration plugin tự kiểm tra report và trạng thái scanner; một số pipeline cần script xác thực artifact trước khi gọi analyzer. Dù dùng cách nào, phải giữ nguyên khác biệt giữa lỗi tạo report và kết quả metric không đạt.

### Kiểm tra tính đồng bộ của báo cáo

Một report có thể tồn tại nhưng được tạo từ commit cũ. Pipeline nên gắn artifact với commit, build ID hoặc metadata tương ứng. Nếu không thể xác nhận nguồn, không dùng report đó để đánh giá PR hiện tại.

### Kiểm tra định dạng và tính đầy đủ

File XML hoặc JSON có thể tồn tại nhưng bị cắt giữa chừng, sai schema hoặc chỉ chứa một module. Chỉ kiểm tra sự tồn tại của file là chưa đủ. Cần xác thực parse thành công, định dạng phiên bản được hỗ trợ và phạm vi module được kỳ vọng.

### Tổng hợp trạng thái theo điều kiện bắt buộc

Gate tổng hợp cần biết mỗi điều kiện đang ở trạng thái đạt, không đạt, N/A hợp lệ, pending hoặc error. Một điều kiện tùy chọn có thể không chặn merge; điều kiện bắt buộc thiếu dữ liệu phải được xử lý theo chính sách fail closed hoặc ngoại lệ được phê duyệt.

## Phân biệt lỗi pipeline với chất lượng mã không đạt

Hai tình huống này cần có thông báo và người xử lý khác nhau.

| Tình huống | Ý nghĩa | Người hoặc nhóm thường xử lý |
|---|---|---|
| Quality gate không đạt | Phân tích hoàn tất, dữ liệu hợp lệ, một hoặc nhiều ngưỡng chất lượng không thỏa | Developer và owner của module xử lý vấn đề mã |
| Build/test thất bại | Mã không build được hoặc test thất bại | Developer và nhóm build/test |
| Report thiếu | Bước tạo hoặc lưu report chưa hoàn tất | Owner pipeline, build hoặc test tooling |
| Report không hợp lệ | File hỏng, sai schema hoặc không đọc được | Owner công cụ tạo report và cấu hình scanner |
| Report lỗi thời | Dữ liệu thuộc commit hoặc build khác | Owner CI sửa luồng artifact và liên kết commit |
| Phân tích partial | Một phần module hoặc loại file không được phân tích | Owner repository và analyzer configuration |
| Metric N/A hợp lệ | Phép đo không áp dụng theo định nghĩa và phạm vi | Gate ghi nhận ngoại lệ theo policy |

Nếu mọi trạng thái đều hiển thị đơn giản là “Quality Gate Failed”, developer có thể mất thời gian sửa mã trong khi nguyên nhân thật là pipeline không tạo coverage report. Ngược lại, nếu lỗi pipeline bị biến thành “Skipped” mà không chặn hoặc ghi nhận, nhóm có thể bỏ qua một khoảng trống kiểm soát kéo dài.

## Quy trình xử lý khi báo cáo bị thiếu

Khi gate báo thiếu dữ liệu, người xử lý nên đi theo trình tự:

1. **Xác định điều kiện bị thiếu:** coverage, test execution, static analysis, dependency scan hay dữ liệu khác.
2. **Kiểm tra bước tạo dữ liệu:** task tương ứng có được kích hoạt và hoàn tất không?
3. **Kiểm tra artifact:** file có tồn tại, parse được, đủ module và đúng định dạng không?
4. **Kiểm tra commit nguồn:** report có được tạo từ đúng commit và bytecode tương ứng không?
5. **Kiểm tra cấu hình nhập:** scanner có đọc đúng đường dẫn và phiên bản report không?
6. **Phân loại trạng thái:** missing, invalid, partial, stale hay N/A có căn cứ.
7. **Áp dụng policy:** chạy lại, sửa pipeline, chờ kết quả hoặc xin ngoại lệ theo thẩm quyền.
8. **Lưu bằng chứng:** log, build ID, commit, lý do và kết quả sau khi xử lý.

Không nên sửa trực tiếp số liệu báo cáo hoặc tạo file rỗng để thỏa điều kiện scanner. Làm như vậy chỉ che lỗi dữ liệu và khiến gate mất ý nghĩa.

## Ngoại lệ có kiểm soát khi không thể khôi phục ngay

Đôi khi dịch vụ phân tích hoặc hệ thống CI gặp sự cố và không thể tạo báo cáo trong thời gian xử lý PR. Nếu chính sách tổ chức cho phép tiếp tục, cần có quy trình ngoại lệ rõ ràng.

Một ngoại lệ nên bao gồm:

- Điều kiện hoặc báo cáo đang bị thiếu.
- Commit, PR, module và phạm vi bị ảnh hưởng.
- Nguyên nhân đã biết hoặc trạng thái điều tra.
- Mức rủi ro khi tiếp tục mà chưa có kết quả.
- Người phê duyệt có thẩm quyền phù hợp.
- Biện pháp bù đắp, ví dụ review thủ công, chạy scan thay thế hoặc kiểm tra trên môi trường khác.
- Thời hạn ngoại lệ và người chịu trách nhiệm chạy lại kiểm tra.
- Bằng chứng sau khi dịch vụ phục hồi và kết quả xác minh cuối cùng.

Ngoại lệ không nên tự động kéo dài. Khi hết hạn, hệ thống cần nhắc hoặc đưa trạng thái trở lại chưa đạt nếu kiểm tra bắt buộc chưa được hoàn tất. Với kiểm tra bảo mật quan trọng, quyền chấp nhận ngoại lệ cần thuộc đúng người có trách nhiệm quản lý rủi ro.

## Ví dụ: coverage report không được tạo trong PR

Một PR bổ sung hai lớp Java mới. Quality gate yêu cầu coverage mã mới tối thiểu 80%. Pipeline build thành công, nhưng bước test bị đánh dấu skipped do cấu hình profile CI. Scanner vẫn chạy và không tìm thấy coverage report.

Nếu hệ thống coi report thiếu là 0%, PR sẽ thất bại như thể test đã chạy nhưng không bao phủ dòng nào. Điều đó không đúng với dữ liệu thực tế. Nếu hệ thống coi report thiếu là N/A, PR có thể được hợp nhất dù hai lớp mới chưa được kiểm thử. Cả hai cách đều làm sai ý nghĩa của metric.

Chính sách đúng nên đánh dấu coverage là missing và quality gate ở trạng thái pending hoặc failed theo quy định. Owner CI kiểm tra vì sao test bị skipped, bật lại task test, tạo coverage report từ đúng commit và chạy scanner lại. Khi report hợp lệ được nhập, gate mới so sánh coverage thực tế với ngưỡng 80%.

Nếu nhóm quyết định cho phép một ngoại lệ khẩn cấp, ngoại lệ phải có người phê duyệt, lý do, kiểm tra bù đắp và hạn hoàn tất test. Không thay đổi trạng thái dữ liệu thành N/A chỉ để bỏ qua điều kiện.

## Ví dụ: metric không áp dụng với thay đổi tài liệu

Một PR chỉ sửa README và tài liệu hướng dẫn. Scanner xác nhận diff không có mã nguồn hoặc test thuộc phạm vi coverage. Các bước bắt buộc về checkout, kiểm tra cấu hình và phân tích vẫn hoàn tất. Theo policy của dự án, coverage mã mới có thể được đánh dấu N/A vì không có đối tượng đo.

Gate bỏ qua riêng điều kiện coverage, nhưng vẫn thực hiện các kiểm tra khác áp dụng cho PR, chẳng hạn kiểm tra secret trong file thay đổi hoặc kiểm tra định dạng tài liệu nếu dự án yêu cầu. Báo cáo ghi rõ lý do N/A là “không có mã nguồn đủ điều kiện trong diff”, kèm commit và phạm vi đã kiểm tra.

Nếu PR đồng thời thay đổi file Java nhưng coverage report thiếu, metric không thể được đánh dấu N/A chỉ vì phần lớn thay đổi là tài liệu. Điều kiện áp dụng phải được đánh giá trên toàn bộ phạm vi mã đủ điều kiện.

## Ví dụ: phân tích một phần module bị lỗi

Một repository có ba module: `api`, `billing` và `reporting`. Hai module đầu build và phân tích thành công; module `reporting` không biên dịch được do thiếu dependency. Báo cáo tổng hợp vẫn có dữ liệu từ hai module.

Nếu gate chỉ kiểm tra “có ít nhất một report”, nó có thể đánh dấu đạt dù module thứ ba chưa được phân tích. Chính sách cần yêu cầu đủ tất cả module bắt buộc hoặc ghi rõ danh sách module được miễn theo ngoại lệ. Trạng thái tổng hợp phải là partial/failed cho đến khi module `reporting` được xử lý.

Nếu module `reporting` là tùy chọn và đã có ngoại lệ được phê duyệt, gate có thể tiếp tục theo policy, nhưng kết quả phải thể hiện module bị bỏ qua, lý do, owner và thời hạn. Không nên trình bày kết quả như một lần phân tích toàn repository đầy đủ.

## Thiết kế thông báo để developer biết phải làm gì

Thông báo của gate nên chỉ ra điều kiện, trạng thái dữ liệu và hành động cần thiết. Một thông báo như “Coverage failed” không đủ khi report thực tế bị thiếu.

Thông báo hữu ích nên bao gồm:

- Tên điều kiện gate và metric liên quan.
- Giá trị đo hoặc trạng thái dữ liệu: missing, invalid, stale, partial hay N/A.
- Phạm vi module, file hoặc mã mới được đánh giá.
- Nguồn báo cáo và commit/build ID.
- Nguyên nhân đã biết hoặc bước cần kiểm tra.
- Owner hoặc nhóm chịu trách nhiệm khi lỗi thuộc pipeline.
- Hành động tiếp theo: sửa mã, chạy lại test, khôi phục scanner hay xin ngoại lệ.

Ví dụ:

```text
Quality Gate: PENDING
Condition: New Code Coverage
Data status: MISSING
Commit: 4f82a1c
Expected report: coverage/coverage.xml
Reason: Test task was skipped; no report was produced.
Next action: Run the test and coverage tasks, then rerun analysis.
```

Ví dụ này thể hiện trạng thái chưa đánh giá vì thiếu report. Khi report tồn tại và hợp lệ, thông báo mới hiển thị giá trị coverage cùng ngưỡng cần đạt.

## Theo dõi chất lượng dữ liệu của quality gate

Không chỉ theo dõi số lần gate đạt hoặc không đạt. Nhóm nên đo cả độ tin cậy của dữ liệu đầu vào và tần suất ngoại lệ.

| Chỉ số vận hành | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Tỷ lệ report bắt buộc được tạo thành công | Mức ổn định của bước tạo artifact | Phát hiện lỗi test, build hoặc coverage tooling |
| Tỷ lệ phân tích đầy đủ | Tỷ lệ lần chạy bao phủ tất cả module bắt buộc | Phát hiện khoảng trống phạm vi |
| Tỷ lệ report invalid hoặc stale | Mức lỗi định dạng hoặc đồng bộ commit | Cải thiện luồng artifact và metadata |
| Tỷ lệ N/A theo metric/module | Tần suất điều kiện được bỏ qua | Phát hiện cấu hình N/A quá rộng hoặc module chưa được hỗ trợ |
| Số ngoại lệ và tuổi ngoại lệ | Mức sử dụng fail open có kiểm soát | Rà soát ngoại lệ kéo dài hoặc không có owner |
| Tỷ lệ chạy lại thành công | Khả năng khôi phục sau lỗi dữ liệu | Đánh giá độ ổn định CI và thời gian xử lý |
| Tỷ lệ gate pending/error | Số lần chưa thể đưa ra quyết định | Tìm điểm nghẽn của scanner và pipeline |

Nếu tỷ lệ N/A tăng đột ngột sau một thay đổi cấu hình, cần kiểm tra xem phạm vi có bị thu hẹp ngoài ý muốn hay không. Nếu report stale tăng, cần xem lại cách đặt tên artifact, cache và liên kết commit. Những chỉ số này giúp nhóm biết gate có đáng tin cậy hay chỉ thường xuyên hiển thị trạng thái đạt.

## Quy ước cấu hình và trách nhiệm

Để chính sách được áp dụng nhất quán, nhóm nên thống nhất:

1. Danh sách metric bắt buộc và nguồn báo cáo tương ứng.
2. Định nghĩa trạng thái valid, zero, N/A, missing, invalid, partial, stale và unknown.
3. Điều kiện cụ thể để một metric được đánh dấu N/A.
4. Hành vi gate cho từng trạng thái và mức rủi ro của điều kiện.
5. Các bước chạy lại và người chịu trách nhiệm khi report thiếu hoặc sai.
6. Quyền phê duyệt ngoại lệ, thời hạn và biện pháp bù đắp.
7. Cách hiển thị trạng thái từng module và trạng thái tổng hợp.
8. Lịch rà soát tỷ lệ N/A, lỗi report và ngoại lệ.

Owner của metric cần hiểu cách tính và giới hạn của dữ liệu. Owner pipeline cần bảo đảm artifact được tạo và chuyển giao đúng commit. Owner quality gate cần xác định điều kiện bắt buộc và hành vi khi thiếu dữ liệu. Những vai trò này có thể do cùng một nhóm đảm nhiệm ở dự án nhỏ, nhưng trách nhiệm phải rõ.

## Checklist trước khi chấp nhận kết quả quality gate

- [ ] Tất cả báo cáo bắt buộc đã được tạo từ đúng commit.
- [ ] Báo cáo tồn tại, đọc được và đúng định dạng.
- [ ] Phạm vi module/file được kỳ vọng đã được phân tích đầy đủ.
- [ ] Không dùng artifact lỗi thời hoặc lấy từ build khác.
- [ ] Giá trị 0 được phân biệt với dữ liệu missing.
- [ ] N/A có điều kiện, lý do và bằng chứng xác nhận.
- [ ] Partial, invalid và unknown được xử lý theo policy, không tự chuyển thành đạt.
- [ ] Điều kiện bảo mật quan trọng có hành vi fail closed hoặc ngoại lệ được phê duyệt.
- [ ] Gate hiển thị rõ điều kiện không đạt và hành động tiếp theo.
- [ ] Mọi ngoại lệ có owner, người phê duyệt, biện pháp bù đắp và thời hạn.
- [ ] Kết quả tổng hợp không che giấu module hoặc report bị bỏ qua.

## Kết luận

Quality gate cần phân biệt giá trị hợp lệ, giá trị bằng không, N/A, missing, invalid, partial, stale và unknown. Giá trị 0 là kết quả đo; N/A là kết luận có căn cứ rằng metric không áp dụng; missing hoặc invalid là thiếu bằng chứng và không thể tự động coi là đạt. Với điều kiện bắt buộc, đặc biệt các kiểm tra bảo mật và phân tích phạm vi quan trọng, nhóm nên dùng fail closed hoặc trạng thái pending cho đến khi dữ liệu hợp lệ. Fail open chỉ nên được dùng trong phạm vi có giới hạn, người phê duyệt, thời hạn và biện pháp bù đắp. Khi pipeline xác minh report, gate hiển thị rõ trạng thái và mọi ngoại lệ được truy vết, quyết định đạt/không đạt mới phản ánh đúng chất lượng mã và độ đầy đủ của quy trình kiểm tra.
