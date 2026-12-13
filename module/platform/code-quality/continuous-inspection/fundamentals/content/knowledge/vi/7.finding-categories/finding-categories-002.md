# Mức nghiêm trọng, độ tin cậy và xác suất ảnh hưởng

Continuous Inspection có thể tạo ra nhiều phát hiện từ phân tích mã, kiểm thử và các công cụ bảo mật. Nếu nhóm chỉ nhìn số lượng cảnh báo hoặc mức nghiêm trọng do công cụ gán, các quyết định sửa lỗi dễ thiếu nhất quán: có vấn đề cần xử lý ngay nhưng bị bỏ qua, trong khi cảnh báo ít tác động lại làm chậm pull request.

Để ưu tiên đúng, cần phân biệt ba khái niệm:

- **Mức nghiêm trọng (severity):** Hậu quả sẽ lớn đến đâu nếu phát hiện là đúng và vấn đề xảy ra?
- **Xác suất ảnh hưởng (likelihood):** Khả năng vấn đề thực sự được kích hoạt, khai thác hoặc gây tác động trong môi trường cụ thể là bao nhiêu?
- **Độ tin cậy (confidence):** Bằng chứng của công cụ cho thấy phát hiện có đúng là vấn đề được mô tả hay không?

Ba yếu tố này trả lời ba câu hỏi khác nhau. Một cảnh báo có hậu quả rất nghiêm trọng nhưng độ tin cậy thấp cần được xác minh nhanh. Một cảnh báo có độ tin cậy cao nhưng tác động nhỏ có thể được xử lý theo kế hoạch thông thường. Một lỗ hổng nghiêm trọng, có thể khai thác từ endpoint công khai và được xác nhận bằng bằng chứng rõ ràng thường cần ưu tiên cao.

## 1. Phân biệt loại phát hiện và mức nghiêm trọng

Trước khi chấm mức độ, cần hiểu công cụ đang báo loại vấn đề nào. Tùy nền tảng và bộ rule, phát hiện có thể thuộc các nhóm như:

| Loại phát hiện | Ý nghĩa | Ví dụ |
|---|---|---|
| Bug | Mẫu mã có khả năng gây hành vi sai hoặc lỗi chức năng | Dereference giá trị null, sai điều kiện biên, tài nguyên không được giải phóng |
| Vulnerability | Điểm yếu có thể bị khai thác để ảnh hưởng tới tính bảo mật hoặc toàn vẹn hệ thống | SQL injection, kiểm soát truy cập sai, xử lý dữ liệu đầu vào không an toàn |
| Security hotspot | Đoạn mã nhạy cảm cần review để xác định cách sử dụng có an toàn trong ngữ cảnh hay không | Xây dựng truy vấn, xử lý đường dẫn file, cấu hình mã hóa |
| Code smell | Cấu trúc mã làm tăng chi phí hiểu, sửa hoặc mở rộng | Hàm quá phức tạp, trách nhiệm trộn lẫn, logic lặp khó đồng bộ |
| Metric condition | Một chỉ số hoặc ngưỡng chất lượng không đạt | Coverage mã mới thấp hơn mục tiêu, duplication vượt ngưỡng |

Loại phát hiện cho biết bản chất của vấn đề và cách xác minh phù hợp. Mức nghiêm trọng mô tả hậu quả tiềm tàng. Ví dụ, hai phát hiện đều là bug nhưng một lỗi chỉ ảnh hưởng thông báo hiển thị, còn lỗi kia có thể làm sai số tiền thanh toán; chúng không nên được ưu tiên như nhau.

Một security hotspot cũng không tự động là vulnerability đã xác nhận. Hotspot cần được review để kết luận có rủi ro hay không. Tương tự, code smell thường phản ánh chi phí bảo trì chứ không nhất thiết gây lỗi chức năng ngay lập tức.

## 2. Mức nghiêm trọng (Severity): hậu quả nếu vấn đề xảy ra

Severity mô tả mức độ nghiêm trọng của hậu quả nếu phát hiện là đúng và điều kiện gây lỗi xuất hiện. Tên và số mức độ có thể khác nhau giữa công cụ. Một cách phân loại tổng quát thường gặp:

| Mức | Diễn giải | Ví dụ tác động |
|---|---|---|
| Blocker / Critical | Có thể gây hậu quả rất lớn, làm mất an toàn hoặc phá vỡ chức năng cốt lõi | Bỏ qua kiểm soát quyền truy cập, lộ dữ liệu nhạy cảm diện rộng, sai lệch giao dịch quan trọng |
| Major / High | Ảnh hưởng đáng kể tới chức năng, dữ liệu hoặc khả năng vận hành | Một luồng nghiệp vụ chính có thể thất bại, dữ liệu có thể bị sửa sai trong điều kiện xác định |
| Minor / Medium | Tác động giới hạn hoặc có cách tránh tương đối rõ | Một trường hợp ít gặp gây lỗi ở một phần chức năng, một số thao tác cần làm lại |
| Info / Low | Tác động trực tiếp nhỏ, chủ yếu là tín hiệu cải thiện hoặc cảnh báo phòng ngừa | Tên chưa rõ, cấu trúc có thể đơn giản hơn, một thực hành chưa nhất quán |

Các mức trên là cách diễn giải tham khảo, không phải chuẩn bắt buộc. Một số công cụ có thể dùng Blocker, Critical, Major, Minor, Info; công cụ khác dùng Critical, High, Medium, Low hoặc một thang riêng.

Khi đánh giá severity, hãy hỏi:

- Hành vi nào có thể sai hoặc bị lạm dụng?
- Dữ liệu, người dùng, dịch vụ hoặc quy trình nào bị ảnh hưởng?
- Tác động có thể lan sang hệ thống khác hay chỉ giới hạn trong một thành phần?
- Có thể khôi phục hoặc đảo ngược hậu quả không?
- Có biện pháp giảm thiểu sẵn có hay không?

Severity không nên được gán chỉ dựa trên số dòng mã hoặc độ khó sửa. Một thay đổi nhỏ có thể tạo ra hậu quả lớn nếu nằm trên ranh giới xác thực hoặc xử lý giao dịch.

## 3. Xác suất ảnh hưởng (Likelihood): khả năng vấn đề thực sự gây tác động

Likelihood mô tả khả năng một vấn đề được kích hoạt hoặc khai thác trong điều kiện sử dụng thực tế. Với bug, đó có thể là khả năng đầu vào hoặc trạng thái gây lỗi xuất hiện. Với vulnerability, đó có thể là khả năng kẻ tấn công tiếp cận và khai thác đường đi dữ liệu. Với code smell, nhóm có thể xem xác suất cấu trúc đó dẫn tới lỗi hoặc làm chậm thay đổi trong tương lai.

Có thể dùng thang định tính:

| Mức | Diễn giải | Dấu hiệu tham khảo |
|---|---|---|
| High / Likely | Khả năng xảy ra cao trong điều kiện hiện tại | Đường đi được gọi thường xuyên, đầu vào phổ biến hoặc endpoint công khai có thể tiếp cận |
| Medium / Possible | Có thể xảy ra khi một số điều kiện cụ thể xuất hiện | Cần trạng thái đặc biệt, cấu hình nhất định hoặc chuỗi thao tác nhiều bước |
| Low / Unlikely | Khó xảy ra trong môi trường hiện tại | Đường đi hiếm được dùng, cần nhiều điều kiện hạn chế hoặc có biện pháp giảm thiểu hiệu quả |

Các mức này cần dựa trên bằng chứng của hệ thống. Một số yếu tố hữu ích:

- **Reachability:** Đoạn mã có thể được gọi từ luồng thực tế hay không? Có đường đi dữ liệu từ nguồn đầu vào tới điểm nhạy cảm không?
- **Exposure:** Thành phần có được truy cập từ Internet, mạng nội bộ, tác vụ quản trị hay chỉ từ một job giới hạn?
- **Input control:** Ai có thể kiểm soát đầu vào? Dữ liệu có được kiểm tra, chuẩn hóa hoặc giới hạn không?
- **Usage frequency:** Luồng mã có được gọi thường xuyên hay chỉ trong trường hợp hiếm?
- **Preconditions:** Cần những điều kiện nào để lỗi xuất hiện? Những điều kiện đó có thể xảy ra đồng thời không?
- **Mitigations:** Có kiểm soát khác ngăn hoặc giảm tác động không? Biện pháp đó có được xác minh và hoạt động ổn định không?

Không nên kết luận likelihood thấp chỉ vì chưa từng thấy lỗi trong production. Việc thiếu sự cố được ghi nhận có thể do chưa có giám sát, chưa có lưu lượng phù hợp hoặc vấn đề chưa được phát hiện.

## 4. Độ tin cậy (Confidence): mức chắc chắn của phát hiện

