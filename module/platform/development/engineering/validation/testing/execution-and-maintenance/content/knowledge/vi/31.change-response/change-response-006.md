# Snapshot hoặc golden file: quy trình xem xét và cập nhật

Snapshot hoặc golden file là dữ liệu chuẩn được lưu lại để so sánh với kết quả tạo ra trong những lần kiểm thử sau. Chúng thường được dùng để phát hiện thay đổi ngoài dự kiến trong giao diện, cấu trúc dữ liệu, phản hồi API, tài liệu sinh tự động, báo cáo hoặc đầu ra của một thuật toán. Khi kết quả mới khác baseline, test tạo ra một diff để nhóm xem xét.

Snapshot thay đổi không tự động có nghĩa là sản phẩm bị lỗi. Thay đổi có thể là kết quả mong đợi của một feature, nhưng cũng có thể là regression, khác biệt môi trường hoặc nhiễu do dữ liệu không ổn định. Vì vậy, cập nhật golden file là một quyết định kiểm thử cần có ngữ cảnh, bằng chứng và người phê duyệt. Nếu chấp nhận mọi diff chỉ để làm pipeline xanh, baseline sẽ dần phản ánh cả những lỗi mà test vốn cần phát hiện.

Trong vận hành test suite, quy trình tốt phải bảo đảm baseline có nguồn gốc rõ ràng, kết quả có thể tái lập, diff được xem xét đúng phạm vi và thay đổi được lưu cùng code hoặc phiên bản sản phẩm liên quan. Bài học này hướng dẫn cách quản lý vòng đời snapshot/golden file từ tạo mới, review, cập nhật đến kiểm tra lại trong CI/CD.

## 1. Snapshot và golden file dùng để làm gì?

Hai thuật ngữ thường được dùng gần nghĩa nhau:

- **Snapshot:** bản chụp kết quả tại một thời điểm, thường do test framework tạo và so sánh tự động.
- **Golden file:** tệp chuẩn được nhóm xem là kết quả mong đợi, dùng làm mốc đối chiếu cho những lần chạy sau.

Snapshot có thể được lưu dưới dạng text, JSON, XML, HTML, ảnh, PDF, file nhị phân hoặc cấu trúc dữ liệu được serialize. Golden file có thể là một snapshot do framework quản lý hoặc một artifact chuẩn được lưu riêng trong repository/kho dữ liệu kiểm thử.

Các trường hợp sử dụng thường gặp:

| Loại | Nội dung so sánh | Ví dụ |
| --- | --- | --- |
| UI visual snapshot | Ảnh render của màn hình hoặc component | Ảnh trang checkout ở viewport đã cố định |
| Component snapshot | Cấu trúc render hoặc cây component | Markup của một component theo props |
| API/output snapshot | JSON, XML, CSV hoặc response chuẩn | Báo cáo tổng hợp đơn hàng |
| Document snapshot | Tệp PDF, HTML hoặc tài liệu sinh tự động | Hóa đơn hoặc hợp đồng mẫu |
| Algorithm golden file | Kết quả chuẩn của thuật toán | Ma trận, biểu đồ hoặc kết quả tính toán |
| Serialization snapshot | Dữ liệu sau khi chuyển đổi/serialize | Cấu trúc sự kiện hoặc payload đã chuẩn hóa |

Snapshot phù hợp khi kết quả đầu ra có cấu trúc đủ ổn định và việc review khác biệt đem lại giá trị. Không nên dùng snapshot để thay thế mọi assertion. Một test chỉ so sánh toàn bộ response với một file lớn có thể khó giải thích chính xác điều kiện nào sai. Với quy tắc nghiệp vụ quan trọng, vẫn cần assertion tường minh cho invariant, status, quyền hoặc giá trị cần bảo vệ.

## 2. Nguyên tắc quản lý baseline

Golden file là một phần của test oracle. Nếu baseline sai hoặc không còn đại diện cho hành vi được chấp nhận, mọi phép so sánh sau đó đều có thể dẫn tới kết luận sai.

Một baseline đáng tin cậy cần:

