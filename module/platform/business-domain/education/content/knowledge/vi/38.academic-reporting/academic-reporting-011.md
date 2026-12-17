# Kiểm tra dữ liệu thiếu, trùng và sai liên kết trước khi chốt báo cáo

> **Trọng tâm bài học:** Kiểm chứng dữ liệu bắt buộc, đơn vị đếm và quan hệ học vụ trước khi cho từng chỉ tiêu được chốt. **Nguyên tắc cốt lõi:** Một dòng có đủ mã hoặc một tổng số khớp chưa chứng minh báo cáo đúng; phải giữ được nguồn, trạng thái tại mốc xét và lý do của mọi đối tượng được tính, bị loại hoặc còn treo.

## Mục tiêu học tập

- Phân loại dữ liệu thiếu theo trạng thái, phân biệt thiếu trường, thiếu đối tượng, thiếu sự kiện và thiếu bằng chứng.
- Thiết kế kiểm tra trùng vật lý, xung đột phiên bản và trùng nghiệp vụ mà không xóa lịch sử học vụ.
- Kiểm chứng liên kết đúng cơ sở đào tạo, chương trình áp dụng, kỳ học, lần đăng ký và lần thi.
- Tính đối chiếu trước và sau phép nối, chỉ rõ số lượng hoặc tổng tiền bị nhân sai ở độ hạt nào.
- Lập phiếu chất lượng có phạm vi chặn, chủ xử lý và bằng chứng chạy lại trước khi phê duyệt báo cáo.

## 1. Mục tiêu và phạm vi

Một báo cáo đào tạo có thể cộng đúng nhưng vẫn phản ánh sai thực tế. Một sinh viên bị nhập hai lần có thể làm tăng quy mô lớp; một kết quả thi nối nhầm lần đăng ký có thể làm thay đổi tỷ lệ đạt; một chương trình áp dụng sai khóa có thể làm sinh viên bị báo thiếu điều kiện tốt nghiệp.

Bài này thuộc phạm vi **BUSINESS_DOMAIN_EDUCATION**, tập trung vào kiểm tra dữ liệu nghiệp vụ trước khi chốt báo cáo đào tạo. Mục tiêu là xác định:

- Dữ liệu nào bắt buộc có trong từng trạng thái học vụ.
- Hai dòng giống nhau là bản ghi trùng hay hai sự kiện hợp lệ.
- Một liên kết tồn tại trong cơ sở dữ liệu có đúng sinh viên, cơ sở đào tạo, kỳ học và chương trình áp dụng hay không.
- Khi nào được chốt, khi nào phải trả dữ liệu về đơn vị sở hữu để xử lý.
- Làm thế nào chứng minh số liệu đã chốt có thể tái lập và đối chiếu.

Các kiểm tra dưới đây đi từ hồ sơ nhập học, chương trình đào tạo, mở lớp và đăng ký đến lịch học, thi, điểm, học phí và xét tốt nghiệp. Bài không trình bày lại kỹ thuật BA cơ bản. Mọi quy tắc học vụ trong ví dụ đều là **quy tắc giả lập của một cơ sở đào tạo cụ thể**, không phải quy định chung áp dụng cho mọi trường.

## 2. Chốt định nghĩa báo cáo trước khi kiểm tra dữ liệu

### 2.1. Đơn vị đếm quyết định đâu là “trùng”

Không dùng chung một khóa đếm cho mọi báo cáo.

| Đối tượng | Ý nghĩa nghiệp vụ | Ví dụ khóa nhận diện | Điều không được suy diễn |
|---|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục đào tạo | Cơ sở đào tạo + mã học phần + phiên bản danh mục | Hai lớp cùng học phần không phải một lớp |
| Lớp học phần | Lần tổ chức giảng dạy học phần trong một kỳ | Cơ sở đào tạo + mã lớp học phần | Mã hiển thị lớp có thể lặp ở kỳ khác |
| Kỳ học | Khoảng thời gian học vụ có danh tính riêng | Cơ sở đào tạo + mã kỳ | Không suy kỳ chỉ từ tháng của ngày nhập dữ liệu |
| Lần đăng ký | Một giao dịch đăng ký của một sinh viên vào lớp | Mã lần đăng ký, kèm sinh viên và lớp đích | Hủy rồi đăng ký lại có thể là hai lần khác nhau |
| Lần thi | Một lần dự thi thuộc lần đăng ký, hoặc đối tượng tương đương được quy chế cho phép | Mã lần thi + liên kết lần đăng ký | Thi lại không mặc nhiên là học lại |
| Công nhận tín chỉ | Quyết định công nhận một kết quả cho yêu cầu của chương trình đích | Mã quyết định + dòng công nhận | Có tín chỉ được công nhận không đồng nghĩa có đăng ký học tại trường |

“Độ hạt” của báo cáo là ý nghĩa của một dòng dữ liệu đầu ra. Ví dụ:

- Báo cáo quy mô lớp: một dòng cho mỗi lớp học phần, đếm lần đăng ký đang có hiệu lực tại mốc chốt.
- Báo cáo người học: đếm sinh viên khác nhau trong phạm vi đã chọn, không cộng số người của từng lớp vì một sinh viên học nhiều lớp.
- Báo cáo kết quả học tập: một kết quả học phần được chọn theo chính sách cho mỗi lần đăng ký hoặc mỗi yêu cầu chương trình, tùy chỉ tiêu.
- Báo cáo thi: có thể đếm từng lần thi, vì vậy nhiều lần thi của cùng một đăng ký là hợp lệ.
- Báo cáo công nợ học phí: đếm hoặc cộng khoản phải thu, điều chỉnh và thanh toán theo định nghĩa tài chính; không lấy số lần thi làm đơn vị tính học phí.

Trước khi chạy kiểm tra trùng, phải trả lời “trùng ở độ hạt nào?”.

### 2.2. Hợp đồng số liệu tối thiểu

Mỗi lần chốt cần có một đặc tả ngắn nhưng đủ xác định số liệu:

| Thành phần | Cần làm rõ |
|---|---|
| Phạm vi | Cơ sở đào tạo, đơn vị quản lý, khóa tuyển sinh, chương trình, kỳ học |
| Chỉ tiêu | Đếm người, đăng ký, lần thi, tín chỉ hay tiền; tử số và mẫu số |
| Điều kiện đưa vào | Trạng thái có hiệu lực, ngày hiệu lực, đối tượng được tính |
| Điều kiện loại ra | Hủy đăng ký, danh sách chờ, rút học, hồ sơ chưa được duyệt tùy báo cáo |
| Mốc chốt | Thời điểm nghiệp vụ và múi giờ |
| Độ đầy đủ nguồn | Mỗi hệ thống đã cung cấp dữ liệu đến mốc nào |
| Chính sách | Mã cơ sở đào tạo, phiên bản quy chế, phiên bản chương trình áp dụng |
| Cách xử lý cập nhật muộn | Giữ bản đã chốt, phát hành bản điều chỉnh hay mở lại theo thẩm quyền |
| Chủ sở hữu | Đơn vị xác nhận nguồn và người phê duyệt báo cáo |

**Mốc chốt nghiệp vụ** và **thời điểm trích xuất** khác nhau. Một quyết định có hiệu lực trước mốc chốt nhưng được nhập sau khi trích xuất là dữ liệu đến muộn. Không thể kết luận báo cáo đủ chỉ vì mọi tệp nguồn đều được xuất vào cùng một ngày.

## 3. Bối cảnh giả lập: cơ sở đào tạo Sao Mai

Dùng bối cảnh sau để kiểm tra xuyên suốt bài:

- Cơ sở đào tạo: Sao Mai, mã `SM`.
- Kỳ báo cáo: `2026-1`.
- Mốc chốt: `15/01/2027 17:00, UTC+07:00`.
- Khóa `K26` áp dụng chương trình `CT-CNTT-K26-v2`.
- Khóa `K25` áp dụng chương trình `CT-CNTT-K25-v1`, trừ sinh viên có quyết định chuyển chương trình được duyệt và có hiệu lực.
- Quy chế học vụ dùng trong tình huống: `SM-QCHV-2026.2`. Phạm vi hiệu lực của từng điều khoản phải được lưu trong danh mục chính sách; không áp toàn bộ phiên bản mới cho mọi sự kiện quá khứ.

Một số quy tắc **chỉ dành cho tình huống này**:

| Mã | Quy tắc của Sao Mai |
|---|---|
| SM-R01 | Đăng ký học phần HP101 cần bằng chứng đã đạt HP001 hoặc quyết định công nhận tương đương hợp lệ theo chương trình áp dụng tại thời điểm xét đăng ký |
| SM-R02 | Đăng ký trong danh sách chờ không chiếm suất, không được tính vào quy mô lớp đã xác nhận |
| SM-R03 | Số đăng ký đã xác nhận còn hiệu lực không vượt sức chứa lớp đã được phê duyệt; việc tăng sức chứa cần quyết định riêng |
| SM-R04 | Hai đăng ký đang có hiệu lực của cùng sinh viên không được có buổi học bắt buộc trùng nhau, trừ ngoại lệ đã phê duyệt theo phạm vi quy chế |
| SM-R05 | Kết quả dùng trong báo cáo phải là kết quả đã được xác nhận theo quy chế; quyết định phúc khảo có hiệu lực trước mốc chốt phải được phản ánh ở đúng phiên bản điểm |
| SM-R06 | Tín chỉ được công nhận phải gắn với sinh viên, chương trình đích, yêu cầu được đáp ứng và quyết định có hiệu lực; không cộng hai lần tín chỉ cho cùng một yêu cầu đã được đáp ứng |

Những trường khác có thể có cách xử lý học lại, giới hạn tín chỉ, trùng lịch hoặc điểm thi khác. Khi triển khai thực tế, thay bảng này bằng chính sách của đúng cơ sở đào tạo, đúng đối tượng và đúng phiên bản; không coi các mã giả lập là căn cứ pháp lý.

## 4. Kiểm tra dữ liệu thiếu theo điều kiện nghiệp vụ

### 4.1. Thiếu không chỉ là ô rỗng

Có ít nhất bốn dạng thiếu cần phân biệt:

1. **Thiếu trường:** lần đăng ký không có mã sinh viên hoặc mã lớp.
2. **Thiếu đối tượng:** có lần thi nhưng không có lần đăng ký đích trong tập dữ liệu cần dùng.
3. **Thiếu sự kiện:** nguồn đã ghi nhận phúc khảo được duyệt nhưng tập trích xuất chưa có phiên bản điểm thay thế.
4. **Thiếu bằng chứng:** hệ thống đánh dấu đủ tiên quyết nhưng không truy được kết quả học trước hoặc quyết định công nhận tương đương.

Dữ liệu “có chữ” vẫn có thể thiếu: `UNKNOWN`, `0`, dấu gạch ngang hoặc mã tự gán không phải bằng chứng hợp lệ cho cơ sở đào tạo, chương trình hay kết quả học tập.

### 4.2. Không ép mọi ô rỗng thành lỗi

Tính bắt buộc phải đi cùng trạng thái và thời điểm.

| Dữ liệu | Khi bắt buộc | Khi có thể chưa có |
|---|---|---|
| Chương trình áp dụng cho sinh viên | Khi dùng hồ sơ để xét điều kiện đăng ký, tiến độ hoặc tốt nghiệp | Hồ sơ tuyển sinh chưa hoàn tất phân chương trình, nếu chưa thuộc phạm vi báo cáo đó |
| Lớp học phần đích | Lần đăng ký đã xác nhận | Yêu cầu chọn nguyện vọng chưa tạo đăng ký lớp, nếu mô hình quản lý tách riêng |
| Điểm đã xác nhận | Báo cáo kết quả cuối kỳ cho đối tượng đã đến hạn hoàn tất điểm | Đăng ký đang học, chờ thi, chờ chấm hoặc hủy theo đúng quy chế |
| Quyết định công nhận tín chỉ | Khi dùng tín chỉ ngoài quá trình học tại trường để đáp ứng yêu cầu chương trình | Không có yêu cầu công nhận nào phát sinh |
| Mã lần đăng ký gốc | Bản ghi học lại khi quy trình yêu cầu truy vết quan hệ học lại | Lần đăng ký lần đầu |
| Chứng từ thanh toán | Khi khoản được báo là đã thanh toán | Khoản học phí chưa đến hạn hoặc chưa thanh toán |

Không thay điểm thiếu bằng 0 để “đủ dữ liệu”. Điểm 0 là kết quả học tập có ý nghĩa riêng. Cũng không thay trạng thái chưa chấm bằng không đạt nếu quy chế chưa cho phép kết luận đó.

Nên giữ nguyên trường nghiệp vụ và bổ sung phân loại chất lượng, chẳng hạn `MISSING_REQUIRED`, `NOT_APPLICABLE`, `PENDING_EXPECTED`. Không ghi các nhãn chất lượng này vào cột điểm.

### 4.3. Kiểm tra đầy đủ ở cấp tập dữ liệu

Báo cáo có thể không còn ô rỗng nhưng vẫn thiếu cả nhóm người học. Cần đối chiếu tổng kiểm soát theo cơ sở đào tạo, kỳ, khóa và đơn vị quản lý:

- Hồ sơ nhập học đã hoàn tất nhưng chưa xuất hiện trong tập sinh viên thuộc phạm vi báo cáo.
- Lớp đã mở và có đăng ký nhưng bị thiếu toàn bộ do bộ lọc trạng thái.
- Điểm của một đợt thi chưa đồng bộ dù các đợt khác đã đủ.
- Quyết định công nhận tín chỉ được quản lý ở nguồn riêng chưa được đưa vào xét tiến độ.
- Một đơn vị quản lý gửi số liệu muộn hơn các đơn vị còn lại.

Tỷ lệ trường không rỗng đạt 100% không chứng minh tập dữ liệu đầy đủ.

## 5. Kiểm tra dữ liệu trùng mà không xóa mất lịch sử học vụ

### 5.1. Ba lớp trùng cần xử lý khác nhau

**Trùng vật lý:** cùng một mã lần đăng ký, cùng phiên bản và cùng nội dung xuất hiện hai lần do nhập tệp lặp. Cần xác định nguồn và quy tắc chọn bản duy nhất; giữ dấu vết dòng bị loại khỏi tập báo cáo.

**Xung đột phiên bản:** cùng mã lần đăng ký và cùng số phiên bản nhưng khác trạng thái hoặc khác lớp đích. Đây không phải trường hợp tùy ý giữ dòng cuối. Phải xác định bản được hệ thống nguồn xác nhận.

**Trùng nghiệp vụ:** hai mã lần đăng ký khác nhau nhưng cùng sinh viên và cùng lớp, cùng đang chiếm suất tại mốc chốt, trong khi chính sách chỉ cho một đăng ký hiệu lực. Khóa kỹ thuật vẫn duy nhất nên kiểm tra khóa chính không phát hiện được lỗi này.

### 5.2. Những trường hợp thường bị nhầm là trùng

| Hiện tượng | Cách xác minh trước khi kết luận |
|---|---|
| Một sinh viên có hai hồ sơ | Có phải cùng người không; hồ sơ thuộc hai cơ sở đào tạo hay hai chương trình được quản lý riêng; có quyết định hợp nhất danh tính không |
| Một học phần được học ở hai kỳ | Có phải học lại hợp lệ; mỗi lần có mã đăng ký và kết quả riêng không |
| Hai lần đăng ký trong cùng kỳ | Có hủy lần đầu và đăng ký lại; khoảng hiệu lực có chồng nhau không |
| Nhiều lần thi cho một đăng ký | Có phải thi lần đầu, thi lại hoặc lần bổ sung được phép; mỗi lần có mã riêng không |
| Hai bản điểm cho một lần thi | Có quyết định phúc khảo; bản cũ có bị thay thế và bản mới đã được xác nhận chưa |
| Hai quyết định công nhận liên quan cùng học phần | Có điều chỉnh hoặc thay thế quyết định cũ; có cùng đáp ứng một yêu cầu chương trình không |
| Hai dòng học phí cùng sinh viên | Có phải hai khoản phải thu, hai lần thanh toán hoặc một bút toán điều chỉnh hợp lệ không |

Không ghép sinh viên chỉ bằng họ tên và ngày sinh. Đây có thể là dấu hiệu để rà soát, không đủ để tự động hợp nhất hồ sơ.

Không dùng `DISTINCT` trên toàn bộ đầu ra như một cách sửa mặc định. Nó có thể che lỗi nguồn, không loại được trùng nghiệp vụ khác mã, và có thể làm mất hai sự kiện hợp lệ có cùng giá trị hiển thị.

