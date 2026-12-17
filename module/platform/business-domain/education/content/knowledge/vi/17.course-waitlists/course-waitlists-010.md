# Đóng danh sách chờ khi hết thời hạn đăng ký

> **Trọng tâm bài học:** Chốt quyền nhận chỗ và kết quả từng lượt chờ khi đợt đăng ký hết hiệu lực, đồng thời đối soát lần đăng ký, giữ chỗ và sĩ số lớp học phần. **Nguyên tắc cốt lõi:** Hạn chính sách của đúng cơ sở, khóa và phiên bản áp dụng quyết định quyền đăng ký; tiến trình đóng chạy trễ hoặc còn chỗ trống không tự tạo quyền nhận chỗ sau hạn.

## Mục tiêu học tập

- Xác định đúng phạm vi danh sách chờ, mốc đóng và phiên bản chính sách áp dụng.
- Mô tả kết quả của từng trạng thái lượt chờ khi đến hạn.
- Giải quyết tình huống xác nhận sát hạn, tranh suất cuối và xử lý đóng bị trễ.
- Đối chiếu danh sách chờ với lần đăng ký và sĩ số lớp mà không làm mất bằng chứng.
- Viết tiêu chí kiểm chứng để phân biệt đóng đúng nghiệp vụ với chỉ cập nhật giao diện.

## 1. Đóng danh sách chờ là chốt quyền được xét suất, không phải xóa hàng đợi

Danh sách chờ giúp cơ sở đào tạo quản lý nhu cầu khi một lớp học phần chưa còn chỗ có thể cấp. Khi hết thời hạn đăng ký, cơ sở phải xác định rõ ai đã đăng ký thành công, ai đang được giữ chỗ và ai chưa được phân bổ. Nếu chỉ ẩn nút tham gia danh sách chờ nhưng vẫn tiếp tục cấp suất ở nền, thời hạn học vụ chưa thực sự được thực thi.

**Đóng danh sách chờ** là kết thúc hiệu lực của một đợt xét chỗ thông thường: ngừng tiếp nhận yêu cầu mới, ngừng phát hành đề nghị nhận chỗ, xử lý những đề nghị còn hiệu lực theo chính sách và chốt kết quả từng lượt chờ. Việc đóng phải giữ lại lịch sử để giải thích kết quả, đối soát sĩ số và giải quyết khiếu nại.

Bài học tập trung vào thời điểm kết thúc này trong nghiệp vụ đăng ký học phần. Không xem việc đóng danh sách chờ là quyết định về tuyển sinh, nhập học, học phí, điểm hay tốt nghiệp.

## 2. Chốt đúng các đối tượng nghiệp vụ

| Đối tượng | Ý nghĩa trong bài | Không được đồng nhất với |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, có mã, tín chỉ và quy tắc học vụ | Một lớp cụ thể đang mở |
| Lớp học phần | Một lần tổ chức học phần trong kỳ, có lịch, sức chứa và điều kiện tiếp nhận | Toàn bộ nhu cầu học phần của mọi kỳ |
| Kỳ học | Phạm vi thời gian tổ chức giảng dạy, có một hoặc nhiều đợt đăng ký | Một đợt đăng ký duy nhất |
| Lượt chờ | Yêu cầu được xét chỗ của một người học trong phạm vi hàng đợi xác định | Một lần đăng ký đã thành công |
| Đề nghị nhận chỗ | Quyền có thời hạn để người được chọn xác nhận suất đang giữ | Bảo đảm sẽ được ghi danh dù đã quá hạn |
| Lần đăng ký | Hồ sơ ghi nhận người học đăng ký một lớp học phần, với kết quả và lịch sử riêng | Lượt chờ hoặc lần thi |
| Lần thi | Một lần dự thi/đánh giá theo quy định khảo thí | Lần đăng ký học lại hoặc lượt chờ |
| Chương trình áp dụng cho khóa | Phiên bản chương trình dùng để đánh giá yêu cầu học tập của người học | Phiên bản chương trình mới nhất của trường |

Một người có thể đăng ký học lại cùng học phần ở kỳ khác, tạo lần đăng ký mới. Người đó cũng có thể có nhiều lần thi theo quy định. Đóng một lượt chờ không được xóa lần đăng ký cũ, thay đổi điểm đã có hoặc tự tạo lần thi mới.

Phạm vi hàng đợi phải được xác nhận trước khi định nghĩa thao tác đóng:

- **Theo lớp học phần:** đóng hàng đợi của lớp A không tự đóng hàng đợi lớp B, dù cùng học phần.
- **Theo học phần hoặc nhóm lớp:** nếu cơ sở dùng hàng đợi chung, phải chốt các lớp đích, quy tắc chọn lớp và sức chứa của từng lớp. Không tự chuyển người học sang lớp khác lịch chỉ vì lớp đó còn chỗ.
- **Theo đợt đăng ký:** đợt bổ sung và đợt chính có thể có mốc khác nhau. Đóng đợt chính không tự cấm một đợt bổ sung đã được ban hành.

Cần gắn mỗi lượt chờ với người học, học phần, lớp hoặc nhóm lớp, kỳ học và đợt đăng ký. Chỉ có mã học phần là chưa đủ để xác định hàng đợi phải đóng.

## 3. Bộ dữ kiện chính sách dùng xuyên suốt

Các dữ kiện dưới đây **hoàn toàn giả định để học tập**, không phải quy chế chung của các trường.

| Thành phần | Dữ kiện của ví dụ |
|---|---|
| Cơ sở đào tạo | Cơ sở đào tạo Minh Hà, ký hiệu MH |
| Chính sách | MH-DKHP-2026.2, áp dụng cho đợt đăng ký chính học kỳ I năm học 2026–2027 |
| Chương trình | CNTT-2026.1, áp dụng cho khóa K2026 |
| Học phần | CS201 – Cấu trúc dữ liệu, 3 tín chỉ |
| Lớp học phần | CS201-03, sức chứa 30, không có nhóm suất dành riêng trong ví dụ |
| Điều kiện học thuật | CS101 đã đạt, hoặc có quyết định công nhận tương đương còn hiệu lực theo CNTT-2026.1 |
| Điều kiện thời khóa biểu | Không trùng với lớp đã đăng ký có hiệu lực của người học |
| Mốc kết thúc | 17:00:00 ngày 20/08/2026, múi giờ Asia/Ho_Chi_Minh |
| Biên thời gian | Các quyết định hợp lệ phải được ghi nhận chính thức trước mốc kết thúc; đúng 17:00:00 đã hết hạn |
| Đề nghị nhận chỗ | Có thời hạn tối đa 2 giờ, nhưng bị cắt tại mốc kết thúc đăng ký |
| Sau mốc kết thúc | Không cấp suất mới và không nhận xác nhận thông thường; trường hợp đặc biệt đi theo thủ tục riêng |
| Suất bỏ trống sau khi đóng | Không tự động chuyển cho người tiếp theo |

Ví dụ này dùng cùng một mốc cho việc ngừng tham gia hàng đợi, ngừng cấp đề nghị và ngừng xác nhận. Một cơ sở khác có thể tách các mốc này. Khi đó phải ghi rõ từng mốc và tác động của nó, không gộp thành một nhãn “đóng đăng ký”.

### 3.1. Ba mốc thường bị nhầm

1. **Hạn vào danh sách chờ:** sau mốc này không nhận lượt chờ mới.
2. **Hạn cấp đề nghị:** sau mốc này không chọn thêm người để giữ chỗ.
3. **Hạn xác nhận:** sau mốc này không chuyển đề nghị thành đăng ký thông thường.