- Được tạo từ phiên bản sản phẩm và môi trường đã xác định.
- Đại diện cho hành vi đã được chủ sở hữu sản phẩm hoặc component chấp nhận.
- Có đường dẫn, tên và định danh ổn định.
- Có thông tin về công cụ, phiên bản, dữ liệu và cấu hình đã tạo ra nó.
- Không chứa secret, dữ liệu cá nhân hoặc dữ liệu production không được phép.
- Được review khi tạo mới và khi cập nhật.
- Có lịch sử thay đổi để biết ai đã thay, vì sao và thay đổi nào đã được chấp nhận.

Không xem file snapshot mới sinh ra là chuẩn chỉ vì test framework đề nghị cập nhật. Người review phải hiểu thay đổi sản phẩm, expected behavior và bằng chứng của lần chạy.

### Baseline phải gắn với ngữ cảnh

Đối với snapshot phụ thuộc môi trường, cần lưu các thông tin phù hợp:

- Commit SHA hoặc artifact digest.
- Test ID và test run ID tạo baseline.
- Phiên bản framework, browser, runtime hoặc renderer.
- Hệ điều hành, font, viewport, device scale factor và theme nếu là visual test.
- Locale, timezone, seed, clock hoặc dữ liệu fixture nếu ảnh hưởng đầu ra.
- Phiên bản schema, serializer hoặc API contract.
- Người tạo, người review và thời điểm phê duyệt.

Không nhất thiết phải nhúng toàn bộ metadata vào mỗi file. Có thể lưu trong manifest hoặc metadata của test run, miễn là có thể truy lại nguồn gốc baseline.

## 3. Quy trình xem xét và cập nhật

Một thay đổi snapshot nên đi qua quy trình có thể lặp lại:

~~~mermaid
flowchart TD
    A[Chạy test với baseline hiện tại] --> B{Có diff?}
    B -->|Không| C[Giữ baseline]
    B -->|Có| D[Thu thập diff và metadata]
    D --> E[Phân loại thay đổi]
    E --> F{Thay đổi có chủ đích?}
    F -->|Không hoặc chưa rõ| G[Điều tra regression hoặc nhiễu môi trường]
    G --> A
    F -->|Có| H[Review nội dung và phạm vi]
    H --> I{Được phê duyệt?}
    I -->|Không| G
    I -->|Có| J[Cập nhật baseline có kiểm soát]
    J --> K[Chạy lại test và suite liên quan]
    K --> L[Lưu diff, lý do và approval]
~~~

Các bước thực hiện:

1. **Chạy với baseline hiện tại:** giữ nguyên phiên bản code, dữ liệu và cấu hình đã biết để tạo kết quả mới.
2. **Thu thập diff:** lưu actual output, expected output, report, ảnh so sánh hoặc thông tin khác biệt.
3. **Xác định phạm vi:** liệt kê snapshot nào thay đổi, test nào tạo ra chúng và thành phần sản phẩm liên quan.
4. **Phân loại:** thay đổi nghiệp vụ có chủ đích, regression, khác biệt môi trường, dữ liệu động hay lỗi trong chính test.
5. **Điều tra:** với diff chưa giải thích được, tái hiện trong môi trường tương đương và kiểm tra giả thuyết.
6. **Review:** người có trách nhiệm xem actual/expected và xác nhận từng thay đổi có hợp lý.
7. **Cập nhật:** chỉ ghi nhận các baseline đã được chấp thuận, giữ thay đổi nhỏ và có thể truy vết.
8. **Xác minh:** chạy lại test và các suite liên quan để bảo đảm baseline mới ổn định, không che defect.
9. **Lưu hồ sơ:** liên kết PR, lý do, reviewer, report và metadata.

Nếu chỉ một phần snapshot thay đổi, không cập nhật toàn bộ thư mục bằng một lệnh hàng loạt mà không xem từng diff. Một thay đổi lớn có thể hợp lệ, nhưng cần có danh sách phạm vi và giải thích cho mỗi nhóm kết quả.

## 4. Phân loại diff trước khi quyết định

Không phải mọi khác biệt đều có cùng nguyên nhân. Dùng phân loại để quyết định giữ baseline, sửa sản phẩm hay sửa điều kiện kiểm thử.