### 5.3. Khóa kiểm tra phải có phạm vi và hiệu lực

Ví dụ ứng viên quy tắc phát hiện trùng nghiệp vụ:

> Trong phạm vi SM và kỳ 2026-1, một sinh viên không có hơn một lần đăng ký lớp học phần CS1 cùng trạng thái chiếm suất tại mốc chốt, trừ trường hợp chính sách cho phép và đã có ngoại lệ được duyệt.

Cần xét trạng thái **tại mốc chốt**, không chỉ trạng thái hiện tại. Một lần đăng ký bị hủy sau mốc chốt vẫn có thể thuộc báo cáo tại thời điểm trước đó.

## 6. Kiểm tra sai liên kết: tồn tại chưa đủ để đúng

### 6.1. Liên kết không tồn tại và liên kết sai ngữ nghĩa

Một mã lớp không có trong nguồn lớp là liên kết mồ côi. Nhưng mã lớp tồn tại mà thuộc kỳ khác cũng là lỗi.

| Quan hệ cần kiểm tra | Kiểm tra sự tồn tại | Kiểm tra nghiệp vụ bổ sung |
|---|---|---|
| Đăng ký → sinh viên | Sinh viên đích có tồn tại | Đúng cơ sở đào tạo, đúng hồ sơ và phạm vi chương trình |
| Đăng ký → lớp học phần | Lớp đích có tồn tại | Kỳ của lớp khớp kỳ đăng ký; học phần và đơn vị tổ chức đúng |
| Sinh viên → chương trình áp dụng | Phiên bản chương trình có tồn tại | Đúng khóa và khoảng hiệu lực, hoặc có quyết định chuyển hợp lệ |
| Lần thi → lần đăng ký | Đăng ký đích có tồn tại | Đúng sinh viên, học phần, lớp hoặc nhóm thi được cho phép |
| Điểm → lần thi | Lần thi có tồn tại | Đúng thành phần điểm, phiên bản, trạng thái xác nhận và quyết định sửa điểm |
| Khoản học phí → đối tượng tính phí | Đối tượng đích có tồn tại | Đúng người, kỳ và căn cứ phát sinh; không nối chỉ qua tên học phần |
| Công nhận tín chỉ → yêu cầu chương trình | Yêu cầu đích có tồn tại | Đúng chương trình áp dụng, quyết định còn hiệu lực, không bị thay thế |

Trong mô hình dữ liệu tập trung nhiều cơ sở đào tạo, chỉ nối bằng mã hiển thị như `SV001` hoặc `CS1` có thể nối sang trường khác. Phải dùng định danh toàn cục hoặc khóa có phạm vi cơ sở đào tạo đã được quy ước.

### 6.2. Dùng chương trình áp dụng cho từng khóa để kiểm chứng

Với sinh viên K25 của Sao Mai, không lấy CT-CNTT-K26-v2 chỉ vì đây là phiên bản mới nhất. Chuỗi kiểm chứng cần đi qua:

```mermaid
flowchart TD
    A["Chọn sinh viên và thời điểm nghiệp vụ"] --> B["Xác minh hồ sơ, khóa và cơ sở đào tạo"]
    B --> C["Chọn chương trình được áp dụng tại thời điểm đó"]
    C --> D{"Đủ căn cứ về phiên bản và phạm vi?"}
    D -->|Chưa đủ| E["Giữ chờ xác minh, không chọn bản thuận lợi"]
    E -->|Có căn cứ hợp lệ| C
    D -->|Đã đủ| F["Xác định học phần và yêu cầu của đúng chương trình"]
    F --> G["Chọn quy tắc tiên quyết hoặc tương đương có hiệu lực"]
    G --> H["Truy kết quả học hoặc quyết định công nhận đúng người"]
    H --> I{"Bằng chứng hợp lệ tại hạn xét đăng ký?"}
    I -->|Chưa rõ| J["Chặn kết luận đăng ký hợp lệ, giao học vụ xử lý"]
    J -->|Có kết luận được xác nhận| H
    I -->|Đã đủ| K["Ghi kết quả kiểm chứng và các căn cứ đã chọn"]
    K --> L["Tổng hợp cùng kiểm tra lịch, sức chứa và trạng thái"]
```

Các tình huống cần kiểm tra riêng:

- **Tiên quyết:** kết quả được dùng có thuộc đúng sinh viên, đã có hiệu lực tại hạn xét đăng ký và được chương trình đích chấp nhận không? Kết quả thi đạt sau hạn đó không tự động chứng minh đăng ký ban đầu hợp lệ.
- **Trùng lịch:** dùng các buổi học thực tế có hiệu lực, gồm tuần học, ngày học, khung giờ và thay đổi lịch được duyệt. Hai lớp cùng thứ và tiết nhưng học ở hai khoảng tuần không giao nhau không phải trùng lịch. Quan hệ thuộc chương trình không thay thế kiểm tra lịch thực tế.
- **Tranh suất cuối:** sau khi các giao dịch đăng ký đồng thời hoàn tất, tổng đăng ký chiếm suất phải khớp sức chứa đã phê duyệt. Hai yêu cầu “thành công” vào suất cuối là dấu hiệu bất nhất, không tự loại một sinh viên trong báo cáo để ép đủ chỉ tiêu.
- **Danh sách chờ:** tách yêu cầu chờ khỏi đăng ký được nhận vào lớp. Khi được chuyển vào lớp, phải truy được sự kiện chuyển và thời điểm hiệu lực; không đếm cả bản ghi chờ lẫn đăng ký xác nhận thành hai người.
- **Học lại:** giữ lần đăng ký mới và liên kết với lịch sử liên quan. Khi tính tín chỉ tích lũy, áp quy tắc chọn kết quả của đúng chương trình và quy chế, không cộng tín chỉ mỗi lần học.
- **Phúc khảo:** bản điểm mới phải thay đúng kết quả thuộc đúng lần thi; không tạo thêm một lần thi giả và không để cả hai phiên bản cùng được chọn là kết quả hiệu lực.
- **Công nhận tín chỉ:** kiểm tra ánh xạ sang yêu cầu của chương trình áp dụng. Có quyết định công nhận không có nghĩa được cộng vào mọi chương trình mà sinh viên theo học.

Báo cáo không tự giải quyết giao dịch tranh suất, phê duyệt ngoại lệ hoặc đổi chương trình. Nó phải phát hiện bất nhất và trả đúng đơn vị có thẩm quyền.

## 7. Kiểm tra phép nối để tránh nhân bản số liệu

Một đăng ký có thể có nhiều lần thi và nhiều khoản thu. Nối trực tiếp cả hai quan hệ một-nhiều rồi cộng tiền sẽ làm số liệu tăng dù từng bảng nguồn không trùng.

### Ví dụ độc lập về học phí và thi lại

Theo quy tắc giả lập của Sao Mai, R101 có một lần thi lại thuộc cùng đăng ký:

| Lần đăng ký | Số lần thi | Khoản phải thu duy nhất |
|---|---:|---:|
| R101 | 2 | 1.200.000 đồng |
| R102 | 1 | 1.200.000 đồng |

Nếu nối đăng ký với từng lần thi rồi cộng khoản phải thu, kết quả sẽ là:

```text
R101 × lần thi 1 → 1.200.000
R101 × lần thi 2 → 1.200.000
R102 × lần thi 1 → 1.200.000
Tổng sai         → 3.600.000 đồng
Tổng đúng       → 2.400.000 đồng
```

Hai lần thi của R101 là hợp lệ. Lỗi nằm ở độ hạt phép nối, không phải dữ liệu thi bị trùng. Không sửa bằng `SUM(DISTINCT amount)`: hai khoản phải thu hợp lệ đều có giá trị 1.200.000 đồng, cách này có thể chỉ còn 1.200.000 đồng.

Cách kiểm soát:

1. Tổng hợp khoản phải thu ở đúng khóa khoản thu hoặc lần đăng ký theo chỉ tiêu cần báo cáo.
2. Chọn một kết quả được phép dùng cho đăng ký nếu báo cáo cần kết quả cuối cùng; nếu là báo cáo lần thi thì giữ độ hạt lần thi.
3. Chỉ nối các tập đã đạt độ hạt phù hợp.
4. Đối chiếu tổng tiền và số khóa trước, sau phép nối.
5. Kiểm tra số bản ghi không nối được; không để phép nối trong làm chúng biến mất không có giải thích.