Nếu quy chế cho phép một đề nghị tiếp tục được xác nhận sau hạn vào hàng đợi, danh sách chờ có thể đã ngừng nhận mới nhưng đợt xử lý đề nghị chưa kết thúc. Không được gán tất cả lượt là “không trúng chỗ” ở mốc thứ nhất.

Với MH-DKHP-2026.2, cả ba mốc bằng nhau. Tại thời điểm đóng, mọi đề nghị chưa được xác nhận hợp lệ đều hết hiệu lực.

### 3.2. Chương trình theo khóa và chính sách theo đợt là hai căn cứ khác nhau

Chương trình CNTT-2026.1 quyết định CS201 thuộc yêu cầu đào tạo nào và CS101 được dùng làm điều kiện tiên quyết ra sao. Chính sách MH-DKHP-2026.2 quyết định thời hạn, cách giữ chỗ và kết thúc hàng đợi.

Một người học khóa K2025 xin học lại CS201 không mặc nhiên chịu toàn bộ điều kiện của chương trình K2026. Phải tra chương trình áp dụng cho người đó, quyết định chuyển đổi học phần nếu có và phạm vi chính sách đăng ký áp dụng. Không lấy chương trình mới nhất làm căn cứ chung cho mọi người trong hàng đợi.

Nếu có phúc khảo CS101 hoặc hồ sơ công nhận tín chỉ đang chờ, cần phân biệt:

- **Đã có quyết định có hiệu lực trước hạn:** dùng kết quả hợp lệ khi xét quyền xác nhận.
- **Chưa có quyết định có hiệu lực:** chưa được tự coi là đã đạt điều kiện.
- **Quyết định đến sau khi đóng:** chỉ xem xét theo cơ chế ngoại lệ được cơ sở cho phép; không tự cấp hồi tố suất của người khác.

Không cần giải lại toàn bộ điều kiện học thuật để đóng một lượt chưa được phân bổ. Tuy nhiên, mọi chuyển đổi từ đề nghị sang đăng ký trước hạn vẫn phải được kiểm chứng theo căn cứ đúng.

## 4. Những trạng thái cần giữ sau khi đóng

Có hai cấp trạng thái: trạng thái đợt danh sách chờ và trạng thái từng lượt chờ. Hai cấp này không thay thế nhau.

### 4.1. Trạng thái của đợt

| Trạng thái nghiệp vụ | Ý nghĩa |
|---|---|
| Đang hoạt động | Có thể nhận lượt và xét chỗ trong khoảng thời gian được phép |
| Đã hết hiệu lực, đang hoàn tất đóng | Hạn đã qua; mọi cấp mới/xác nhận thông thường bị chặn; kết quả chi tiết đang được chốt |
| Đã đóng | Đã xử lý đủ các lượt, đối soát giữ chỗ và lưu báo cáo đóng |
| Đóng có lỗi cần xử lý | Quyền cấp chỗ vẫn bị chặn, nhưng một phần công việc đối soát chưa hoàn tất |

“Đang hoàn tất đóng” không phải thời gian gia hạn. Nếu tiến trình đóng chạy muộn, hiệu lực vẫn kết thúc tại mốc chính sách, không phải tại thời điểm tiến trình được chạy.

### 4.2. Trạng thái của lượt chờ

| Trạng thái trước hạn | Kết quả theo chính sách MH khi đóng | Tác động đến suất |
|---|---|---|
| Đang chờ, chưa được đề nghị | Đóng do hết thời hạn đăng ký, chưa được phân bổ | Không có suất để giải phóng |
| Đã được đề nghị, chưa xác nhận | Đề nghị hết hạn tại mốc đóng | Giải phóng giữ chỗ tương ứng |
| Đã xác nhận và có đăng ký hợp lệ trước hạn | Giữ kết quả đã đăng ký, liên kết lần đăng ký | Suất đã trở thành suất đăng ký chính thức |
| Đã rút khỏi danh sách | Giữ nguyên đã rút | Không xử lý giải phóng thêm |
| Đã bị loại do không đủ điều kiện | Giữ nguyên kết quả và căn cứ đã ghi | Không biến thành chờ thông thường |
| Đề nghị đã hết hạn từ trước | Giữ nguyên hết hạn trước đó | Không giải phóng lặp lại |

Có thể biểu diễn bằng mã nội bộ, nhưng giao diện phải giải thích rõ lý do. Nhãn “thất bại” không cho biết người học hết hạn xác nhận, bị loại do điều kiện hay đơn giản là không còn suất.

Không đổi các lượt đã đăng ký thành “đã đóng, không được học”. **Đóng đợt** là kết thúc cơ chế phân bổ; **kết quả lượt chờ** là điều đã xảy ra với từng người.

### 4.3. Sơ đồ chốt kết quả theo chính sách MH

```mermaid
flowchart TD
    A["Đến hạn hiệu lực của đúng đợt và lớp"] --> B["Chặn lượt mới, cấp đề nghị và xác nhận thông thường"]
    B --> C["Đối chiếu lượt chờ, đề nghị và lần đăng ký"]
    C --> D{"Đã có đăng ký hợp lệ trước hạn?"}
    D -->|Có| E["Giữ đăng ký và kết quả đã nhận chỗ"]
    D -->|Không| F{"Còn đề nghị đang giữ chỗ?"}
    F -->|Có| G["Chốt hết hiệu lực và trả giữ chỗ đúng một lần"]
    F -->|Không| H["Chốt lượt còn chờ hoặc giữ kết quả đã kết thúc"]
    E --> I["Đối soát sức chứa, đăng ký và giữ chỗ"]
    G --> I
    H --> I
    I --> J{"Còn sai lệch chưa giải quyết?"}
    J -->|Có| K["Ghi đóng có lỗi, tiếp tục chặn cấp chỗ và xử lý lại"]
    K --> C
    J -->|Không| L["Lưu báo cáo đóng và công bố kết quả cá nhân"]
```

Sơ đồ mô tả hiệu lực nghiệp vụ, không bắt buộc một cách triển khai kỹ thuật. Trường hợp có dấu hiệu đăng ký dở dang phải vào đối soát trước khi trả giữ chỗ; không kết luận “chưa đăng ký” chỉ vì một màn hình chưa cập nhật. Đường quay lại từ lỗi chỉ hoàn tất công việc còn thiếu, không mở lại đợt hay cấp đề nghị mới. Nếu lần đăng ký không thỏa điều kiện học vụ hoặc thời gian, phải xử lý sai lệch theo thẩm quyền thay vì tự hợp thức hóa.

## 5. Quy trình đóng có thể kiểm chứng

### Bước 1: Xác định phạm vi và căn cứ đóng

Bản ghi đóng cần chỉ rõ cơ sở đào tạo, kỳ học, đợt đăng ký, lớp hoặc nhóm lớp, chính sách áp dụng, thời điểm hiệu lực và múi giờ.

Không dùng một lệnh “đóng tất cả CS201” khi dữ kiện chỉ cho phép đóng hàng đợi CS201-03 của đợt chính. Nếu lớp có nhóm suất dành riêng, phải xác định việc đóng và giải phóng theo đúng nhóm, không cộng tất cả thành một quỹ suất tự do.

### Bước 2: Chặn quyết định mới tại mốc hiệu lực

Khi đến mốc:

- Ngừng nhận lượt chờ mới thuộc phạm vi đóng.
- Ngừng phát hành đề nghị và phân bổ tự động.
- Từ chối xác nhận thông thường không còn hợp lệ.
- Chặn cả các đường thao tác qua ứng dụng, cổng web, xử lý hàng loạt và tác vụ nền.

Giao diện đếm ngược không phải nguồn thời gian có thẩm quyền. Đồng hồ thiết bị, thời gian email được nhận và thời gian người học bấm nút chỉ là dữ liệu hỗ trợ; kết quả được xác định bằng mốc nghiệp vụ phía hệ thống theo chính sách.

Đối với ví dụ MH, việc gửi yêu cầu lúc 16:59:59 không bảo đảm thành công nếu đến trước hạn vẫn chưa được ghi nhận đăng ký chính thức. Hệ thống phải thông báo điều này rõ ràng, thay vì hiển thị “thành công” ngay khi chỉ mới tiếp nhận yêu cầu.

### Bước 3: Chốt đề nghị đang giữ chỗ

Mỗi đề nghị phải được kiểm tra cùng kết quả xác nhận có liên quan:

- Có lần đăng ký hợp lệ trước hạn: kết thúc đề nghị ở trạng thái đã nhận chỗ.
- Chưa có lần đăng ký hợp lệ trước hạn: hết hiệu lực theo chính sách MH.
- Có dấu hiệu ghi nhận dở dang: đưa vào đối soát; không đồng thời vừa trả chỗ vừa để một đăng ký có hiệu lực chưa được tính.

Giữ chỗ phải được giải phóng đúng một lần. Chạy lại tiến trình đóng không được làm sĩ số âm hoặc cộng thêm suất trống lần nữa.

### Bước 4: Chốt các lượt còn chờ và giữ thứ tự lịch sử

Các lượt chưa được phân bổ được ghi kết quả “đóng do hết thời hạn đăng ký”. Lưu vị trí hoặc khóa xếp hạng tại thời điểm chốt để giải trình, nhưng đừng hứa vị trí đó tự động tiếp tục ở kỳ sau.

Thứ tự chờ không có nghĩa là đã sở hữu suất. Người đứng đầu nhưng chưa được cấp quyền trước hạn không mặc nhiên được nhận suất phát sinh sau khi đóng.

### Bước 5: Đối soát sĩ số và giữ chỗ

Với lớp không có nhóm suất như ví dụ:

> Suất có thể cấp = sức chứa được phép − số đăng ký đang có hiệu lực − số giữ chỗ còn hiệu lực.

Các đại lượng phải được lấy trên cùng phạm vi và thời điểm đối soát. Sau khi hoàn tất đóng theo chính sách MH, số giữ chỗ của đợt phải bằng 0. Suất có thể cấp tính ra dương không có nghĩa là đợt đang mở lại.

Cần phân biệt số lượt “từng đăng ký” với số đăng ký hiện còn hiệu lực. Một lần đăng ký đã hủy vẫn phải giữ lịch sử nhưng không được tính như người đang học.

Nếu số liệu không khớp, khóa luồng cấp chỗ tiếp tục có hiệu lực và ghi nhận việc đóng chưa hoàn tất. Không sửa số đếm bằng tay để làm báo cáo trông hợp lệ mà bỏ qua bản ghi gốc.

### Bước 6: Công bố kết quả và thông báo phù hợp

Người học cần xem được:

- Lớp học phần, kỳ học và đợt đã kết thúc.
- Kết quả riêng của mình và lý do.
- Thời điểm hiệu lực, căn cứ chính sách.
- Lần đăng ký liên quan nếu đã nhận chỗ.
- Kênh xử lý sai lệch hoặc thủ tục đăng ký muộn, nếu cơ sở có quy định.

Thông báo thất bại không được đảo ngược một kết quả đóng đã hợp lệ. Việc gửi lại chỉ gửi lại thông tin, không tái phát hành đề nghị nhận chỗ.

Không gửi danh sách xếp hạng có thông tin cá nhân của người khác cho toàn bộ người chờ. Báo cáo chi tiết dành cho người có thẩm quyền; người học thông thường chỉ cần kết quả của mình.

### Bước 7: Hoàn tất báo cáo đóng

Báo cáo phải cho thấy:

- Phạm vi, mốc chính sách và thời điểm thực hiện thực tế.
- Số lượt ở từng kết quả cuối.
- Số đề nghị hết hạn và số giữ chỗ đã giải phóng.
- Số đăng ký có hiệu lực, sức chứa, chênh lệch cần xử lý.
- Lượt có tranh chấp thời gian hoặc dữ liệu chưa đồng bộ.
- Người hoặc tiến trình thực hiện, lần chạy và trạng thái đối soát.

Chỉ công bố “đã hoàn tất đóng” khi không còn đề nghị đang mở hoặc giữ chỗ chưa giải quyết trong phạm vi đó. Vẫn có thể hiển thị “đã hết hạn” cho người học trong lúc nội bộ hoàn tất đối soát.

## 6. Các cuộc đua tại suất cuối và sát mốc đóng

### 6.1. Xác nhận nhận chỗ đồng thời với thao tác đóng

Cần có một thứ tự quyết định có thẩm quyền giữa hai việc: ghi nhận đăng ký và đóng quyền xác nhận.

Không được xử lý theo kiểu một bên chỉ nhìn thấy “đề nghị còn mở”, bên kia chỉ nhìn thấy “đã đến hạn”, rồi cả hai cùng thay đổi dữ liệu độc lập. Kết quả phải thuộc đúng một trong hai trường hợp:

1. Xác nhận đã được ghi nhận hợp lệ trước hạn: giữ đăng ký và không giải phóng suất như một đề nghị bỏ lỡ.
2. Chưa có xác nhận hợp lệ trước hạn: đề nghị hết hiệu lực, không tạo đăng ký thông thường sau hạn.

Yêu cầu nghiệp vụ là quyết định này có tính nguyên tử với quyền sử dụng suất: không tồn tại kết quả cuối “đã đăng ký nhưng suất đã được trả để cấp cho người khác”. Nhóm triển khai phải chứng minh cơ chế đồng bộ và kiểm tra thời gian đáp ứng được điều đó, không chỉ dựa vào thứ tự các nút trên màn hình.

Nếu chính sách dùng thời điểm ghi nhận chính thức, cơ chế thực thi không được coi việc kiểm tra lúc đầu một giao dịch dài là đủ để cho phép hoàn tất sau hạn. Cần thống nhất điểm quyết định có thẩm quyền và cách lưu bằng chứng thời gian với bộ phận học vụ.

### 6.2. Hai yêu cầu cùng tranh suất cuối

Trước mốc đóng, nếu một suất đang được giữ cho một đề nghị có hiệu lực thì người khác không được coi đó là suất trống để đăng ký trực tiếp.

Nếu cơ sở cho phép cả đăng ký trực tiếp lẫn danh sách chờ, hai luồng phải sử dụng chung căn cứ sức chứa và quy tắc ưu tiên. Trong ví dụ MH, suất đã giữ chỉ dành cho người nhận đề nghị cho đến khi xác nhận hoặc hết hiệu lực. Gửi lại xác nhận, đổi thiết bị hoặc xử lý lại thông điệp không được tạo thêm lần đăng ký cho cùng quyền nhận chỗ.

Tại hoặc sau mốc đóng, việc một người hủy đăng ký có thể làm lớp còn chỗ nhưng không làm phát sinh quyền nhận chỗ mới trong đợt đã hết hạn.

### 6.3. Tiến trình đóng chạy muộn