| Nhóm diff | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| Thay đổi sản phẩm có chủ đích | Requirement, UI, contract hoặc thuật toán đã được thay đổi và có acceptance criteria | Review với owner; cập nhật baseline nếu hành vi mới đúng |
| Regression | Actual output vi phạm yêu cầu hoặc làm thay đổi hành vi ngoài dự kiến | Giữ baseline cũ, tạo defect và điều tra |
| Nhiễu môi trường | Khác font, browser, renderer, timezone hoặc hệ điều hành | Chuẩn hóa môi trường hoặc quản lý baseline riêng theo nền tảng |
| Dữ liệu động | Timestamp, ID, thứ tự không ổn định hoặc dữ liệu ngẫu nhiên | Cố định seed/clock hoặc chuẩn hóa đúng trường động |
| Lỗi test/oracle | Snapshot được tạo sai, chọn nhầm vùng hoặc expected value không còn đúng | Sửa test và xác minh oracle trước khi cập nhật |
| Sai khác do công cụ | Nâng framework, serializer hoặc browser làm thay đổi output | Đánh giá tác động nâng cấp và review baseline theo phiên bản |
| Chưa xác định | Không có đủ bằng chứng để giải thích diff | Không chấp nhận tự động; bổ sung log, metadata và tái hiện |

Một diff có thể chứa nhiều loại thay đổi cùng lúc. Ví dụ, UI mới có thay đổi layout hợp lệ nhưng cũng có một nút bị mất do regression. Không phê duyệt toàn bộ ảnh chỉ vì feature đã đổi; tách vùng đúng và sai, rồi cập nhật phần đã được xác nhận.

## 5. Làm cho kết quả có thể tái lập

Snapshot test đặc biệt nhạy với môi trường. Nếu cùng code và dữ liệu tạo ra output khác nhau giữa các lần chạy, diff sẽ chứa nhiễu và nhóm khó nhận ra thay đổi thật.

### Cố định các nguồn biến động

Tùy loại snapshot, xem xét cố định:

- **Thời gian:** clock giả lập hoặc timestamp cố định trong test.
- **Ngẫu nhiên:** seed cố định và lưu phiên bản generator.
- **Định danh:** ID test ổn định thay cho UUID ngẫu nhiên.
- **Thứ tự:** sort dữ liệu theo khóa xác định trước khi serialize nếu thứ tự không thuộc contract.
- **Locale/timezone:** thiết lập rõ định dạng ngày, số, tiền tệ và múi giờ.
- **Môi trường render:** browser, OS, font, viewport, theme và device scale factor.
- **Định dạng file:** encoding, line ending, precision và serializer version.
- **Dữ liệu:** fixture riêng, snapshot dataset có version và cleanup nhất quán.

Không chuẩn hóa một thuộc tính nếu nó là một phần hành vi cần kiểm tra. Ví dụ, nếu thứ tự danh sách là yêu cầu nghiệp vụ, không sort trước khi so sánh vì thao tác đó sẽ che regression về thứ tự. Nếu timestamp là dữ liệu cần xác minh, không thay toàn bộ timestamp bằng placeholder.

### Chuẩn hóa có giới hạn

Một bước normalization có thể loại bỏ giá trị không ổn định như đường dẫn tạm hoặc thời gian sinh file, nhưng phải:

1. Có danh sách trường hoặc vùng được phép chuẩn hóa.
2. Có lý do giải thích vì sao giá trị đó không thuộc hành vi cần kiểm tra.
3. Chỉ áp dụng cho đúng test hoặc loại artifact liên quan.
4. Có test xác minh normalization không xóa thông tin có ý nghĩa.
5. Được review như code kiểm thử thông thường.

Tránh dùng biểu thức thay thế quá rộng như xóa mọi số, mọi chuỗi hoặc mọi thuộc tính. Điều đó có thể làm hai kết quả khác nhau về nghiệp vụ trở thành giống nhau.

### Ví dụ chuẩn hóa JSON

Giả sử response có trường request ID và timestamp thay đổi theo từng lần chạy, còn trạng thái và tổng tiền cần được so sánh chính xác:

~~~python
def normalize_response(payload):
    normalized = dict(payload)
    normalized.pop("requestId", None)
    normalized.pop("generatedAt", None)
    return normalized

actual = normalize_response(response.json())
assert actual == expected_snapshot
~~~