Confidence thể hiện mức độ chắc chắn rằng cảnh báo phản ánh đúng một vấn đề trong mã đang được phân tích. Đây là đánh giá về **bằng chứng của phát hiện**, không phải mức độ nghiêm trọng của hậu quả và cũng không phải xác suất kẻ tấn công sẽ khai thác thành công.

Một số công cụ gán confidence theo các mức High, Medium, Low hoặc một thang riêng. Nếu công cụ không cung cấp trường này, nhóm có thể ghi nhận mức độ chắc chắn trong quá trình triage.

| Mức | Diễn giải | Ví dụ |
|---|---|---|
| High | Có bằng chứng trực tiếp, đường đi hoặc điều kiện vi phạm khá rõ | Scanner xác định dữ liệu đầu vào không tin cậy đi tới truy vấn mà không qua tham số hóa |
| Medium | Có dấu hiệu phù hợp nhưng cần thêm ngữ cảnh hoặc kiểm tra đường đi | Phát hiện giá trị có thể null nhưng chưa rõ điều kiện bảo đảm giá trị luôn được khởi tạo |
| Low | Cảnh báo dựa trên giả định hoặc thiếu ngữ cảnh quan trọng | Rule nhận diện một mẫu cú pháp nguy hiểm nhưng chưa biết lớp bao quanh có kiểm soát đầu vào hay không |

Confidence cao không có nghĩa vấn đề chắc chắn có thể khai thác trong production. Nó chỉ nói rằng công cụ hoặc người review có bằng chứng mạnh rằng điều kiện mã được cảnh báo thực sự tồn tại. Khả năng khai thác còn phụ thuộc likelihood và các biện pháp bảo vệ trong môi trường.

Ngược lại, confidence thấp không có nghĩa có thể bỏ qua. Nếu severity tiềm tàng rất cao, nhóm nên ưu tiên xác minh để loại trừ rủi ro. Một phát hiện có tác động lớn nhưng bằng chứng chưa đủ cần được chuyển tới người có chuyên môn phù hợp.

## 5. Kết hợp ba yếu tố để ưu tiên

Một cách thực hành là đánh giá lần lượt:

1. Xác định loại phát hiện và hậu quả có thể xảy ra.
2. Ước lượng severity dựa trên phạm vi và mức độ thiệt hại.
3. Ước lượng likelihood dựa trên khả năng tiếp cận, điều kiện kích hoạt và biện pháp giảm thiểu.
4. Đánh giá confidence dựa trên bằng chứng, đường đi dữ liệu và khả năng tái hiện.
5. Chọn hành động: xử lý ngay, xác minh bổ sung, đưa vào backlog hoặc ghi nhận ngoại lệ có kiểm soát.

Có thể dùng ma trận định tính severity × likelihood để hỗ trợ sắp xếp ưu tiên:

| Severity / Likelihood | Low | Medium | High |
|---|---|---|---|
| Critical | Cao: xác minh biện pháp giảm thiểu và lên kế hoạch xử lý khẩn | Rất cao: ưu tiên xử lý | Rất cao: xử lý khẩn cấp |
| High | Trung bình: giao người phụ trách và theo dõi | Cao: ưu tiên trong chu kỳ gần | Rất cao: xử lý trước khi phát hành theo chính sách |
| Medium | Thấp: lên kế hoạch phù hợp | Trung bình: đưa vào backlog có ưu tiên | Cao: xử lý sớm |
| Low | Thấp: theo dõi hoặc cải thiện khi phù hợp | Thấp đến trung bình | Trung bình: xem xét vì có thể ảnh hưởng thường xuyên |

Ma trận này chỉ là công cụ hỗ trợ quyết định. Các nhãn “cao” hay “thấp” cần được nhóm định nghĩa theo rủi ro của sản phẩm. Không nên coi điểm số tạo ra từ các mức thứ bậc là xác suất toán học chính xác. Với các vấn đề bảo mật nghiêm trọng, chính sách tổ chức có thể yêu cầu xử lý hoặc xác minh bất kể likelihood đang được đánh giá thấp.

Confidence được dùng song song với ma trận để quyết định mức độ cần xác minh:

- **Severity cao, likelihood cao, confidence cao:** có bằng chứng mạnh về một vấn đề rủi ro lớn; ưu tiên khắc phục ngay.
- **Severity cao, likelihood thấp, confidence cao:** vấn đề có thật nhưng ít có điều kiện xảy ra; đánh giá biện pháp giảm thiểu và kế hoạch xử lý.
- **Severity cao, confidence thấp:** không bỏ qua; chuyển xác minh khẩn tới người có chuyên môn và thu thập thêm bằng chứng.
- **Severity thấp, confidence cao:** phát hiện có thật nhưng hậu quả nhỏ; xử lý theo backlog hoặc quy tắc maintainability.
- **Confidence thấp, severity thấp:** kiểm tra nhanh nếu chi phí thấp, sau đó điều chỉnh rule hoặc ghi nhận false positive khi có bằng chứng.