Giả sử hệ thống hoàn tất đóng lúc 17:05 nhưng hạn là 17:00. Các yêu cầu từ 17:00 đến 17:05 vẫn phải bị chặn bởi điều kiện thời gian độc lập với tiến trình đóng.

Nếu hệ thống đã ghi nhận sai một đăng ký lúc 17:02, đây là sự cố cần đối soát. Không lặng lẽ chuyển thời gian về 16:59 hoặc sửa mốc đóng để hợp thức hóa. Ghi nhận lỗi, giữ dấu vết và xử lý theo thẩm quyền; không tự kết luận rằng người học gian lận.

### 6.4. Email đến muộn và xác nhận lặp lại

Một email được gửi trước hạn có thể đến hộp thư sau hạn. Đường dẫn trong email phải kiểm tra hiệu lực hiện tại, không dùng thời gian gửi email để mở lại quyền.

Ngược lại, nếu người học đã đăng ký hợp lệ trước hạn nhưng không nhận được phản hồi do mất kết nối, thao tác thử lại sau hạn phải tra kết quả đã có và hiển thị đúng lần đăng ký đó. Không tạo đăng ký mới, cũng không báo rằng lần đăng ký cũ bị mất chỉ vì yêu cầu thử lại đến muộn.

## 7. Sản phẩm mẫu: đóng danh sách chờ lớp CS201-03

### 7.1. Dữ kiện trước mốc đóng

Lúc 16:20 ngày 20/08/2026, tại MH:

- CS201-03 có sức chứa 30 và 29 đăng ký đang có hiệu lực.
- Một suất còn lại được giữ bằng đề nghị O-017 cho Bình.
- O-017 được cấp lúc 16:20. Thời hạn 2 giờ nếu tính thông thường là 18:20, nhưng thời hạn thực tế là 17:00 do bị cắt tại mốc kết thúc.
- Chi đứng đầu nhóm chưa được cấp đề nghị; Dũng đứng sau Chi.
- Bình, Chi và Dũng thuộc K2026, áp dụng CNTT-2026.1.
- Bình có kết quả CS101 đã đạt và không trùng lịch ở lần kiểm tra gần nhất. Khi xác nhận vẫn phải kiểm tra lại dữ liệu có hiệu lực.
- Chi đã đạt CS101 nhưng hiện có một lớp khác trùng lịch CS201-03. Nếu được xét chỗ trước hạn, Chi phải đáp ứng quy tắc xử lý trùng lịch; vị trí chờ không miễn điều kiện.
- Dũng đang chờ kết quả phúc khảo CS101, chưa có quyết định làm thay đổi kết quả đang hiệu lực.
- Chính sách minh họa không có suất ưu tiên riêng và không cho đề nghị kéo dài sau 17:00.

Ngay trước khi có kết quả xác nhận của Bình:

> 30 − 29 − 1 = 0 suất có thể cấp.

Chi không được đăng ký trực tiếp vào suất của Bình đang được giữ.

### 7.2. Hai nhánh độc lập cần phân tích

Hai nhánh dưới đây là các khả năng thay thế nhau, **không cộng dồn**.

| Nội dung | Nhánh A: Bình nhận chỗ hợp lệ | Nhánh B: Bình không nhận chỗ kịp |
|---|---|---|
| Bằng chứng tại mốc hạn | Lần đăng ký R-030 của Bình được ghi nhận chính thức lúc 16:59:58 | Chưa có lần đăng ký hợp lệ của Bình trước 17:00 |
| Kết quả O-017 | Đã nhận chỗ | Hết hiệu lực tại 17:00 |
| Đăng ký có hiệu lực sau đóng | 30 | 29 |
| Giữ chỗ còn hiệu lực sau đóng | 0 | 0 |
| Chỗ chưa sử dụng | 0 | 1 |
| Kết quả Chi và Dũng | Đóng lượt do hết hạn, chưa được phân bổ | Đóng lượt do hết hạn, chưa được phân bổ |
| Có cấp suất cho Chi sau 17:00 không? | Không | Không, dù có một chỗ chưa sử dụng |

Ở nhánh B, một chỗ chưa sử dụng là kết quả hợp lệ của việc hết hạn, không tự nó chứng minh thuật toán phân bổ bị lỗi. Cơ sở có thể mở đợt bổ sung theo quyết định riêng; hệ thống không được tự kéo dài đợt cũ để lấp đủ lớp.

### 7.3. Các thay đổi liên quan nhưng không làm sống lại hàng đợi

- **Bình hủy sau khi đã đăng ký:** xử lý lần đăng ký và học phí theo chính sách tương ứng; việc hủy không tự mở lại hàng đợi.
- **Chi bỏ lớp trùng lịch lúc 17:10:** việc hết trùng lịch sau hạn không tạo quyền nhận suất trong đợt đã đóng.
- **Dũng có kết quả phúc khảo lúc 18:00:** không tự chuyển lượt chờ thành lần đăng ký trước hạn.
- **Một hồ sơ công nhận tín chỉ được phê duyệt sau hạn:** kiểm tra hiệu lực và quy trình ngoại lệ của cơ sở, không suy ra phải cấp hồi tố chỗ.
- **Sinh viên xin học lại:** vẫn dùng chương trình áp dụng cho sinh viên và lần đăng ký mới của kỳ này; không tái dùng lần đăng ký hoặc lần thi cũ để vượt hàng đợi.

Những thay đổi này có thể là đầu vào cho một thủ tục học vụ khác. Chúng không phải lệnh sửa lịch sử đóng danh sách chờ.

### 7.4. Báo cáo đóng hoàn chỉnh cho hai nhánh

Bảng sau là sản phẩm bàn giao nghiệp vụ từ dữ kiện mục 7.1 đến kết quả cuối mục 7.2. Các dòng thời gian thực hiện 17:05 và kết quả gửi thông báo dưới đây là dữ kiện minh họa bổ sung của báo cáo, không thay đổi hạn 17:00. Phạm vi người chờ được báo cáo là Bình, Chi và Dũng; 29 đăng ký nền chỉ được tổng hợp để đối soát, không suy đoán lịch sử tham gia hàng đợi của họ.

| Trường báo cáo | Nhánh A | Nhánh B độc lập |
|---|---|---|
| Phạm vi | MH; học kỳ I 2026–2027; đợt chính; CS201-03 | Cùng phạm vi, không cộng kết quả với A |
| Căn cứ | MH-DKHP-2026.2; K2026 dùng CNTT-2026.1 | Như A |
| Hạn hiệu lực | 20/08/2026 17:00:00, Asia/Ho_Chi_Minh | Như A |
| Hoàn tất xử lý | 20/08/2026 17:05:00 cùng múi giờ | Như A; không phải gia hạn |
| Bằng chứng học vụ Bình | CS101 đã đạt; kiểm tra lại không trùng lịch tại lúc ghi nhận R-030 | Không phát sinh chuyển đổi sang đăng ký; không dùng kiểm tra cũ làm giấy phép nhận chỗ sau hạn |
| Kết quả Bình/O-017 | Đã nhận chỗ; liên kết R-030 ghi nhận 16:59:58 | O-017 hết hiệu lực tại 17:00; không có R-030 |
| Kết quả Chi | Đóng do hết hạn, chưa được phân bổ | Như A; không cấp chỗ còn trống sau hạn |
| Kết quả Dũng | Đóng do hết hạn, chưa được phân bổ | Như A; phúc khảo chưa có hiệu lực trước hạn |
| Tổng lượt đã nhận chỗ / chưa được phân bổ trong phạm vi ba người | 1 / 2 | 0 / 3, gồm 1 hết hạn đề nghị và 2 chưa được cấp đề nghị |
| Đề nghị O-017 hết hạn / giữ chỗ được trả do hết hạn | 0 / 0; giữ chỗ chuyển thành đăng ký | 1 / 1; chỉ trả một lần |
| Sức chứa / đăng ký hiệu lực / giữ chỗ còn hiệu lực | 30 / 30 / 0 | 30 / 29 / 0 |
| Chỗ chưa sử dụng | 0 | 1, nhưng không có quyền cấp trong đợt đã đóng |
| Đối soát | 30 = 30 + 0 + 0; không còn đề nghị mở | 30 = 29 + 0 + 1; không còn đề nghị mở |
| Trạng thái đợt | Đã đóng | Đã đóng |
| Công bố và thông báo | Cổng cá nhân công bố đúng kết quả; giả định gửi thông báo thành công cho cả ba | Cùng yêu cầu; nếu gửi thất bại thì gửi lại thông tin, không tái cấp O-017 |
| Dấu vết thực hiện | Tiến trình đóng học vụ; lần xử lý 1; bằng chứng liên kết O-017/R-030 | Tiến trình đóng học vụ; lần xử lý 1; bằng chứng O-017 hết hạn |