Ví dụ chỉ minh họa nguyên tắc. Nếu request ID hoặc thời gian là một phần contract cần kiểm tra, hãy assertion riêng về định dạng, tính duy nhất hoặc khoảng thời gian thay vì loại bỏ chúng hoàn toàn.

## 6. Review visual snapshot

Với ảnh giao diện, việc xem một con số pixel diff là chưa đủ. Người review cần hiểu vùng thay đổi và ý nghĩa của nó đối với trải nghiệm người dùng.

Một gói visual review nên có:

- Ảnh baseline.
- Ảnh actual từ lần chạy mới.
- Ảnh diff tô nổi vùng khác biệt.
- Overlay hoặc side-by-side để so sánh vị trí và kích thước.
- Viewport, browser, OS, font và device scale factor.
- Test ID, commit, dữ liệu fixture và trạng thái test.

Các loại khác biệt cần chú ý:

- Nội dung hoặc component biến mất/hiện thêm.
- Căn chỉnh, khoảng cách, kích thước hoặc thứ tự bị thay đổi.
- Màu sắc, font, độ tương phản hoặc trạng thái focus thay đổi.
- Text bị cắt, tràn, xuống dòng hoặc che khuất.
- Loading, error state hoặc responsive breakpoint không còn đúng.
- Pixel noise nhỏ do antialiasing hoặc renderer.

### Ngưỡng pixel và vùng động

Visual tool có thể dùng pixel threshold, perceptual threshold hoặc vùng mask. Các ngưỡng giúp giảm nhiễu nhưng không thay thế review:

- Ngưỡng quá thấp có thể báo nhiều thay đổi không đáng kể do render.
- Ngưỡng quá cao có thể bỏ qua thay đổi layout hoặc chi tiết quan trọng.
- Mask quá rộng có thể che nội dung thật sự bị lỗi.
- Mask cho quảng cáo, avatar hoặc timestamp cần có phạm vi và lý do rõ ràng.

Nếu cần mask một vùng động, hãy giới hạn kích thước, vị trí và loại nội dung; đồng thời kiểm tra rằng vùng đó không chứa thành phần quan trọng như giá tiền, quyền truy cập hoặc nút hành động. Với vùng thay đổi kích thước hoặc vị trí, mask cố định có thể không còn che đúng phần động.

Không phê duyệt visual baseline chỉ vì diff percentage thấp. Một thay đổi nhỏ về màu nút xác nhận hoặc trạng thái cảnh báo có thể có ý nghĩa lớn; ngược lại, một vùng ảnh lớn bị đổi do nền thời gian có thể không mang ý nghĩa nghiệp vụ. Review theo hành vi và rủi ro.

## 7. Review snapshot dữ liệu và tài liệu

Với JSON/XML/CSV hoặc tài liệu, review cấu trúc và semantics thay vì chỉ nhìn số dòng thay đổi.

Kiểm tra:

- Trường mới, trường mất, kiểu dữ liệu hoặc nullability thay đổi.
- Giá trị nghiệp vụ, tổng số, tiền tệ, đơn vị và rounding.
- Thứ tự phần tử nếu thứ tự có ý nghĩa.
- Encoding, locale, định dạng ngày và số.
- Header, footer, page break, font và nội dung bị cắt trong tài liệu.
- Metadata file, schema version và nguồn dữ liệu.

Với file lớn, dùng công cụ diff theo cấu trúc để thấy trường thay đổi. Với PDF hoặc tài liệu có layout, kết hợp text diff và render diff vì text có thể giống nhau trong khi bố cục bị lỗi. Với file nhị phân, cần công cụ chuyên biệt hoặc metadata đủ để xác định phần khác biệt; không chỉ ghi “binary changed”.

Nếu golden file đại diện cho kết quả tài chính, tính toán hoặc dữ liệu pháp lý, cần kiểm tra bằng ví dụ độc lập hoặc phép tính đối chứng. Không để snapshot trở thành nguồn chân lý duy nhất khi chưa xác minh tính đúng đắn của baseline.

## 8. Cập nhật snapshot trong test framework

Nhiều framework có lệnh ghi lại snapshot, nhưng lệnh đó chỉ tạo candidate baseline. Việc tạo file mới không thay thế bước review.