Không nên nhân trực tiếp các nhãn High/Medium/Low để tạo ra một con số có vẻ chính xác. Nếu tổ chức sử dụng thang điểm định lượng, cần có định nghĩa, dữ liệu hiệu chỉnh và quy tắc chuyển điểm thành hành động.

## 6. Ví dụ đánh giá một số phát hiện

### Ví dụ A: Null dereference trên luồng thanh toán

Scanner phát hiện một giá trị có thể null được sử dụng trong hàm tính tổng tiền.

- **Severity:** High nếu có thể làm giao dịch thất bại hoặc tính toán sai; mức cụ thể phụ thuộc tác động nghiệp vụ.
- **Likelihood:** Medium hoặc High nếu dữ liệu đầu vào hợp lệ vẫn có thể tạo trạng thái null trong luồng phổ biến.
- **Confidence:** High nếu đường đi dữ liệu và vị trí dereference được xác định rõ.
- **Hành động:** Tái hiện bằng test cho trường hợp dữ liệu thiếu, sửa kiểm tra hoặc hợp đồng dữ liệu, rồi chạy lại test và inspection.

### Ví dụ B: SQL injection trên endpoint công khai

Scanner xác định dữ liệu request được nối trực tiếp vào câu truy vấn.

- **Severity:** Critical hoặc High tùy quyền truy cập của tài khoản cơ sở dữ liệu và dữ liệu mà endpoint có thể tác động.
- **Likelihood:** High nếu endpoint công khai, đầu vào do người dùng kiểm soát và không có lớp bảo vệ hiệu quả.
- **Confidence:** High nếu taint analysis cho thấy luồng source-to-sink rõ ràng; nếu thiếu ngữ cảnh, cần review thêm.
- **Hành động:** Ưu tiên xử lý, dùng truy vấn tham số hóa, kiểm tra quyền truy cập và bổ sung test bảo mật phù hợp.

### Ví dụ C: Code smell trong một hàm báo cáo nội bộ

Một hàm dài có nhiều nhánh và trộn truy vấn, định dạng dữ liệu, ghi log.

- **Severity:** Thường Low hoặc Medium vì chủ yếu làm tăng chi phí thay đổi; có thể cao hơn nếu gây sai kết quả báo cáo quan trọng.
- **Likelihood:** Medium nếu chức năng thường xuyên thay đổi hoặc các nhánh khó kiểm thử.
- **Confidence:** High nếu rule đo complexity và cấu trúc hàm rõ ràng.
- **Hành động:** Review trách nhiệm, tách logic khi giúp mã dễ hiểu hơn và bổ sung test cho các nhánh quan trọng.

### Ví dụ D: Security hotspot tại lời gọi xử lý đường dẫn file

Công cụ đánh dấu đoạn mã ghép đường dẫn từ tham số request.

- **Severity tiềm tàng:** High nếu có thể truy cập file ngoài vùng cho phép.
- **Likelihood:** Chưa thể kết luận nếu chưa biết dữ liệu đầu vào có được chuẩn hóa và giới hạn thư mục hay không.
- **Confidence:** Công cụ có thể chắc chắn rằng lời gọi nhạy cảm tồn tại, nhưng chưa xác nhận có lỗ hổng.
- **Hành động:** Review cách chuẩn hóa đường dẫn, kiểm tra canonical path và ranh giới thư mục, sau đó ghi rõ kết luận cùng bằng chứng.

Các ví dụ cho thấy một phát hiện không nên được xử lý chỉ bằng nhãn severity. Ngữ cảnh triển khai và độ tin cậy của bằng chứng có thể làm thay đổi thứ tự ưu tiên.

## 7. False positive, accepted risk và các trạng thái xử lý

Triage cần phân biệt ba tình huống:

- **False positive:** Phát hiện không phản ánh vấn đề thực tế trong ngữ cảnh mã. Ví dụ, scanner không nhận ra một bước validation đã được thực hiện an toàn ở lớp gọi.
- **Accepted risk:** Vấn đề có thật hoặc rủi ro còn tồn tại, nhưng người có thẩm quyền quyết định tạm chấp nhận dựa trên lý do, biện pháp giảm thiểu và thời hạn xem xét.
- **Won't fix / Deferred:** Nhóm quyết định không sửa trong thời điểm hiện tại hoặc chuyển sang thời điểm khác. Cần có lý do và người chịu trách nhiệm.