Ba quyết định thiết kế cần giữ khi dùng sản phẩm này:

1. **Tách hiệu lực và hoàn tất xử lý:** trường hạn 17:00 quyết định quyền, còn 17:05 phản ánh độ trễ vận hành. Nhờ vậy báo cáo không biến việc chạy muộn thành quyền gia hạn và vẫn đo được sai lệch thực thi.
2. **Tách chuyển giữ chỗ thành đăng ký với trả giữ chỗ:** A và B đều có giữ chỗ cuối bằng 0 nhưng nguyên nhân khác nhau. Lưu liên kết O-017/R-030 giúp tránh trả lại suất đã trở thành đăng ký của Bình khi chạy lại.
3. **Tách kết quả hàng đợi và điều kiện học vụ:** Chi chưa nhận đề nghị, Dũng chưa có quyết định phúc khảo có hiệu lực; việc đóng lượt không sửa điểm hay cấp quyền miễn tiên quyết. Mọi chuyển thành lần đăng ký vẫn dựa trên chương trình đúng khóa, đúng cơ sở và chính sách đang hiệu lực.

**Nhánh ngoại lệ đối soát:** Nếu có dấu hiệu R-030 đã ghi nhận nhưng số đăng ký tổng hợp vẫn là 29, chưa dùng báo cáo A làm kết quả hoàn tất. Giữ trạng thái “đã hết hiệu lực, đang hoàn tất đóng” hoặc “đóng có lỗi cần xử lý” tùy kết quả xác minh, chặn cấp chỗ, đối chiếu R-030 trước khi giải phóng O-017. Sau khi chứng minh R-030 hợp lệ thì khôi phục tính nhất quán về 30 đăng ký và 0 giữ chỗ, giữ thời điểm thực tế cùng lịch sử sửa sai; không sửa ngược thời gian. Nếu không chứng minh được đăng ký hợp lệ, chuyển vụ việc theo thẩm quyền và chỉ chốt sau khi có kết luận.

## 8. Dữ liệu và bằng chứng tối thiểu

| Nhóm dữ liệu | Cần lưu để trả lời câu hỏi gì? |
|---|---|
| Phạm vi | Đã đóng hàng đợi nào, của lớp/kỳ/đợt nào? |
| Căn cứ | Cơ sở nào ban hành quy tắc, phiên bản nào, áp dụng từ khi nào? |
| Mốc thời gian | Hạn hiệu lực là khi nào, theo múi giờ nào; tiến trình thực tế chạy lúc nào? |
| Lượt chờ | Người học nào, trạng thái trước/sau, lý do kết thúc, thứ tự xét tại thời điểm chốt? |
| Đề nghị | Cấp lúc nào, hết hạn thực tế lúc nào, quyền giữ chỗ thuộc về ai? |
| Lần đăng ký | Có bản ghi thành công nào, thời điểm ghi nhận chính thức, còn hiệu lực không? |
| Điều kiện | Dùng chương trình theo khóa nào; bằng chứng tiên quyết, trùng lịch, công nhận tín chỉ khi xác nhận là gì? |
| Đối soát | Số đăng ký, giữ chỗ, sức chứa có khớp không; phần nào chưa xử lý xong? |
| Thông báo | Đã thông báo kết quả nào, gửi thành công hay cần gửi lại? |
| Lịch sử thao tác | Ai hoặc tiến trình nào thực hiện, có xử lý lại hay ngoại lệ được phê duyệt không? |

Không cần sao chép toàn bộ bảng điểm vào báo cáo đóng nếu chỉ cần tham chiếu đến kết quả và phiên bản dùng khi xét. Dữ liệu phải đủ giải trình nhưng nằm trong quyền truy cập phù hợp.

Đặc biệt, phải tách:

- **Thời điểm hiệu lực đóng:** hạn theo chính sách.
- **Thời điểm bắt đầu/kết thúc xử lý:** khi hệ thống thực thi.
- **Thời điểm gửi/nhận thông báo:** khi người học được thông tin.

Ba nhóm thời điểm có thể khác nhau. Không dùng thời điểm gửi thông báo làm hạn hiệu lực thay thế.

## 9. Gia hạn, mở lại và ngoại lệ sau đóng

Các thay đổi sau hạn phải gắn với quyết định có thẩm quyền của cơ sở đào tạo, không chỉ là sửa một trường ngày giờ.

### Gia hạn trước khi hết hạn

Cần lưu phiên bản quyết định mới, phạm vi áp dụng, mốc mới và tác động đến các đề nghị đã cấp. Không mặc định mọi đề nghị cũ tự được thêm 2 giờ. Nội dung thông báo phải tương ứng với quy tắc thực sự được phê duyệt.

### Mở đợt mới sau khi đã đóng

Phải làm rõ:

- Dùng lại thứ tự chờ cũ, yêu cầu người học xác nhận nhu cầu hay nhận lượt mới?
- Người học còn đủ điều kiện theo chương trình áp dụng không?
- Thời khóa biểu, sức chứa và số đăng ký hiện tại đã thay đổi thế nào?
- Các đề nghị của đợt cũ đã hết hiệu lực có được phát hành lại bằng đề nghị mới không?
- Ai được tham gia và thời hạn của đợt mới là gì?

Không hồi sinh đề nghị hết hạn bằng cách đổi nhãn trạng thái mà không có căn cứ. Nếu chuyển lượt cũ sang đợt mới, phải giữ liên kết nguồn và lịch sử chuyển.

### Đăng ký muộn theo ngoại lệ

Nếu có quy trình này, kết quả cần thể hiện người phê duyệt, lý do, phạm vi và chính sách ngoại lệ. Việc cho phép đăng ký muộn không tự miễn điều kiện tiên quyết, trùng lịch hay sức chứa, trừ khi từng ngoại lệ đó cũng được cho phép rõ ràng.

Kết quả ngoại lệ phải phân biệt với việc người học đã nhận chỗ đúng hạn trong đợt thông thường. Không sửa ngược thời gian để làm hai trường hợp giống nhau.

## 10. Tiêu chí kiểm chứng nghiệp vụ

Các tiêu chí sau áp dụng cho **MH-DKHP-2026.2** và dữ kiện giả định trong bài. Khi dùng tại cơ sở khác, cần thay bằng chính sách đã xác nhận.