Ví dụ với Jest:

~~~bash
# Chạy test và hiển thị snapshot diff
npx jest path/to/component.test.js

# Tạo lại snapshot sau khi thay đổi đã được xác nhận
npx jest path/to/component.test.js -u
~~~

Sau khi dùng chế độ update:

1. Xem danh sách snapshot được thêm, sửa hoặc xóa.
2. Mở diff từng snapshot và đối chiếu với yêu cầu thay đổi.
3. Kiểm tra có snapshot nào đổi ngoài phạm vi feature không.
4. Chạy lại test mà không bật update mode để xác minh baseline mới khớp output thực tế.
5. Chạy suite liên quan và review PR như các thay đổi code khác.

Không chạy chế độ update tự động trong CI để làm build xanh. CI nên so sánh actual output với baseline đã commit và báo lỗi khi có diff chưa được phê duyệt. Người phát triển có thể tạo candidate ở local hoặc job riêng, sau đó đưa thay đổi baseline vào PR để review.

Với visual testing tool, cách tạo baseline phụ thuộc sản phẩm đang dùng. Quy trình vẫn cần giữ ảnh actual, baseline, diff, metadata và phê duyệt. Không giả định mọi công cụ đều có cùng lệnh update hoặc cùng cách tính ngưỡng.

## 9. Quy tắc review trong pull request

Thay đổi golden file nên xuất hiện cùng PR với thay đổi sản phẩm hoặc test đã tạo ra diff. Mô tả PR cần giải thích:

- Snapshot nào thay đổi và test ID nào tạo ra chúng.
- Hành vi hoặc requirement nào thay đổi.
- Vì sao actual output mới là kết quả được chấp nhận.
- Những khác biệt nào đã được điều tra và loại bỏ.
- Môi trường, browser, dữ liệu và tool version dùng để tạo baseline.
- Bằng chứng visual/text diff và cách tái tạo.
- Người review có thẩm quyền theo component hoặc nghiệp vụ.

Checklist cho reviewer:

- [ ] Thay đổi snapshot liên quan trực tiếp tới code hoặc requirement trong PR.
- [ ] Baseline cũ và actual mới có thể xem hoặc tải để so sánh.
- [ ] Diff đã được phân loại; không có thay đổi ngoài phạm vi chưa giải thích.
- [ ] Các trường động được cố định hoặc chuẩn hóa có giới hạn.
- [ ] Assertion quan trọng không bị bỏ hoặc làm yếu để phù hợp snapshot mới.
- [ ] Test được chạy lại mà không bật update mode và cho kết quả ổn định.
- [ ] Metadata và người phê duyệt được ghi nhận.
- [ ] Snapshot không chứa secret hoặc dữ liệu nhạy cảm.

Với thay đổi lớn, có thể cần review riêng của product owner, designer, API owner hoặc chuyên gia nghiệp vụ. Người tạo baseline không nên là người duy nhất tự phê duyệt thay đổi ở luồng rủi ro cao.

## 10. Quản lý phiên bản và xung đột

Khi snapshot được lưu trong Git, chúng đi cùng lịch sử code và có thể được review trong PR. Tuy nhiên, hai nhánh có thể cùng thay đổi một golden file hoặc cập nhật baseline trên các phiên bản sản phẩm khác nhau.

Quy tắc nên áp dụng:

- Giữ snapshot gần test tạo ra nó hoặc dùng thư mục theo component/domain.
- Đặt tên dựa trên test ID hoặc hành vi, không dùng tên chung như “snapshot-new”.
- Chỉ cập nhật snapshot sau khi nhánh đã tích hợp các thay đổi liên quan.
- Khi có merge conflict, tạo lại candidate từ phiên bản code cuối cùng và review lại; không ghép thủ công nội dung snapshot nếu không hiểu semantics.
- Với binary/visual baseline lớn, cân nhắc artifact store có versioning, retention và quyền truy cập thay vì làm repository phình to.
- Giữ manifest liên kết baseline với tool version và môi trường tạo ra.

Không dùng một golden file chung cho nhiều môi trường nếu output hợp lệ khác nhau theo nền tảng. Nếu cần baseline riêng theo browser/OS/locale, định danh rõ từng biến thể và chỉ duy trì những nền tảng thực sự thuộc phạm vi hỗ trợ.