Nếu không có quy tắc chọn kết quả thi đã được cơ sở đào tạo xác nhận, không tự chọn điểm cao nhất, điểm gần nhất hoặc điểm khác rỗng.

## 8. Bộ quy tắc kiểm tra trước chốt

Mỗi quy tắc cần có điều kiện áp dụng, bằng chứng lỗi và hành động khi không đạt.

| Mã kiểm tra | Nội dung | Mức xử lý gợi ý trong tình huống Sao Mai | Đơn vị xác minh |
|---|---|---|---|
| DQ01 | Đăng ký xác nhận thiếu sinh viên, lớp hoặc cơ sở đào tạo | Chặn chốt chỉ tiêu chịu ảnh hưởng | Quản lý đào tạo/đơn vị sở hữu nguồn |
| DQ02 | Cùng mã và phiên bản xuất hiện lặp | Loại bản lặp khỏi tập báo cáo theo quy tắc đã duyệt, lưu đối chiếu | Vận hành dữ liệu |
| DQ03 | Hai đăng ký khác mã cùng chiếm suất trái quy chế | Chặn chỉ tiêu quy mô lớp, xác minh giao dịch gốc | Quản lý đăng ký |
| DQ04 | Kỳ đăng ký khác kỳ lớp | Chặn chỉ tiêu liên quan | Quản lý đào tạo |
| DQ05 | Chương trình áp dụng không khớp hồ sơ hiệu lực | Chặn kết luận tiên quyết, tiến độ và tốt nghiệp | Quản lý chương trình/học vụ |
| DQ06 | Thiếu bằng chứng đủ tiên quyết | Chặn kết luận “đăng ký hợp lệ”, không tự kết luận sinh viên không đạt | Học vụ |
| DQ07 | Xác nhận vượt sức chứa hoặc chờ bị tính chiếm suất | Chặn quy mô lớp và danh sách được nhận | Quản lý đăng ký |
| DQ08 | Buổi học bắt buộc trùng mà không có ngoại lệ hợp lệ | Xác minh trạng thái đăng ký/lịch theo chính sách | Xếp lịch và học vụ |
| DQ09 | Hai bản điểm cùng hiệu lực hoặc phúc khảo chưa phản ánh | Chặn kết quả học tập chịu ảnh hưởng | Khảo thí/quản lý điểm |
| DQ10 | Công nhận tín chỉ nối sai chương trình hoặc đếm hai lần | Chặn tiến độ/xét tốt nghiệp chịu ảnh hưởng | Đơn vị công nhận tín chỉ |
| DQ11 | Tổng tiền tăng sau nối với thi hoặc lớp | Chặn chỉ tiêu tài chính | Bộ phận học phí và vận hành dữ liệu |
| DQ12 | Nguồn chưa đầy đủ đến mốc chốt | Không chốt như báo cáo đầy đủ | Chủ nguồn và chủ báo cáo |

Mức xử lý phải được chủ báo cáo phê duyệt. Không đặt một ngưỡng chung như “dưới 1% lỗi thì chốt được” cho mọi chỉ tiêu. Một liên kết điểm sai có thể ảnh hưởng trực tiếp một quyết định tốt nghiệp, dù tỷ lệ lỗi rất nhỏ.

“Chặn chỉ tiêu chịu ảnh hưởng” không đồng nghĩa luôn chặn mọi báo cáo. Có thể chốt một chỉ tiêu độc lập nếu chứng minh được phạm vi không bị ảnh hưởng và cơ sở đào tạo cho phép chốt theo phần. Phải ghi rõ phạm vi đã chốt, chưa chốt và điều kiện sử dụng.

## 9. Quy trình xử lý một lần chốt

### Bước 1: Khóa phạm vi và tạo tập chụp số liệu

Ghi nhận kỳ, cơ sở đào tạo, mốc chốt, phiên bản chương trình và quy chế áp dụng. Tạo mã lần chạy; lưu mốc đồng bộ của từng nguồn. Tập chụp phải giữ đủ lịch sử để xác định trạng thái tại mốc chốt.

Không dùng “dữ liệu hiện tại” để tái tạo báo cáo quá khứ nếu lịch sử thay đổi không còn được lưu.

### Bước 2: Kiểm tra nguồn trước khi tổng hợp

Kiểm tra trường bắt buộc, khóa nhận diện, bản trùng, đối tượng mồ côi và tính đầy đủ theo nhóm. Giữ cả các dòng lỗi trong tập kiểm tra có phân loại, không âm thầm bỏ bằng bộ lọc.

### Bước 3: Kiểm tra quan hệ và điều kiện học vụ

Kiểm tra sinh viên, khóa, chương trình áp dụng, kỳ, lớp, đăng ký, lịch, lần thi và quyết định. Với mỗi ngoại lệ, truy về bằng chứng của đúng sinh viên và đúng thời điểm hiệu lực.

### Bước 4: Kiểm tra đầu ra sau nối và tổng hợp

So sánh số khóa duy nhất, số dòng, tổng tín chỉ, tổng tiền và nhóm trạng thái trước, sau xử lý. Kiểm tra cả tử số lẫn mẫu số của tỷ lệ đạt hoặc hoàn thành. Nếu chỉ bỏ sinh viên thiếu điểm khỏi mẫu số, tỷ lệ đạt có thể tăng giả tạo.

### Bước 5: Phân công và xử lý lỗi

Mỗi lỗi có mã, đối tượng bị ảnh hưởng, giá trị nguồn, giá trị kỳ vọng, mức ảnh hưởng, đơn vị xử lý và hạn xác nhận. Người quản lý báo cáo không tự sửa điểm hay chuyển đăng ký nếu không có thẩm quyền.

Ưu tiên sửa tại nguồn và trích xuất lại. Nếu buộc dùng điều chỉnh báo cáo đã được duyệt, lưu riêng căn cứ và phạm vi điều chỉnh; không ghi đè nguồn hoặc làm mất bản ban đầu.

### Bước 6: Chạy lại và chốt

Sau xử lý, chạy lại toàn bộ nhóm kiểm tra liên quan, không chỉ kiểm tra đúng dòng đã sửa. Một thay đổi chương trình có thể làm đổi điều kiện tiên quyết, tín chỉ tích lũy và danh sách dự kiến tốt nghiệp.

Lưu bộ bằng chứng gồm tập chụp nguồn, phiên bản quy tắc, danh sách lỗi và kết quả xử lý, bảng đối chiếu, người phê duyệt và mã phiên bản báo cáo. Phân quyền truy cập vì các bằng chứng chứa thông tin học tập và tài chính cá nhân.

## 10. Sản phẩm mẫu: tập đăng ký chưa thể chốt

### 10.1. Dữ kiện

Tại Sao Mai, tập kiểm tra dưới đây là **mẫu gồm 9 dòng**, không phải toàn bộ quy mô lớp. CS1 thuộc kỳ 2026-1 và tổ chức HP101; CS2 thuộc kỳ 2025-2. Các dòng đánh dấu XAC_NHAN đều dự kiến thuộc chỉ tiêu “số lần đăng ký đã xác nhận hợp lệ của kỳ 2026-1”.

| Dòng | Mã đăng ký | Sinh viên | Trạng thái tại mốc chốt | Lớp | Dữ kiện kiểm tra |
|---:|---|---|---|---|---|
| 1 | R01 | SV01 | XAC_NHAN | CS1 | SM, K26, chương trình v2; đủ bằng chứng tiên quyết và các liên kết khác |
| 2 | R01 | SV01 | XAC_NHAN | CS1 | Bản lặp hoàn toàn cùng mã, phiên bản và nội dung với dòng 1 |
| 3 | R02 | SV02 | XAC_NHAN | CS1 | SM, K26, chương trình v2; chưa tìm thấy kết quả HP001 hoặc quyết định tương đương |
| 4 | R03 | SV03 | DANH_SACH_CHO | CS1 | SM, K26; chưa có điểm và chưa có lần thi |
| 5 | R04 | SV04 | DA_HUY | CS1 | SM, K26; hủy có hiệu lực trước mốc chốt; chưa có điểm |
| 6 | R05 | SV05 | XAC_NHAN | CS2 | SM; đăng ký ghi kỳ 2026-1 nhưng CS2 thuộc 2025-2 |
| 7 | R06 | SV06 | XAC_NHAN | CS1 | SM; hồ sơ K25 áp dụng v1 nhưng dữ liệu xét điều kiện dùng v2; không có quyết định chuyển |
| 8 | R07 | SV07 | XAC_NHAN | CS1 | SM, K26, v2; điểm nguồn trích xuất là 6,0; quyết định phúc khảo thành 7,0 có hiệu lực lúc 16:20 ngày chốt nhưng chưa được trích xuất |
| 9 | R08 | SV08 | XAC_NHAN | CS1 | Thiếu mã cơ sở đào tạo, không có ánh xạ định danh đủ tin cậy để suy ra |