| Mã | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| C01 | Gửi lượt mới đúng 17:00:00 | Không được đưa vào hàng đợi có hiệu lực của đợt đã hết hạn |
| C02 | Đề nghị cấp lúc 16:20 có thời lượng chuẩn 2 giờ | Hạn thực tế là 17:00, không phải 18:20 |
| C03 | Xác nhận được ghi nhận chính thức trước 17:00 và đủ điều kiện | Giữ đăng ký, không giải phóng lại suất đó khi đóng |
| C04 | Bấm nút trước hạn nhưng chưa có kết quả chính thức trước hạn | Không coi cú bấm là bằng chứng đã đăng ký thành công |
| C05 | Tiến trình đóng chỉ chạy lúc 17:05 | Không phát hành đề nghị hoặc nhận xác nhận thông thường trong khoảng sau hạn |
| C06 | Bình đã có R-030, mất mạng rồi gửi lại sau hạn | Trả về kết quả đã có, không tạo thêm hoặc hủy R-030 |
| C07 | Chạy lại thao tác đóng nhiều lần | Không đổi kết quả cuối, không giải phóng giữ chỗ lặp, không nhân bản đăng ký |
| C08 | Đề nghị đang mở hết hiệu lực tại mốc đóng | Giữ chỗ về 0; người tiếp theo không tự nhận suất |
| C09 | Một đăng ký bị hủy sau hạn | Sĩ số được cập nhật theo quy định, hàng đợi vẫn đóng |
| C10 | Người học đủ tiên quyết nhưng đang trùng lịch tại lúc xác nhận | Không cấp đăng ký thông thường trái quy tắc trùng lịch |
| C11 | Kết quả phúc khảo/công nhận tín chỉ có hiệu lực sau hạn | Không tự chuyển lượt đã đóng thành đăng ký đúng hạn |
| C12 | Đóng CS201-03 của đợt chính | Không làm thay đổi hàng đợi lớp khác hoặc đợt bổ sung khác |
| C13 | Một phần đối soát gặp lỗi | Quyền cấp chỗ vẫn bị chặn; có danh sách phần việc cần xử lý, không báo hoàn tất giả |
| C14 | Thông báo kết quả gửi thất bại | Giữ kết quả nghiệp vụ và cho gửi lại thông báo, không mở lại quyền xác nhận |
| C15 | Mở đợt bổ sung được phê duyệt | Có căn cứ và phạm vi mới; lịch sử đợt cũ không bị viết lại |

Một phép kiểm chứng hữu ích là xem đồng thời **kết quả lượt chờ, lần đăng ký, số giữ chỗ và số đăng ký có hiệu lực**. Chỉ thấy nhãn “Đã đóng” trên màn hình chưa đủ để kết luận nghiệp vụ đã đúng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ đóng nút tham gia danh sách chờ | Đồng nhất giao diện với quyền nghiệp vụ; luồng nền, email và công cụ cán bộ vẫn cấp chỗ sau hạn | Gắn kiểm tra hiệu lực vào mọi quyết định cấp chỗ. Sai: ẩn nút lúc 17:00 nhưng nhận email lúc 17:02; đúng: từ chối xác nhận mới theo cùng hạn, bất kể kênh |
| Gán mọi lượt thành “đã đóng, không được học” | Nhầm trạng thái đợt với kết quả cá nhân; người có đăng ký hợp lệ bị mất liên kết hoặc nhận thông báo sai | Giữ R-030 cho Bình ở nhánh A; chỉ lượt chưa phân bổ mới kết thúc do hết hạn, ghi lý do riêng cho đề nghị hết hiệu lực |
| Coi người đứng đầu là đã sở hữu suất | Nhầm thứ tự xét với quyền giữ chỗ; Chi bị hứa cấp chỗ sau hạn dù chưa có đề nghị | Lưu thứ tự để giải trình nhưng công bố đúng “chưa được phân bổ”. Chỉ xét quyền theo đề nghị và thời hạn có hiệu lực, không theo vị trí một mình |
| Cắt đề nghị nhưng vẫn mở đăng ký trực tiếp | Hai luồng dùng cửa sổ thời gian hoặc quỹ suất khác nhau; suất vừa trả bị lấy sau hạn hay bị tính trùng | Dùng chung căn cứ sức chứa, giữ chỗ và hạn cho mọi luồng. Với O-017 của Bình còn hiệu lực, Chi không được lấy suất; sau 17:00 cũng không tự cấp suất vừa trả |
| Dùng chương trình khóa mới nhất cho mọi người | Đánh giá sai người học lại, chuyển chương trình hoặc có công nhận tín chỉ; có thể bỏ qua hay áp sai tiên quyết | Xác nhận chương trình áp dụng của từng người theo khóa/cơ sở và quyết định chuyển đổi; chỉ dùng kết quả phúc khảo hoặc công nhận tín chỉ đã có hiệu lực lúc xét |
| Xóa danh sách chờ để “dọn kỳ học” | Mất lịch sử thứ tự, đề nghị và lý do kết thúc; không giải trình được khiếu nại | Đóng bằng kết quả có căn cứ, lưu theo quy định quản trị dữ liệu và quyền truy cập. Việc xóa/lưu trữ hết thời hạn lưu giữ là quy trình riêng, không phải thao tác đóng |
| Lấp đủ sĩ số bằng mọi giá | Đồng nhất chỗ trống vật lý với quyền đăng ký; tự kéo dài đợt hoặc sửa ngược thời gian | Chấp nhận nhánh B còn 1 chỗ chưa dùng; nếu cần nhận thêm phải có đợt bổ sung hoặc ngoại lệ được phê duyệt, dùng thời điểm thực tế và kiểm tra các điều kiện còn áp dụng |

## Bài thực hành

Các bài độc lập, dùng MH-DKHP-2026.2 và mốc 20/08/2026 17:00:00 Asia/Ho_Chi_Minh, trừ khi đề nêu quyết định thay đổi. Không cộng các nhánh hay kết quả giữa các bài.

### Bài 1. Lập bảng chốt lượt và đối soát

Đầu vào: CS201-03 có sức chứa 30, 28 đăng ký nền có hiệu lực. Bình nhận O-017 lúc 16:20 và có R-030 hợp lệ lúc 16:59:58. An có đề nghị O-018 lúc 16:30 nhưng không có đăng ký trước hạn. Chi đang chờ chưa có đề nghị; Dũng đã rút lúc 15:00. Hai đề nghị giữ tổng cộng 2 chỗ trước khi Bình nhận chỗ, không có biến động khác; mọi người thuộc K2026, dùng CNTT-2026.1.

Yêu cầu đầu ra: lập bảng kết quả cuối cho bốn lượt, số đề nghị hết hạn và số giữ chỗ trả do hết hạn; tính đăng ký hiệu lực, giữ chỗ và chỗ chưa sử dụng sau đóng. Nêu có được chuyển chỗ của An cho Chi lúc 17:01 không và vì sao.

### Bài 2. Phân xử yêu cầu sát hạn

Đầu vào: phân tích ba ca **thay thế nhau** của Bình đối với O-017, hết hiệu lực 17:00. Ca A: bấm 16:59:57, R-030 được ghi nhận chính thức 16:59:59 sau khi kiểm tra đủ điều kiện. Ca B: bấm 16:59:57, yêu cầu mới được tiếp nhận 16:59:58, đến 17:00 chưa có đăng ký được ghi nhận chính thức. Ca C: đã có R-030 hợp lệ 16:59:58 nhưng mất phản hồi; gửi lại lúc 17:03. Không có ngoại lệ học vụ được phê duyệt.