## 11. Bảo mật và dữ liệu nhạy cảm trong snapshot

Snapshot có thể vô tình lưu dữ liệu người dùng, cookie, token, email, địa chỉ, số điện thoại, thông tin thanh toán hoặc dữ liệu nội bộ. Vì baseline thường tồn tại lâu trong lịch sử repository, việc đưa dữ liệu nhạy cảm vào snapshot có thể tạo rủi ro kéo dài.

Trước khi commit hoặc upload:

- Dùng dữ liệu giả lập và tài khoản test.
- Kiểm tra text, JSON, header, metadata ảnh và nội dung PDF.
- Loại bỏ hoặc thay thế secret theo quy tắc đã review.
- Không dùng dữ liệu production nếu chưa có phê duyệt và cơ chế ẩn danh phù hợp.
- Giới hạn quyền đọc đối với artifact cần giữ dữ liệu nhạy cảm.
- Có quy trình thu hồi secret và xử lý sự cố nếu phát hiện dữ liệu bí mật đã bị lưu.

Không chỉ xóa giá trị nhạy cảm khỏi file mới rồi coi lịch sử Git đã an toàn. Nếu secret từng được commit, cần xử lý theo quy trình lộ lọt: thu hồi/xoay vòng secret, đánh giá bản sao và làm sạch lịch sử khi chính sách yêu cầu.

## 12. Khi nào nên tạo, cập nhật, thay thế hoặc loại bỏ baseline?

Không phải mọi diff đều dẫn tới cập nhật file hiện tại. Có thể chọn:

| Quyết định | Khi phù hợp | Điều kiện |
| --- | --- | --- |
| Giữ baseline | Diff là regression hoặc chưa giải thích được | Tạo defect/điều tra; không chấp nhận actual |
| Cập nhật baseline | Hành vi mới có chủ đích và đã được xác nhận | Có diff, review, approval và test xác minh |
| Tạo baseline mới | Một hành vi hoặc biến thể nền tảng mới được hỗ trợ | Có ID/version mới và phạm vi rõ |
| Thay thế baseline | Định dạng, schema hoặc renderer đã thay đổi có kế hoạch | Có migration, đối chiếu và lịch sử nguồn gốc |
| Loại bỏ baseline | Test hoặc tính năng không còn được hỗ trợ | Có review khoảng trống kiểm thử và quyết định owner |

Khi loại bỏ snapshot, kiểm tra test còn assertion nào cần giữ không. Xóa baseline và xóa test là hai quyết định khác nhau. Nếu test vẫn có giá trị, có thể thay snapshot bằng assertion tường minh hoặc kiểm tra theo schema.

## 13. Chỉ số vận hành cho snapshot/golden file

Theo dõi các chỉ số giúp phát hiện quy trình baseline đang tạo quá nhiều nhiễu hoặc mất kiểm soát:

| Chỉ số | Ý nghĩa | Dấu hiệu cần xem xét |
| --- | --- | --- |
| Snapshot change volume | Số file hoặc vùng snapshot thay đổi mỗi PR/release | Tăng đột biến hoặc diff lớn không gắn với thay đổi sản phẩm |
| Approval latency | Thời gian từ khi có diff tới khi được review | Baseline bị tồn đọng hoặc owner không rõ |
| Rejected diff rate | Tỷ lệ candidate bị từ chối sau review | Có thể test hoặc môi trường tạo nhiều nhiễu |
| Unexplained diff count | Số diff chưa phân loại được | Thiếu metadata, tính tái lập hoặc owner |
| Flaky snapshot rate | Tỷ lệ lần chạy tạo diff không ổn định với cùng đầu vào | Renderer, dữ liệu hoặc normalization có vấn đề |
| Baseline age | Thời gian từ lần review/cập nhật gần nhất | Có thể baseline lỗi thời; cần xem cùng mức thay đổi sản phẩm |
| Review coverage | Tỷ lệ thay đổi baseline có người review phù hợp | Có nguy cơ cập nhật thiếu kiểm soát |