Ngoài dữ kiện đã nêu, không có lỗi nào khác trong mẫu. Các sinh viên mang K26 dùng v2 như quy định ở mục 3. Không dùng những thông tin chưa có để tự phê duyệt tiên quyết, tự chuyển kỳ hoặc gán cơ sở đào tạo.

Yêu cầu:

1. Phân loại lỗi thiếu, trùng và sai liên kết; xác định trường rỗng nào không phải lỗi.
2. Đối chiếu số dòng với số lần đăng ký duy nhất và số ứng viên của chỉ tiêu.
3. Nêu chỉ tiêu bị chặn bởi từng lỗi.
4. Giải thích vì sao không thể lọc hết dòng lỗi rồi công bố phần còn lại như báo cáo đầy đủ.
5. Xác định việc phải làm trước khi chốt báo cáo kết quả học tập của R07.

### 10.2. Tự đối chiếu

<details>
<summary>Xem phân tích mẫu chín dòng Sao Mai</summary>

**Số lượng kiểm soát:**

- Nguồn có 9 dòng, 8 mã lần đăng ký duy nhất.
- Loại một bản lặp R01 khỏi tập tính theo quy tắc đã được duyệt còn 8 lần đăng ký.
- Có 6 lần đăng ký mang trạng thái XAC_NHAN: R01, R02, R05, R06, R07, R08.
- Một lần nằm trong danh sách chờ và một lần đã hủy không thuộc chỉ tiêu quy mô lớp đã xác nhận tại mốc chốt.
- Đối chiếu ở mức mã duy nhất: **8 = 6 ứng viên xác nhận + 1 chờ + 1 đã hủy**.

Sáu ứng viên chưa phải sáu đăng ký hợp lệ đã được xác nhận chất lượng. Cần xử lý R02, R05, R06 và R08 trước khi chốt chỉ tiêu đăng ký hợp lệ. R07 còn chặn chỉ tiêu kết quả học tập, nhưng lỗi phiên bản điểm tự nó không làm đăng ký R07 mất hiệu lực. Phân biệt hai phạm vi ảnh hưởng này để không chặn hoặc loại dữ liệu quá mức.

| Đối tượng | Kết luận | Cách xử lý đúng |
|---|---|---|
| R01 | Trùng vật lý trong tệp | Tính một lần, lưu dấu vết dòng lặp; không xóa đăng ký gốc |
| R02 | Thiếu bằng chứng tiên quyết, chưa đủ căn cứ kết luận đăng ký hợp lệ | Truy nguồn điểm/công nhận và đối chiếu chương trình v2 tại hạn xét; không tự coi là trượt HP001 |
| R03 | Điểm và lần thi chưa có là phù hợp trạng thái chờ | Không tính chiếm suất; chưa yêu cầu tạo điểm |
| R04 | Điểm rỗng không phải lỗi của chỉ tiêu đăng ký đã xác nhận | Loại theo trạng thái hủy hiệu lực trước mốc chốt, không đổi điểm thành 0 |
| R05 | Lớp tồn tại nhưng sai liên kết kỳ | Đơn vị nguồn xác minh lớp hoặc kỳ đúng; không lấy kỳ từ tên báo cáo để ghi đè |
| R06 | Sai phiên bản chương trình dùng xét điều kiện | Khôi phục căn cứ chương trình v1 hoặc xác minh quyết định chuyển nếu thực sự tồn tại; chạy lại điều kiện |
| R07 | Tập trích xuất thiếu cập nhật đã có hiệu lực trước mốc chốt | Đồng bộ quyết định và phiên bản điểm, xác minh liên kết đúng lần thi rồi tái lập chỉ tiêu kết quả |
| R08 | Thiếu trường phân vùng định danh bắt buộc | Xác minh cơ sở đào tạo từ nguồn có thẩm quyền trước khi nối; không gán SM vì các dòng khác thuộc SM |

Nếu âm thầm bỏ R02, R05, R06 và R08, báo cáo sẽ giảm số đăng ký mà không biết thực tế chúng là đăng ký đúng cần sửa dữ liệu hay giao dịch cần hủy. Số còn lại chỉ là phần đã kiểm tra đạt, không phải tổng hợp đầy đủ của kỳ.

Với R07, không gõ 7,0 trực tiếp vào bảng tổng hợp rồi coi là xong. Phải có quyết định và phiên bản điểm đã xác nhận, đúng sinh viên, đúng lần thi, đúng thời điểm hiệu lực. Bản 6,0 được giữ trong lịch sử; tại tập chụp điều chỉnh chỉ một phiên bản được chọn cho chỉ tiêu. Nếu báo cáo cũ đã phát hành, xử lý theo cơ chế bản điều chỉnh được phê duyệt.

</details>

### 10.3. Phiếu kiểm soát đầu ra và quyết định sử dụng

Để đi từ tiếp nhận mẫu đến đầu ra có thể bàn giao, lập phiếu **SM-DQ-011-v1** cho tập chụp **SNAP-SM-011** tại mốc chốt ở mục 3. Đây là phiếu chất lượng của đúng chín dòng đã cho, không phải báo cáo đầy đủ toàn trường hoặc quyết định hủy đăng ký. Các mã phiếu và tập chụp là định danh minh họa bổ sung; không tự đặt ra kết quả xác minh chưa có.

| Thành phần phiếu | Kết quả và điều kiện sử dụng |
|---|---|
| Phạm vi | SM; kỳ 2026-1; mốc 15/01/2027 17:00 UTC+07:00; SM-QCHV-2026.2; K26/v2 và K25/v1 theo hồ sơ |
| Kiểm soát nhập | Nhận 9 dòng; nhận diện 8 mã đăng ký; bản lặp vật lý R01 chỉ tham gia tập tính một lần, dòng nguồn vẫn được lưu |
| Phân loại trạng thái | 6 ứng viên xác nhận + 1 chờ R03 + 1 hủy R04 = 8 đăng ký duy nhất |
| Cổng chỉ tiêu đăng ký hợp lệ | Trong 6 ứng viên, R01 và R07 đã đủ kiểm chứng đăng ký theo dữ kiện; R02, R05, R06, R08 còn chờ xử lý. Chưa được công bố số 2 hoặc số 6 như tổng đăng ký hợp lệ đầy đủ |
| Cổng chỉ tiêu kết quả học tập | R07 đang có lỗi nguồn trích xuất chưa phản ánh phúc khảo có hiệu lực; chưa chốt kết quả R07 bằng 6,0, cũng không gõ tay 7,0 thay xác nhận nguồn |
| Cổng dữ liệu lớp và tài chính | Mẫu không đủ để kết luận sức chứa toàn lớp, tổng tiền hoặc kết quả của mọi người học; không lan kết luận từ mẫu sang các chỉ tiêu này |
| Việc được xử lý ngay | Chọn duy nhất bản R01 theo quy tắc đã duyệt; ghi R03/R04 ngoài chỉ tiêu xác nhận theo trạng thái, không tạo điểm 0 cho ô trống |
| Việc cần chủ nguồn xác nhận | Học vụ: căn cứ tiên quyết R02, chương trình R06; quản lý đào tạo: kỳ/lớp R05, định danh cơ sở R08; khảo thí/quản lý điểm: quyết định và phiên bản điểm R07 |
| Đối soát không mất đối tượng | 8 = 2 ứng viên đã kiểm chứng đăng ký + 4 ứng viên chưa xác minh + 1 chờ + 1 hủy; các nhóm chỉ phục vụ đúng phạm vi phiếu này |
| Quyết định sử dụng | Giữ trạng thái chưa đủ căn cứ để đề nghị chốt chỉ tiêu đăng ký hợp lệ đầy đủ; kết quả học tập chịu ảnh hưởng cũng chưa chốt. Bàn giao danh sách lỗi và chủ xử lý, không chỉ một tổng số |
| Điều kiện mở lại cổng | Có kết luận nguồn đủ thẩm quyền cho từng vấn đề, trích xuất tập mới, chạy lại nhóm kiểm tra liên quan, đối chiếu mọi thay đổi và phê duyệt đúng bản kết quả |
| Dấu vết cần giữ | SNAP-SM-011, phiên bản quy tắc, dòng lặp, danh sách lỗi/đối tượng, kết luận của chủ nguồn, bản chạy lại và người phê duyệt; truy cập theo nhiệm vụ |