Yêu cầu đầu ra: bảng ba ca gồm quyết định được phép, kết quả O-017, số lần đăng ký của Bình sau xử lý và bằng chứng cần tra. Phân biệt tạo đăng ký mới với trả lại kết quả cũ.

### Bài 3. Xử lý đóng có lỗi mà không cấp trùng suất

Đầu vào: dùng nhánh B mục 7 với 29 đăng ký nền, O-017 chưa được nhận trước hạn và không có R-030. Lúc 17:01, thao tác đóng đã ghi O-017 hết hiệu lực nhưng chưa hoàn tất giải phóng giữ chỗ, nên số giữ chỗ hiện vẫn là 1. Hai lượt của Chi và Dũng chưa được chốt, tiến trình dừng vì lỗi; email đóng gửi cho Bình thất bại. Không có yêu cầu đăng ký hợp lệ nào khác đang xử lý.

Yêu cầu đầu ra: lập trình tự khôi phục gồm các quyền phải chặn, bằng chứng để không trả chỗ hai lần, kết quả ba lượt, số đăng ký/giữ chỗ cuối, trạng thái đợt và cách gửi lại thông báo. Chỉ mô tả nghiệp vụ, không cần mã hay cấu hình kỹ thuật.

### Bài 4. Thiết kế điều chỉnh chính sách trước hạn

Đầu vào: lúc 16:00 cùng ngày, MH ban hành quyết định có thẩm quyền MH-DKHP-2026.3 cho đúng lớp/đợt, giữ hạn vào hàng đợi và hạn cấp đề nghị là 17:00 nhưng cho các đề nghị còn hiệu lực được xác nhận đến hạn sớm hơn giữa 2 giờ từ lúc cấp và 18:00. Quyết định áp dụng cho cả đề nghị đang hiệu lực; không hồi sinh đề nghị đã hết hạn. O-017 được cấp lúc 16:20, O-018 lúc 16:50 theo phiên bản mới; tại 16:55 cả hai đều chưa xác nhận và còn hiệu lực. Các điều kiện học vụ CNTT-2026.1 không đổi.

Yêu cầu đầu ra: lập bảng ba mốc và hạn thực tế của hai đề nghị; mô tả trạng thái đợt lúc 17:00 và sau khi mọi đề nghị đã xử lý; viết ít nhất ba tiêu chí kiểm chứng cho xác nhận, giữ chỗ và thông báo. Đây là nhánh chính sách mới độc lập, không sửa kết quả đã chốt ở ví dụ 2026.2.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bình giữ kết quả đã nhận chỗ và R-030; An có O-018 hết hiệu lực; Chi đóng do hết hạn chưa được phân bổ; Dũng giữ trạng thái đã rút. Có 1 đề nghị hết hạn và 1 giữ chỗ được trả do hết hạn của An. Giữ chỗ của Bình chuyển thành đăng ký nên không tính là chỗ trả. Kết quả là 29 đăng ký (28 + 1), 0 giữ chỗ, 1 chỗ chưa dùng; 30 = 29 + 0 + 1. Không chuyển cho Chi lúc 17:01 vì hạn cấp đề nghị/xác nhận của 2026.2 đã hết, dù số học còn chỗ.

**Bài 2.**

| Ca | Quyết định và kết quả O-017 | Số lần đăng ký của Bình trong ca | Bằng chứng / lý do |
|---|---|---|---|
| A | Giữ R-030; O-017 đã nhận chỗ | 1 | Thời điểm ghi nhận 16:59:59 trước hạn và kết quả kiểm tra điều kiện, không chỉ thời điểm bấm |
| B | Không tạo đăng ký thông thường sau hạn; O-017 hết hiệu lực | 0 | Tiếp nhận yêu cầu không đồng nghĩa đăng ký. Tra lịch sử quyết định để xác nhận không có bản ghi hợp lệ trước 17:00 |
| C | Trả kết quả R-030 đã có; không tái cấp đề nghị | 1 | Tra liên kết yêu cầu/O-017/R-030 và thời điểm 16:59:58; lần gửi lại sau hạn chỉ truy hồi kết quả, không phải đăng ký mới |

**Bài 3.** Trước hết giữ chặn nhận lượt mới, cấp đề nghị và xác nhận thông thường theo hạn 17:00. Đối chiếu O-017 với bản ghi giữ chỗ và kiểm tra không có đăng ký trước hạn; vì giải phóng chưa hoàn tất, thực hiện phần còn thiếu và ghi bằng chứng gắn với chính giữ chỗ đó. Lần chạy tiếp theo phải nhận biết đã hoàn tất, không trừ số giữ chỗ thêm. Chốt Bình là hết hạn đề nghị; Chi và Dũng đóng do hết hạn chưa được phân bổ. Đối soát 29 đăng ký, 0 giữ chỗ, 1 chỗ chưa dùng rồi mới chuyển từ đóng có lỗi sang đã đóng. Thông báo cho Bình được gửi lại từ kết quả đã lưu, không tạo O-017 mới; lỗi gửi tin không làm thay đổi kết quả nghiệp vụ.

**Bài 4.** Bảng mốc: vào hàng đợi đến trước 17:00; cấp đề nghị đến trước 17:00; xác nhận theo từng đề nghị nhưng không muộn hơn 18:00. O-017 có hạn 18:00, sớm hơn 18:20; O-018 cũng 18:00, sớm hơn 18:50. Phải công bố rõ quy ước biên đúng 18:00 đã hết hạn như nguyên tắc ghi nhận trước mốc. Lúc 17:00 hiển thị “đã ngừng nhận lượt/cấp đề nghị, đang xử lý đề nghị còn hiệu lực”, không tuyên bố đã đóng hoàn tất hoặc trả các giữ chỗ còn hiệu lực. Chỉ hoàn tất khi tất cả đề nghị đã nhận chỗ/hết hạn và đối soát xong. Ba tiêu chí tối thiểu: (1) đăng ký được ghi nhận lúc 17:30 từ O-017 chỉ hợp lệ nếu còn hiệu lực và đủ điều kiện; (2) không cấp đề nghị mới lúc 17:10, cũng không cho người khác lấy giữ chỗ của O-018; (3) thông báo mới ghi đúng căn cứ 2026.3 và hạn 18:00, không còn thông báo O-017 bắt buộc hết hiệu lực lúc 17:00. Bổ sung kiểm tra lúc đúng 18:00, đề nghị hết hạn trước đó không được hồi sinh và lịch sử 2026.2 vẫn được bảo toàn.

</details>

## Câu hỏi tự kiểm tra

Dùng đúng cơ sở MH, chính sách MH-DKHP-2026.2 và chương trình CNTT-2026.1 của bài. Các câu dưới đây độc lập, trừ khi câu nói rõ dùng nhánh A hoặc B.