Không đặt mục tiêu giảm mọi snapshot change. Một sản phẩm đang đổi giao diện lớn có thể cần nhiều baseline update hợp lệ. Mục tiêu là giảm diff không giải thích được, giảm nhiễu và bảo đảm thay đổi được review đúng người.

## 14. Ví dụ quy trình cho thay đổi giao diện

Một nhóm thay đổi trang checkout: thêm phần hiển thị phí giao hàng và điều chỉnh bố cục trên màn hình nhỏ. Visual test tạo diff ở ba viewport.

1. Developer xác nhận requirement mới và danh sách viewport hỗ trợ.
2. CI lưu baseline, actual và diff cho từng viewport, kèm browser version và commit.
3. Reviewer kiểm tra ảnh ở kích thước desktop, tablet và mobile.
4. Nhóm xác nhận phí giao hàng xuất hiện đúng, tổng tiền không bị che và nút xác nhận vẫn nhìn thấy.
5. Một khác biệt do font trên runner mới được điều tra riêng; nhóm đồng bộ font thay vì mask cả vùng nội dung.
6. Baseline của ba viewport được cập nhật trong cùng PR, với lý do và reviewer.
7. CI chạy lại visual suite ở chế độ so sánh bình thường để xác nhận không còn diff ngoài dự kiến.

Nếu ảnh mobile cho thấy nút xác nhận bị đẩy ra ngoài viewport, không chấp nhận toàn bộ snapshot chỉ vì phần phí mới là thay đổi có chủ đích. Cần sửa layout hoặc requirement trước khi cập nhật baseline.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chạy update mode để làm CI xanh | Baseline mới có thể ghi nhận regression | Tạo candidate riêng và review diff |
| Chấp nhận toàn bộ snapshot trong một lần | Thay đổi ngoài phạm vi bị che khuất | Review theo test ID và nhóm hành vi |
| Chuẩn hóa quá rộng | Test mất khả năng phát hiện thay đổi thật | Chỉ normalize trường động đã xác định |
| Dùng snapshot thay mọi assertion | Khó hiểu điều kiện nghiệp vụ được bảo vệ | Giữ assertion tường minh cho invariant quan trọng |
| Bỏ qua metadata môi trường | Không tái hiện được visual diff | Ghi browser, OS, font, viewport và tool version |
| Mask vùng lớn để giảm nhiễu | Có thể che lỗi giao diện | Giới hạn mask và review nội dung vùng |
| Không review baseline mới | Golden file sai trở thành chuẩn lâu dài | Yêu cầu approval theo component/rủi ro |
| Commit dữ liệu nhạy cảm | Lộ thông tin kéo dài trong artifact/lịch sử | Dùng fixture giả lập và kiểm tra sanitization |

## 16. Tiêu chí hoàn thành

Quy trình xem xét và cập nhật snapshot/golden file có thể xem là đáng tin cậy khi:

- Baseline có nguồn gốc, phiên bản, test ID và ngữ cảnh tạo rõ ràng.
- Test chạy trong môi trường tái lập hoặc khác biệt môi trường được quản lý thành baseline riêng.
- Diff được thu thập và phân loại thành thay đổi có chủ đích, regression, nhiễu hoặc chưa xác định.
- Candidate baseline chỉ được cập nhật sau review phù hợp với mức rủi ro.
- Normalization và mask có phạm vi hẹp, có lý do và không làm yếu assertion quan trọng.
- CI so sánh với baseline đã phê duyệt; không tự động ghi đè baseline để làm build xanh.
- Thay đổi được lưu cùng code hoặc artifact liên quan, có người phê duyệt và lịch sử.
- Test được chạy lại sau cập nhật; dữ liệu nhạy cảm được loại bỏ hoặc bảo vệ đúng cách.

Hãy chọn một test đang tạo snapshot diff và thực hiện toàn bộ quy trình: chạy với baseline hiện tại, lưu actual/diff và metadata, phân loại từng khác biệt, xác nhận với requirement, review candidate, cập nhật có kiểm soát rồi chạy lại ở chế độ so sánh bình thường. Nếu người khác có thể truy lại vì sao baseline thay đổi, ai đã phê duyệt và test nào chứng minh kết quả mới đúng, snapshot đã trở thành bằng chứng kiểm thử có thể bảo trì thay vì một file được cập nhật để làm pipeline xanh.