**Ba lựa chọn thiết kế và lý do:**

1. **Tách trạng thái giao dịch khỏi kết quả kiểm chứng chất lượng.** R02 vẫn là ứng viên XAC_NHAN ở nguồn nhưng chưa có đủ bằng chứng tiên quyết; điều này không cho phép báo cáo tự hủy đăng ký hoặc tự cho tiên quyết đạt.
2. **Chặn theo chỉ tiêu, không theo một cờ lỗi chung cho cả hồ sơ.** R07 có lỗi kết quả học tập nhưng đăng ký được xác nhận hợp lệ theo dữ kiện. Nhờ tách cổng, lỗi điểm không tự làm giảm quy mô đăng ký, và đăng ký hợp lệ cũng không cho phép dùng điểm lỗi.
3. **Đối soát tập đối tượng cùng phiên bản thay vì chỉ đếm lỗi.** Một đăng ký có thể mang nhiều lỗi; giữ tập tám mã và phân loại không giao nhau giúp phát hiện mất người do bộ lọc, đồng thời truy được dữ kiện làm thay đổi lần chốt.

**Hai nhánh ngoại lệ.** Nếu sau kiểm tra mới phát hiện hai dòng R01 cùng mã/phiên bản nhưng khác lớp, không còn được áp dụng kết luận “bản lặp hoàn toàn”: mở lỗi xung đột, giữ hai chứng cứ và yêu cầu nguồn xác nhận. Nếu chỉ tiêu độc lập khác muốn được chốt trước, chủ báo cáo phải chứng minh dữ liệu và phép tổng hợp của chỉ tiêu đó không chịu các lỗi đang mở, đồng thời phê duyệt rõ phạm vi; phiếu này không tự cấp quyền công bố toàn bộ mẫu là đầy đủ. Khi bản trước đã phát hành, kết quả chạy lại phải đi theo cơ chế điều chỉnh, không âm thầm thay tập chụp cũ.

## 11. Các phép đối chiếu cần giữ đến lúc phê duyệt

### 11.1. Đối chiếu số lượng theo cùng một độ hạt

Có thể dùng công thức sau khi các nhóm phân loại loại trừ lẫn nhau và bao phủ toàn bộ tập:

```text
Số đăng ký duy nhất trong phạm vi
= Đăng ký được đưa vào chỉ tiêu
+ Đăng ký bị loại theo trạng thái/phạm vi
+ Đăng ký còn treo vì chưa xác minh
```

Một đăng ký có thể vi phạm nhiều quy tắc, nên **tổng số lỗi không bằng tổng số đăng ký lỗi**. Ví dụ một đăng ký vừa thiếu chương trình vừa nối sai lớp chỉ là một đối tượng cần xác minh nhưng có hai lỗi. Cần báo cáo cả số lỗi và số đối tượng bị ảnh hưởng.

### 11.2. Đối chiếu tín chỉ và kết quả

- Tách số tín chỉ đăng ký học trong kỳ khỏi số tín chỉ đã đạt và số tín chỉ được công nhận.
- Không cộng lại tín chỉ cho học phần học lại nếu chỉ tiêu là tích lũy để đáp ứng chương trình.
- Không cộng tín chỉ công nhận vào số tín chỉ trường đã tổ chức giảng dạy.
- Không tính cả điểm gốc và điểm sau phúc khảo thành hai kết quả học phần.
- Kiểm tra những người không đủ dữ liệu được đặt ở đâu trong mẫu số và phụ lục, thay vì loại không dấu vết.
- Đối chiếu danh sách bị thay đổi trạng thái đủ điều kiện tốt nghiệp trước và sau khi sửa liên kết chương trình hoặc công nhận tín chỉ.

### 11.3. Đối chiếu lớp, lịch và sức chứa

Đối chiếu trên toàn bộ dữ liệu lớp, không từ một mẫu nhỏ như mục 10:

- Sức chứa đã duyệt so với đăng ký thực sự chiếm suất.
- Số chờ, số được chuyển từ chờ và số xác nhận sau chuyển.
- Danh sách có trùng buổi học bắt buộc sau mọi thay đổi lịch có hiệu lực.
- Lớp hủy, chuyển lớp và các đăng ký được chuyển đi/chuyển đến.
- Số giao dịch đã xác nhận ở nguồn so với số vào báo cáo sau đồng bộ.

Ví dụ độc lập: lớp sức chứa 30 có 30 đăng ký xác nhận và 1 yêu cầu chờ là phù hợp SM-R02/03. Nếu có 31 đăng ký xác nhận cùng hiệu lực mà không có phê duyệt tăng sức chứa, đó là lỗi cần giải quyết tại quy trình đăng ký, không phải sai số làm tròn.

## Checklist nghiệm thu / rà soát

Báo cáo chỉ nên được đề nghị chốt khi có đủ bằng chứng cho các điểm sau:

- [ ] Phạm vi, đơn vị đếm, tử số, mẫu số và mốc chốt đã được xác nhận.
- [ ] Đã xác định đúng cơ sở đào tạo, khóa và chương trình áp dụng của đối tượng.
- [ ] Bộ quy tắc có mã phiên bản và căn cứ học vụ phù hợp.
- [ ] Các nguồn cần thiết đã đầy đủ đến mốc chốt, gồm thay đổi đến muộn được xác định phải tính.
- [ ] Dữ liệu thiếu đã được phân biệt với chưa đến hạn và không áp dụng.
- [ ] Trùng vật lý, xung đột phiên bản và trùng nghiệp vụ được xử lý riêng.
- [ ] Không còn liên kết sai chưa xử lý trong phạm vi chỉ tiêu đề nghị chốt.
- [ ] Đã kiểm tra tiên quyết, lịch, sức chứa, chờ, học lại, phúc khảo và công nhận theo phạm vi liên quan.
- [ ] Không còn phép nối gây tăng số người, đăng ký, tín chỉ hoặc tiền.
- [ ] Các đối chiếu tổng và chi tiết khớp; mọi chênh lệch có giải thích và người xác nhận.
- [ ] Ngoại lệ được duyệt có phạm vi, căn cứ và tác động; không dùng ngoại lệ để che dữ liệu chưa rõ.
- [ ] Tập chụp, lịch sử xử lý và phê duyệt đủ để tái lập báo cáo.
- [ ] Đã quy định cách xử lý nếu phát hiện lỗi sau phát hành, không ghi đè bản đã chốt không dấu vết.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Coi khóa ngoại tồn tại là đã liên kết đúng | Lớp đích có thể thuộc kỳ khác, hoặc chương trình thuộc khóa khác; chỉ tiêu vẫn cộng được nhưng sai người/phạm vi | Kiểm đồng thời định danh, cơ sở, kỳ, chương trình và hiệu lực; mở lỗi ngữ nghĩa dù đối tượng đích tồn tại |
| Cho rằng mã khác nhau thì không trùng nghiệp vụ | Hai đăng ký cùng chiếm một suất trái quy chế vẫn qua kiểm tra khóa chính | Kiểm theo người, lớp và khoảng hiệu lực của trạng thái chiếm suất; giữ hai giao dịch để chủ nguồn xử lý |
| Cứ lấy bản nhập mới nhất | Bản mới có thể chưa duyệt, hiệu lực sau chốt hoặc xung đột với bản cùng phiên bản | Chọn theo trạng thái xác nhận, thời gian hiệu lực và quan hệ thay thế đã được duyệt; giữ riêng thời gian ghi nhận |
| Bỏ hồ sơ thiếu khỏi mẫu số rồi công bố báo cáo đầy đủ | Quy mô bị giảm và tỷ lệ có thể tăng giả; mất dấu nhóm người cần xử lý | Giữ tập đối tượng, phân loại được tính / loại hợp lệ / chờ xác minh và công bố phạm vi chưa đầy đủ |
| Gán điểm trống thành 0 hoặc coi mọi tín chỉ đã học là tích lũy | Trộn thiếu dữ liệu với kết quả không đạt; học lại hoặc công nhận có thể cộng sai hai lần | Kiểm bắt buộc theo trạng thái; dùng đúng nguồn kết quả và quy tắc chọn tín chỉ của chương trình áp dụng |
| Chỉ sửa bảng tổng hoặc dùng DISTINCT để làm bảng đẹp | Nguồn/liên kết vẫn sai, lần chạy sau tái phát; hai sự kiện hợp lệ có thể bị xóa | Sửa tại chủ nguồn hoặc dùng điều chỉnh được duyệt có dấu vết; đối chiếu khóa, số dòng và tổng trước/sau |
| Nối mọi lần thi với mọi khoản thu rồi cộng, hoặc SUM(DISTINCT amount) | Quan hệ một-nhiều nhân tiền, còn DISTINCT theo giá trị làm mất các khoản bằng tiền nhưng khác định danh | Chốt độ hạt, tổng hợp theo khóa khoản thu và khóa chỉ tiêu trước nối; giữ mọi khoản hợp lệ và kiểm tổng ở đúng nguồn |