1. Ở nhánh B, sau khi đóng có bao nhiêu đăng ký có hiệu lực, bao nhiêu giữ chỗ và bao nhiêu chỗ chưa sử dụng? Chi có được tự nhận chỗ còn lại không?
2. Bình được cấp O-017 lúc 16:20. Bình cho rằng mình phải có đủ 2 giờ nên xác nhận lúc 17:10. Cần giải thích bằng những dữ kiện nào?
3. Ở nhánh A, phản hồi cho Bình bị mất; Bình thử lại lúc 17:03. Kết quả đúng là gì và cần tra bản ghi nào?
4. Tiến trình đóng lỗi giữa chừng sau khi đã chốt một số lượt. Những quyền nào phải bị chặn, và việc chạy lại cần bảo đảm điều gì?
5. Dũng nhận được quyết định phúc khảo CS101 có hiệu lực lúc 18:00. Có được tự tạo đăng ký CS201-03 mang thời điểm 16:59 không?
6. Nếu cơ sở đổi quy tắc để mọi đề nghị đã cấp được xác nhận đến 18:00, những phần nào của mô tả đóng phải sửa trước khi triển khai?
7. Vì sao nhãn “đã đóng” của đợt chưa đủ để kết luận Bình không được học? Đóng lượt chờ có tạo hay xóa lần thi không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Nhánh B có 29 đăng ký có hiệu lực, 0 giữ chỗ và 1 chỗ chưa sử dụng. Chi không tự được nhận suất vì đợt đã hết hạn; điều kiện trùng lịch của Chi cũng chưa được giải quyết.
2. Dẫn đúng phiên bản chính sách, mốc 17:00 và quy tắc hạn thực tế là mốc sớm hơn giữa 2 giờ kể từ lúc cấp và hạn kết thúc đăng ký. Thông báo O-017 phải thể hiện hạn 17:00, không hứa đủ 2 giờ.
3. Tra O-017 và R-030, trả lại kết quả đã đăng ký lúc 16:59:58; không tạo đăng ký thứ hai và không làm mất kết quả cũ.
4. Chặn nhận lượt mới, cấp đề nghị và xác nhận thông thường sau hạn ở mọi kênh. Chạy lại chỉ hoàn tất phần còn thiếu, không trả suất hai lần, không nhân bản đăng ký và không thay đổi kết quả hợp lệ đã chốt.
5. Không. Quyết định có hiệu lực sau hạn không tự tạo quyền hồi tố, và không được làm sai lệch lịch sử thời gian. Nếu có ngoại lệ thì xử lý minh bạch theo quyết định có thẩm quyền.
6. Phải tách mốc ngừng nhận/cấp đề nghị khỏi hạn xác nhận; sửa vòng đời đợt và lượt, quyền giữ chỗ, thời điểm đối soát hoàn tất, thông báo và tiêu chí kiểm chứng. Không thể tiếp tục áp dụng kết luận “mọi đề nghị hết hạn lúc 17:00”.
7. Trạng thái đợt chỉ cho biết cơ chế phân bổ đã kết thúc; quyền học của Bình còn phụ thuộc lần đăng ký có hiệu lực. Ở nhánh A, R-030 vẫn được giữ. Lượt chờ, lần đăng ký và lần thi là các đối tượng khác nhau nên đóng lượt chờ không tự tạo/xóa lần thi hoặc sửa kết quả học tập.

</details>

## Checklist nghiệm thu

- [ ] Báo cáo xác định đủ cơ sở MH, kỳ I 2026–2027, đợt chính và CS201-03; thao tác không ảnh hưởng lớp hoặc đợt khác.
- [ ] Ghi đúng MH-DKHP-2026.2 và CNTT-2026.1 cho K2026; người học lại khóa khác được đối chiếu chương trình áp dụng riêng.
- [ ] Ba hạn vào hàng đợi, cấp đề nghị và xác nhận đều có giá trị, múi giờ và quy ước biên rõ ràng; không lấy thời gian email làm hạn.
- [ ] Mọi kênh đều chặn quyết định mới từ 17:00 theo ví dụ 2026.2, kể cả khi tiến trình đóng chạy lúc 17:05.
- [ ] Đăng ký hợp lệ trước hạn được giữ nguyên và liên kết đề nghị/lượt chờ; gửi lại sau hạn không tạo bản ghi thứ hai.
- [ ] Đề nghị chưa được nhận hết hiệu lực đúng hạn; mỗi giữ chỗ chỉ được trả một lần và không bị luồng khác tranh dùng trước khi hết hiệu lực.
- [ ] Đối soát đúng sức chứa = đăng ký hiệu lực + giữ chỗ + chỗ chưa dùng trên cùng thời điểm/phạm vi; sau đóng hoàn tất của 2026.2 giữ chỗ bằng 0.
- [ ] Lượt đã rút, đã bị loại và đã hết hạn trước đó giữ nguyên căn cứ, không bị ghi đè thành kết quả chung gây mất lịch sử.
- [ ] Kiểm tra tiên quyết/trùng lịch tại lúc xác nhận bằng dữ liệu đang hiệu lực; phúc khảo hoặc công nhận tín chỉ đến sau hạn không tự tạo đăng ký hồi tố.
- [ ] Ca lỗi đối soát chưa được báo hoàn tất; chạy lại chỉ giải quyết phần còn thiếu, thông báo thất bại có thể gửi lại mà không mở quyền nhận chỗ.
- [ ] Mở đợt bổ sung/ngoại lệ có quyết định và phạm vi riêng; không sửa ngược thời gian, không xóa lịch sử đóng để lấp đủ sĩ số.
- [ ] Người học chỉ xem kết quả cá nhân; báo cáo chi tiết/thứ tự chờ chỉ dành cho người có thẩm quyền phù hợp.

## Kết luận

Một danh sách chờ được đóng đúng khi **quyền nhận chỗ kết thúc theo chính sách, mọi lượt có kết quả giải thích được, suất được đối soát và lịch sử không bị viết lại**. Còn chỗ trống không đồng nghĩa còn quyền đăng ký; tiến trình chạy muộn không đồng nghĩa được gia hạn. Mọi kết luận phải gắn với cơ sở đào tạo, phiên bản chính sách và chương trình áp dụng cho từng người học.

## Tài liệu tham khảo

Các nguồn chính thống dưới đây được dùng để so sánh những cách quản lý danh sách chờ khác nhau, không phải căn cứ ban hành chính sách cho MH. Hạn 2 giờ, mốc 17:00 và quy tắc đóng trong bài đều là giả định MH-DKHP-2026.2; không sao chép thời hạn, thứ tự ưu tiên hoặc cơ chế xóa dữ liệu của cơ sở/phần mềm khác sang ví dụ. Đường dẫn được kiểm tra ngày 16/12/2026.

1. [UBC Okanagan Student Services: Joining, viewing, and registering from course waitlists](https://students.ok.ubc.ca/ws-tutorial/joining-viewing-and-registering-from-course-waitlists/).
   Tra cứu sự khác biệt giữa đang chờ, nhận lời mời, từ chối và xác nhận đăng ký; tham khảo việc kiểm tra xung đột lịch khi nhận chỗ, không suy ra hạn mời của UBC áp dụng cho MH.
2. [Oracle PeopleSoft Campus Solutions 9.2: Managing Wait Lists](https://docs.oracle.com/en/applications/peoplesoft/campus-solutions/9.2.039/student-records/managing-wait-lists.html).
   Tra cứu phạm vi xử lý theo cơ sở/kỳ/lớp, Last Day For Wait List, điều kiện chuyển từ chờ sang ghi danh và thao tác purge riêng biệt; không đồng nhất khả năng purge của sản phẩm với yêu cầu xóa lịch sử lúc đóng.
3. [Fordham University Academic Records: Course Registration Waitlist Instructions](https://www.fordham.edu/about/leadership-and-administration/administrative-offices/academic-records/waitlist-instructions/).
   Tra cứu ví dụ về thời điểm kết thúc quy trình danh sách chờ, hạn đăng ký khi được mời và việc chờ không phải đăng ký thực tế; đối chiếu để thấy hạn đóng và hạn đề nghị phải được xác định theo quy định từng trường.