Không dùng false positive để đóng một phát hiện chỉ vì việc sửa tốn thời gian. Nếu vấn đề có thật nhưng được giảm thiểu ở một lớp khác, cần ghi lại đường đi và bằng chứng của biện pháp đó. Nếu chấp nhận rủi ro, cần xác định người phê duyệt, phạm vi ảnh hưởng, biện pháp giảm thiểu và ngày xem xét lại.

Một bản ghi triage nên có:

| Trường | Nội dung |
|---|---|
| Finding ID | Mã định danh ổn định của phát hiện |
| Rule / category | Rule và loại vấn đề |
| Severity | Hậu quả tiềm tàng |
| Likelihood | Khả năng xảy ra trong môi trường cụ thể |
| Confidence | Độ chắc chắn của bằng chứng |
| Evidence | Vị trí mã, đường đi dữ liệu, test hoặc log hỗ trợ |
| Decision | Fix, verify, false positive, accepted risk hoặc defer |
| Owner | Người chịu trách nhiệm |
| Review date | Thời điểm xem xét lại nếu chưa xử lý dứt điểm |

## 8. Dùng Quality Profile và Quality Gate đúng vai trò

Quality Profile quyết định rule nào được dùng để phát hiện vấn đề. Quality Gate quyết định điều kiện nào phải đạt để thay đổi được chấp nhận theo quy trình của nhóm.

Hai cơ chế này nên được thiết kế dựa trên ba yếu tố:

- **Profile:** Bật rule phù hợp với ngôn ngữ, kiến trúc, loại ứng dụng và rủi ro. Đặt tham số và mức độ nghiêm trọng nhất quán.
- **Gate:** Chọn điều kiện thực sự cần chặn, chẳng hạn vulnerability mới ở mức nghiêm trọng cao, bug quan trọng hoặc ngưỡng coverage mã mới.
- **Triage:** Quy định ai được xác nhận false positive, ai có thể chấp nhận rủi ro và bằng chứng nào cần lưu.

Không phải mọi phát hiện đều cần làm Quality Gate thất bại. Một code smell nhỏ có thể được đưa vào backlog; một vulnerability có khả năng khai thác cao có thể phải chặn merge. Chính sách cần được ghi rõ để người phát triển hiểu tại sao cùng một trạng thái pipeline lại dẫn tới hành động khác nhau.

Với hệ thống có nhiều vấn đề cũ, có thể áp dụng gate trên mã mới để ngăn rủi ro mới tích lũy, đồng thời theo dõi và xử lý nợ kỹ thuật hiện hữu theo kế hoạch. Phạm vi “mã mới”, baseline và nhánh tham chiếu phải nhất quán.

## 9. Quy trình triage có thể lặp lại

Một quy trình phân loại phát hiện nên có các bước rõ ràng:

1. **Thu nhận:** Gắn phát hiện với repository, commit, pull request, pipeline run và phiên bản cấu hình.
2. **Phân loại:** Xác định bug, vulnerability, hotspot, code smell hoặc vi phạm metrics.
3. **Đánh giá severity:** Ước lượng hậu quả nếu vấn đề xảy ra.
4. **Đánh giá likelihood:** Xem đường đi thực tế, khả năng tiếp cận, điều kiện kích hoạt và biện pháp giảm thiểu.
5. **Đánh giá confidence:** Kiểm tra bằng chứng của rule, vị trí mã, source-to-sink và khả năng tái hiện.
6. **Ưu tiên và giao việc:** Chọn hành động, người phụ trách và thời hạn phù hợp.
7. **Khắc phục hoặc quyết định:** Sửa, xác minh thêm, ghi nhận false positive hoặc chấp nhận rủi ro theo thẩm quyền.
8. **Xác minh và đóng:** Chạy lại phân tích, kiểm thử liên quan và cập nhật trạng thái có bằng chứng.
9. **Hiệu chỉnh:** Xem lại các cảnh báo lặp, false positive và quy tắc ưu tiên để cải thiện profile/gate.

Sơ đồ minh họa:

```mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Continuous Inspection"]
    B --> C["Phát hiện và phân loại"]
    C --> D["Đánh giá Severity"]
    D --> E["Đánh giá Likelihood"]
    E --> F["Đánh giá Confidence và bằng chứng"]
    F --> G{"Cần xác minh thêm?"}
    G -->|Có| H["Tái hiện / Review / Thu thập evidence"]
    H --> F
    G -->|Không| I["Ưu tiên và giao Owner"]
    I --> J{"Quyết định"}
    J -->|Fix| K["Sửa mã và kiểm thử"]
    J -->|False positive| L["Ghi lý do và bằng chứng"]
    J -->|Accepted risk| M["Phê duyệt, mitigation, review date"]
    K --> N["Chạy lại Inspection"]
    L --> O["Cập nhật trạng thái"]
    M --> O
    N --> O
```

Quy trình cần giữ lịch sử quyết định. Khi người khác xem lại phát hiện sau vài tháng, họ phải hiểu vì sao vấn đề được sửa, loại bỏ hoặc tạm chấp nhận.

## 10. Theo dõi chất lượng quyết định phân loại

Ngoài metrics của mã nguồn, nhóm có thể theo dõi chất lượng hoạt động triage:

| Chỉ số | Ý nghĩa | Cách dùng |
|---|---|---|
| Time to triage | Thời gian từ lúc phát hiện tới lúc có quyết định ban đầu | Nhận diện phát hiện đang bị bỏ quên |
| Time to remediate | Thời gian từ lúc xác nhận tới khi khắc phục và xác minh | Theo dõi khả năng xử lý vấn đề |
| False-positive rate | Tỷ lệ phát hiện được xác minh là false positive | Tìm rule hoặc cấu hình tạo nhiều cảnh báo nhiễu |
| Reopened findings | Số phát hiện đã đóng nhưng xuất hiện lại hoặc bị mở lại | Kiểm tra chất lượng sửa và tiêu chí đóng |
| Accepted-risk aging | Thời gian các rủi ro đã chấp nhận còn tồn tại | Nhắc xem xét lại biện pháp giảm thiểu và quyết định |
| Findings by severity and likelihood | Phân bố phát hiện theo mức hậu quả và khả năng xảy ra | Xác định nhóm rủi ro cần ưu tiên |

Các chỉ số này cần được dùng để cải thiện quy trình và phân bổ nguồn lực, không phải để xếp hạng cá nhân hoặc khuyến khích đóng cảnh báo nhanh mà thiếu bằng chứng.

## 11. Checklist phân loại phát hiện

- [ ] Đã xác định loại phát hiện và rule tạo ra nó.
- [ ] Severity mô tả hậu quả nếu vấn đề xảy ra.
- [ ] Likelihood dựa trên khả năng tiếp cận, điều kiện kích hoạt và biện pháp giảm thiểu.
- [ ] Confidence phản ánh độ chắc chắn của bằng chứng, không bị nhầm với mức nghiêm trọng.
- [ ] Phát hiện có vị trí mã, đường đi dữ liệu, log hoặc test hỗ trợ khi phù hợp.
- [ ] Các vấn đề severity cao nhưng confidence thấp được xác minh kịp thời.
- [ ] False positive có lý do và bằng chứng.
- [ ] Accepted risk có người phê duyệt, phạm vi, mitigation và ngày xem xét lại.
- [ ] Quality Gate chặn đúng các điều kiện quan trọng và phạm vi mã mới được định nghĩa rõ.
- [ ] Sau khi sửa hoặc thay đổi quyết định, kết quả được phân tích lại và lưu lịch sử.

## Kết luận

Mức nghiêm trọng mô tả hậu quả, xác suất ảnh hưởng mô tả khả năng vấn đề xảy ra trong môi trường thực tế, còn độ tin cậy mô tả sức mạnh của bằng chứng cho thấy phát hiện là đúng. Phân biệt ba yếu tố này giúp nhóm ưu tiên hợp lý: xác minh nhanh những cảnh báo có hậu quả lớn nhưng bằng chứng chưa đủ, xử lý khẩn các vấn đề nghiêm trọng có khả năng xảy ra cao và lên kế hoạch phù hợp cho các phát hiện tác động nhỏ.

Khi kết hợp phân loại phát hiện với Quality Profile, Quality Gate, quy trình triage và bằng chứng có thể truy nguyên, Continuous Inspection trở thành cơ chế quản lý rủi ro nhất quán. Nhóm có thể tập trung vào vấn đề thực sự quan trọng, hạn chế cảnh báo nhiễu và cải thiện chất lượng mã dựa trên quyết định có căn cứ.