## Bài thực hành

Bốn bài là bốn bộ dữ liệu **độc lập**, áp dụng SM-QCHV-2026.2 và các quy tắc Sao Mai đã nêu nếu không có giả định riêng. Mọi thay đổi trong một bài không được cộng vào mẫu R01–R08 ở mục 10.

### Bài 1. Ô rỗng hợp lệ và một ứng viên chưa xác minh

Chỉ tiêu đếm đăng ký xác nhận hợp lệ của SM tại mốc chốt, không đếm điểm. Tệp A có năm dòng:

| Dòng | Mã | Trạng thái | Dữ kiện |
|---:|---|---|---|
| 1 | A11 | XAC_NHAN | Đủ mọi căn cứ; chưa đến hạn chấm điểm |
| 2 | A11 | XAC_NHAN | Lặp hoàn toàn cùng phiên bản với dòng 1 |
| 3 | A12 | DANH_SACH_CHO | Không có điểm và không có lần thi |
| 4 | A13 | XAC_NHAN | Thiếu cơ sở đào tạo, chưa có ánh xạ định danh đáng tin cậy |
| 5 | A14 | DA_HUY | Hủy có hiệu lực trước chốt; không có điểm |

Ngoài dữ kiện trên không có lỗi khác; mã trạng thái được nguồn xác nhận. Hãy lập đối chiếu số dòng, mã duy nhất, ứng viên xác nhận, phần đã kiểm chứng và phần còn treo. Phân loại ô trống nào không phải lỗi của chỉ tiêu, nêu cổng chốt và cách xử lý A13 mà không gán SM theo các dòng lân cận.

### Bài 2. Hai khoản tiền bằng nhau không phải cùng một khoản

Bộ B có hai đăng ký hợp lệ B01 và B02. B01 có hai lần thi hợp lệ, B02 có một lần thi. Mỗi đăng ký có đúng một khoản phải thu 750.000 đồng, với định danh khoản lần lượt F-B01 và F-B02. Chỉ tiêu tài chính cộng khoản phải thu; chỉ tiêu thi đếm lần thi. Không có thanh toán, miễn giảm hoặc điều chỉnh.

Hãy tính tổng tiền sai nếu nối trực tiếp theo lần thi rồi cộng, tổng tiền đúng và số lần thi đúng. Giải thích vì sao SUM(DISTINCT amount) cũng sai. Đề xuất ít nhất ba phép đối chiếu phát hiện mất hoặc nhân khoản thu mà không xóa lần thi hợp lệ.

### Bài 3. Tồn tại đối tượng nhưng sai ngữ cảnh hoặc sai thời điểm

Mốc chốt của bộ C là 17:00 ngày D. Bốn hồ sơ độc lập có dữ kiện sau; mọi liên kết/điều kiện khác đều được xác minh đạt:

| Hồ sơ | Dữ kiện cần kiểm tra |
|---|---|
| C01 | Đăng ký ghi kỳ 2026-1 nhưng nối tới lớp tồn tại thuộc 2025-2 |
| C02 | Hồ sơ K25 được duyệt áp dụng v1, nhưng bộ xét tiên quyết dùng v2; không có quyết định chuyển |
| C03 | Đăng ký hợp lệ; bản điểm đã trích là 6,0. Phúc khảo cuối 7,0 có hiệu lực 16:20 nhưng lần trích lúc 16:10 chưa có |
| C04 | Đăng ký hợp lệ; điểm 5,0 đã xác nhận có hiệu lực trước chốt. Điểm mới 8,0 chỉ có hiệu lực từ 17:30, không có quyết định hồi tố; lịch sử đủ để tái dựng bản tại 17:00 |

Lập bảng lỗi hoặc kết luận cho từng hồ sơ, chỉ tiêu bị ảnh hưởng, việc chủ nguồn phải làm và dữ liệu có thể dùng ở mốc chốt. Không sửa kỳ hay ngày hiệu lực để làm bốn hồ sơ cùng đạt; không suy lỗi điểm làm mất hiệu lực đăng ký C03.

### Bài 4. Thiết kế cổng chốt và bản chạy lại không mất đối tượng

Bộ D chỉ báo cáo đăng ký của SM trong kỳ 2026-1. SNAP-D1 nhận 12 dòng chứa 10 mã duy nhất; hai dòng thừa là bản lặp hoàn toàn đã được quy tắc cho phép loại khỏi tập tính. Mười mã có 8 ứng viên XAC_NHAN, 1 chờ và 1 hủy. Trong tám ứng viên có sáu đã đủ kiểm chứng, D07 thiếu định danh cơ sở, D08 chưa có chứng cứ tiên quyết; hai ứng viên chưa rõ đều được giữ để xác minh. Một bản tổng hợp đề xuất số 6 như tổng đầy đủ của SM.

Chủ nguồn sau đó xác nhận trong SNAP-D2: D07 thực sự thuộc cơ sở khác, không thuộc phạm vi SM; D08 có quyết định hủy hợp lệ **hiệu lực trước mốc chốt**, không còn thuộc nhóm xác nhận tại mốc đó. Đơn vị có thẩm quyền cho tiếp nhận hai căn cứ đến muộn qua lần chạy lại; chín đối tượng còn lại trong SM và các dữ kiện khác không thay đổi, không còn vấn đề chất lượng mở.

Yêu cầu: thiết kế phiếu quyết định cho D1 và D2, đối soát từ 12 dòng đến số được tính, số loại theo phạm vi/trạng thái và số còn treo. Viết ít nhất bốn tiêu chí Given–When–Then về cổng chốt ban đầu, bản chạy lại, chống dùng nhầm D1 và phê duyệt theo phiên bản; nêu dấu vết và quyền truy cập bằng chứng cần giữ. Không sửa nguồn để ép đạt và không coi bản D2 tính đúng là đã được phê duyệt báo cáo.

<details>
<summary>Đáp án gợi ý Bài thực hành</summary>

1. **Bài 1:** Năm dòng là bốn mã duy nhất; A11 tính một lần ở tập kiểm tra. Hai ứng viên xác nhận là A11 và A13; mới A11 đủ kiểm chứng, A13 còn treo. Đối chiếu 4 = 1 đã kiểm chứng + 1 chờ xác minh + 1 danh sách chờ + 1 đã hủy. Điểm A11 chưa đến hạn, điểm/lần thi A12 chưa phát sinh và điểm A14 trống đều không tự là lỗi của chỉ tiêu đăng ký. Cổng báo cáo đầy đủ vẫn chặn vì chưa biết A13 thuộc cơ sở nào; giao chủ nguồn xác minh, giữ bằng chứng và định danh gốc. Số 1 chỉ là phần đã kiểm chứng, không phải tổng đầy đủ được phép công bố.
2. **Bài 2:** Nối thành ba dòng thi sẽ cộng sai 3 × 750.000 = 2.250.000 đồng; tổng đúng là hai khoản F-B01/F-B02, 1.500.000 đồng; số lần thi đúng là 3. SUM(DISTINCT amount) chỉ giữ một giá trị 750.000 nên mất một khoản hợp lệ. Đối chiếu (a) hai khóa khoản thu trước/sau nối, mỗi khoản chỉ tham gia tổng một lần; (b) tổng nguồn 1.500.000 bằng tổng đầu ra ở độ hạt tài chính; (c) ba khóa lần thi vẫn được bảo toàn cho chỉ tiêu thi; có thể kiểm thêm số đăng ký không nối được bằng 0 theo bộ này. Tổng hợp khoản thu theo định danh trước nối hoặc tách hai chỉ tiêu, không xóa lần thi thứ hai của B01.
3. **Bài 3:** C01 sai liên kết kỳ dù lớp tồn tại: chặn chỉ tiêu đăng ký liên quan, yêu cầu quản lý nguồn xác nhận quan hệ đúng, không tự chép 2026-1 vào lớp. C02 sai phiên bản chương trình: học vụ đối chiếu v1 và chạy lại điều kiện, không chọn v2 vì mới hơn. C03 thiếu sự kiện/phiên bản đã hiệu lực trước chốt: chặn kết quả học tập liên quan, đồng bộ quyết định và bản điểm đúng lần thi; sau xác nhận dùng 7,0 cho lần chốt đó, giữ 6,0 trong lịch sử. Riêng đăng ký C03 không bị loại chỉ vì lỗi điểm. C04 không sai khi báo cáo tại 17:00 dùng điểm 5,0 theo lịch sử được xác nhận; bản 8,0 hiệu lực 17:30 không thay quá khứ vì không hồi tố. Ngày dữ liệu đến không tự thay ngày có hiệu lực.
4. **Bài 4:** D1: 12 dòng − 2 dòng lặp = 10 mã; 10 = 6 đã kiểm chứng + 2 còn treo + 1 chờ + 1 hủy, nên chưa chốt số 6 như tổng đầy đủ. D2 vẫn giải trình đủ 10 mã ban đầu: 1 ngoài SM + 6 đăng ký hợp lệ SM + 1 chờ SM + 2 hủy SM; 10 = 1 + 6 + 1 + 2 và phần SM là 9 = 6 + 1 + 2. Không còn treo theo giả định, số được tính là 6; con số bằng D1 nhưng căn cứ và mức đầy đủ khác.
   - **Given** D1 còn D07/D08 chưa rõ, **When** đề nghị chốt báo cáo đầy đủ, **Then** chặn cổng và giữ hai hồ sơ cùng chủ xử lý, không lọc biến mất.
   - **Given** căn cứ D2 được tiếp nhận đúng thẩm quyền, **When** trích xuất và chạy lại, **Then** đối soát đủ 10 mã, 1 ngoài phạm vi, 3 ngoài chỉ tiêu theo trạng thái trong SM, 6 hợp lệ và 0 treo.
   - **Given** D2 thay thế đề nghị tính của D1, **When** mở lại tệp xuất D1, **Then** tệp vẫn còn để giải trình nhưng không được dùng làm bản hiện hành trình duyệt; mọi đầu ra tham chiếu rõ phiên bản.
   - **Given** D2 đã qua kiểm tra chất lượng, **When** duyệt báo cáo, **Then** kiểm nguồn và quy tắc còn đúng bản đã kiểm tra rồi phê duyệt D2; không kế thừa một dấu duyệt của D1.
   Giữ cả hai tập chụp, dòng lặp, căn cứ xác minh cơ sở/hủy và hiệu lực, chấp thuận tiếp nhận muộn, bản quy tắc, đối soát và người xử lý. Người đọc báo cáo tổng chỉ cần kết quả/phạm vi; hồ sơ học vụ chi tiết cấp cho người có nhiệm vụ, không phát tán chứng cứ cá nhân trong tệp công khai.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao trường không rỗng 100% chưa chứng minh báo cáo đủ người học?
2. Khác nhau giữa bản lặp vật lý và hai mã đăng ký cùng chiếm một suất là gì?
3. Vì sao lớp đích tồn tại nhưng liên kết đăng ký tới lớp vẫn có thể sai?
4. Vì sao phải tách ngày hiệu lực và ngày ghi nhận khi xử lý phúc khảo?
5. Tổng số lỗi và tổng số đối tượng lỗi có nhất thiết bằng nhau không? Vì sao?
6. Khi một chỉ tiêu bị chặn, muốn chốt phần báo cáo khác cần chứng minh điều gì?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra</summary>

1. Kiểm tra ô chỉ áp dụng cho các dòng đã nhận; cả lớp hoặc nhóm nguồn có thể bị thiếu do bộ lọc hoặc đồng bộ. Phải đối chiếu phạm vi và tổng kiểm soát với chủ nguồn, không chỉ tỷ lệ hoàn chỉnh của tệp.
2. Bản lặp cùng mã/phiên bản/nội dung chỉ lặp biểu diễn; có thể chọn một bản cho tập tính theo quy tắc. Hai mã cùng chiếm suất là hai giao dịch thật cần chủ đăng ký xác minh theo quy chế; xóa một dòng trong báo cáo không giải quyết xung đột nghiệp vụ.
3. Sự tồn tại không kiểm được đúng kỳ, người, cơ sở hoặc chương trình. Liên kết đúng kỹ thuật vẫn có thể nối tới lớp kỳ trước và làm sai phạm vi thống kê.
4. Ngày hiệu lực xác định kết quả có thuộc mốc chốt không; ngày ghi nhận giải thích dữ liệu được nhận lúc nào. Tách hai mốc mới xử lý đúng nguồn có hiệu lực sớm nhưng đồng bộ muộn mà không lấy thành tích sau chốt thay quá khứ.
5. Không. Một đăng ký có thể thiếu chương trình và sai lớp, tạo hai lỗi trên cùng một đối tượng. Cần đếm từng loại lỗi và tập đối tượng duy nhất, tránh cộng số lỗi như số người cần xử lý.
6. Chứng minh chỉ tiêu còn lại không phụ thuộc nguồn, liên kết hay phép tổng hợp bị lỗi; có chủ báo cáo phê duyệt quyền chốt theo phần. Ghi rõ phần chưa chốt và giới hạn sử dụng, không coi cho phép một phần là cho phép toàn bộ.

</details>

## 14. Kết luận

Trước khi chốt báo cáo đào tạo, cần kiểm tra đồng thời **đủ dữ liệu**, **không đếm trùng** và **liên kết đúng ngữ cảnh học vụ**. Ngữ cảnh đó gồm cơ sở đào tạo, khóa, chương trình áp dụng, kỳ học, trạng thái và thời điểm hiệu lực.

Một bộ số liệu đáng tin cậy phải giải thích được vì sao từng đối tượng được tính, bị loại hoặc còn treo; giữ đúng lịch sử đăng ký và thi; phản ánh quyết định học vụ theo phiên bản; và tái lập được từ bằng chứng đã lưu. Làm sạch để bảng “đẹp” không thay thế được những kiểm chứng này.

## Tài liệu tham khảo

Quy tắc SM-R01–06 và mọi bộ dữ liệu là giả lập, không phải quy định chung. Khi áp dụng thật phải đối chiếu văn bản hiệu lực, chuyển tiếp và quy chế của đúng cơ sở, khóa và chương trình; tài liệu mô hình chất lượng không trao quyền sửa điểm hoặc quyết định học vụ.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Ban hành Quy chế đào tạo trình độ đại học.** Tra khung đào tạo để xác định căn cứ đối chiếu điều kiện học tập, kết quả và công nhận; cụ thể hóa bằng quy chế cơ sở cho đúng phạm vi thay vì dùng giả định của Sao Mai. [Hồ sơ văn bản trên Cổng Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **W3C, Data on the Web Best Practices: Data Quality Vocabulary, Working Group Note.** Tra cách mô tả chiều chất lượng, phép đo, giá trị đo và tập dữ liệu được đánh giá để phân biệt độ đầy đủ trường với độ đầy đủ toàn tập. DQV là khung biểu diễn đánh giá, không ấn định một ngưỡng lỗi chấp nhận chung cho mọi báo cáo. [Tài liệu W3C](https://www.w3.org/TR/vocab-dqv/).
3. **W3C, PROV-Overview, tổng quan họ tài liệu PROV.** Tra việc gắn dữ liệu với hoạt động tạo/xử lý, chủ thể chịu trách nhiệm và quan hệ nguồn để thiết kế dấu vết tập chụp, lần chạy lại và báo cáo điều chỉnh. Đây là tham khảo mô hình truy vết, không thay quy trình phê duyệt học vụ. [Tài liệu W3C](https://www.w3.org/TR/prov-overview/).

