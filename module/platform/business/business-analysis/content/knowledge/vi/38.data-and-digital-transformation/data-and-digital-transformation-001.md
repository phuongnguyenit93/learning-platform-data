# Phân tích nhu cầu báo cáo, phân tích dữ liệu và hỗ trợ quyết định

## 1. Từ một yêu cầu xem số liệu đến một quyết định

Trong phân tích nghiệp vụ (Business Analysis), yêu cầu “làm dashboard cho quy trình duyệt chi” chưa đủ để triển khai. BA cần làm rõ người dùng sẽ quyết định điều gì, số liệu nào giúp họ quyết định và số liệu được tính từ đâu. Biểu đồ đẹp nhưng mỗi bộ phận hiểu “thời gian xử lý” theo một cách khác nhau có thể dẫn đến quyết định sai.

Bài học này giúp bạn:

- Chuyển nhu cầu quản lý thành câu hỏi phân tích và yêu cầu báo cáo kiểm chứng được.
- Định nghĩa chỉ số, phạm vi dữ liệu và quy tắc tính nhất quán.
- Nhận diện sai lệch do dữ liệu thiếu, dữ liệu lặp hoặc cách chọn mẫu.
- Viết tiêu chí nghiệm thu và đề xuất hành động có căn cứ.

Ba loại nhu cầu thường đi cùng nhau nhưng không giống nhau:

| Nhu cầu | Câu hỏi chính | Sản phẩm phù hợp |
|---|---|---|
| Báo cáo vận hành | Hiện có gì cần xử lý? | Danh sách phiếu đang chờ, người phụ trách, tuổi chờ |
| Phân tích dữ liệu | Vấn đề tập trung ở đâu và có thể liên quan đến yếu tố nào? | Phân tích theo cấp duyệt, phòng ban, thời kỳ, trạng thái |
| Hỗ trợ quyết định | Với bằng chứng hiện có, nên làm gì và kiểm tra hiệu quả thế nào? | Khuyến nghị, giới hạn của bằng chứng, phương án thử và chỉ số theo dõi |

Báo cáo cho thấy hiện trạng. Phân tích tìm mẫu hình. Hỗ trợ quyết định nối bằng chứng với hành động, không chỉ thêm một trang biểu đồ.

## 2. Khảo sát theo quyết định, không bắt đầu bằng loại biểu đồ

Giả sử quản lý tài chính nói: “Tôi muốn xem thời gian chờ và tỷ lệ duyệt sai cấp.” BA nên hỏi theo chuỗi sau:

1. **Ai dùng và vào lúc nào?** Nhân viên điều phối cần xem trong ngày; chủ quy trình cần xem xu hướng theo tuần.
2. **Quyết định gì sẽ thay đổi?** Chuyển người xử lý phiếu tồn, sửa cấu hình định tuyến hay đào tạo lại người lập phiếu?
3. **Dấu hiệu nào dẫn đến hành động?** Có ngưỡng đã thống nhất hay cần thu thập đường cơ sở trước?
4. **Cần phân tích đến đâu?** Xem tổng thể, theo cấp duyệt, rồi mở được phiếu gốc để xác minh.
5. **Chấp nhận dữ liệu trễ bao lâu?** Báo cáo điều phối khác với báo cáo cuối tháng.
6. **Ai xác nhận ý nghĩa số liệu?** Chủ quy trình xác nhận nghiệp vụ; người phụ trách dữ liệu xác nhận cách trích xuất; người sử dụng xác nhận khả năng ra quyết định.

Một bản ghi nhu cầu ngắn có thể là:

| Thành phần | Nội dung cần chốt |
|---|---|
| Người dùng | Chủ quy trình duyệt chi |
| Quyết định | Ưu tiên xử lý tồn và xác định có cần sửa quy tắc định tuyến |
| Câu hỏi | Phiếu chờ ở đâu? Có bao nhiêu phiếu được chuyển sai cấp ngay lần đầu? |
| Mức chi tiết | Một phiếu; tổng hợp theo cấp duyệt và ngày |
| Thời điểm dữ liệu | Có mốc chốt và thời điểm làm mới hiển thị rõ |
| Khả năng truy vết | Từ chỉ số mở ra danh sách phiếu cấu thành chỉ số |
| Thành công | Người dùng đối chiếu được số tổng với phiếu gốc và biết cần xử lý nhóm nào |

Không tự biến một mong muốn như “duyệt nhanh hơn” thành mục tiêu số học. Mục tiêu giảm bao nhiêu, trong thời gian nào và có chấp nhận đánh đổi gì phải được người có trách nhiệm thống nhất.

## 3. Dùng quy tắc nghiệp vụ làm nền cho dữ liệu

Xét quy trình duyệt phiếu với số tiền tính bằng đồng Việt Nam. Dữ liệu trong bài là giả lập.

Thứ tự xử lý bắt buộc:

1. Kiểm tra số tiền là **số nguyên dương**. Số tiền không hợp lệ phải dừng ở bước kiểm tra, chưa chọn cấp duyệt.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả phiếu để bổ sung, **trước khi chọn cấp duyệt**.
3. Chỉ khi số tiền hợp lệ và đủ chứng từ mới chọn cấp:
   - Dưới 20.000.000 đồng: trưởng bộ phận.
   - Từ 20.000.000 đồng: giám đốc.

Đúng 20.000.000 đồng thuộc cấp giám đốc. Không làm tròn số thập phân thành số nguyên để vượt qua bước kiểm tra.

Đây không chỉ là logic xử lý giao dịch. Nó quyết định ý nghĩa của báo cáo:

- Phiếu bị chặn vì số tiền không hợp lệ không phải là phiếu đang chờ duyệt.
- Phiếu thiếu chứng từ chưa đủ điều kiện vào hàng chờ duyệt.
- Phiếu đủ điều kiện nhưng chuyển sai cấp vẫn phải xuất hiện trong mẫu đo sai cấp.
- Thời gian bổ sung chứng từ và thời gian chờ quyết định là hai khoảng khác nhau.

Nếu chỉ có hai mốc “tạo phiếu” và “đóng phiếu”, BA chưa thể tách thời gian chờ duyệt khỏi thời gian người lập bổ sung chứng từ. Cần yêu cầu ghi nhận thêm sự kiện, thay vì đặt tên một phép trừ chưa đúng là “thời gian chờ duyệt”.

## 4. Định nghĩa chỉ số bằng một hợp đồng rõ ràng

### 4.1. Chọn đơn vị đếm và tập phiếu

Đơn vị phân tích của báo cáo này là **một phiếu tại lần chuyển duyệt đầu tiên**. Mỗi phiếu chỉ xuất hiện một lần trong tập tính tỷ lệ sai cấp, kể cả sau đó được chuyển lại cho người khác.

Tập phiếu của một kỳ gồm các phiếu có lần chuyển duyệt đầu tiên trong khoảng từ thời điểm bắt đầu, bao gồm đầu kỳ, đến thời điểm kết thúc, không bao gồm cuối kỳ. Chỉ đưa vào tập này các phiếu có số tiền hợp lệ và đã đủ chứng từ khi chuyển.

Việc chuyển một phiếu không hợp lệ hoặc chưa đủ chứng từ là một lỗi kiểm soát riêng. Phải hiển thị và điều tra lỗi đó, không trộn vào chỉ số “sai cấp” vốn so sánh cấp duyệt của phiếu đủ điều kiện.

### 4.2. Tỷ lệ sai cấp lần đầu

```text
Cấp kỳ vọng = cấp suy ra từ số tiền tại lần chuyển duyệt đầu tiên
Sai cấp = cấp thực tế lần đầu khác cấp kỳ vọng

Tỷ lệ sai cấp lần đầu
= Số phiếu sai cấp trong tập kỳ / Tổng số phiếu trong tập kỳ × 100%
```

Phiếu đang chờ vẫn được tính vào mẫu này nếu đã biết cấp được chọn. Không cần đợi phiếu có quyết định mới xác định được việc định tuyến có sai hay không.

Nếu thiếu số tiền hoặc cấp thực tế, không tự kết luận “đúng cấp”. Đưa phiếu vào nhóm chưa xác định, công bố số lượng và nêu rõ cách nó ảnh hưởng đến mẫu tính. Nếu mẫu hợp lệ bằng 0, hiển thị “Không có dữ liệu”, không hiển thị 0%.

### 4.3. Thời gian chờ quyết định

Trong bài này, tên chỉ số được quy ước là **thời gian từ lần chuyển duyệt đầu tiên đến quyết định đầu tiên**, tính theo phút liên tục, không loại trừ giờ nghỉ.

```text
Thời gian chờ của phiếu đã có quyết định
= Thời điểm quyết định đầu tiên − Thời điểm chuyển duyệt đầu tiên

Thời gian chờ trung bình
= Tổng thời gian chờ của các phiếu đã có quyết định
  / Số phiếu đã có quyết định
```

Khoảng này bao gồm cả thời gian cần sửa việc chuyển sai cấp. Nó không phải thời gian người duyệt thực sự thao tác. Muốn đo “thời gian làm việc thực tế” cần dữ liệu khác.

Phiếu chưa có quyết định không có thời gian hoàn tất để đưa vào trung bình. Với phiếu đó, tính riêng:

```text
Tuổi chờ tại mốc chốt
= Mốc chốt dữ liệu − Thời điểm chuyển duyệt đầu tiên
```

Không gán thời gian chờ bằng 0 cho phiếu còn mở. Cũng không chỉ công bố trung bình mà giấu số phiếu tồn: một hàng chờ ngày càng tắc có thể bị che bởi các phiếu đơn giản đã hoàn tất nhanh.

### 4.4. Các điều khoản không được để ngầm

Mỗi chỉ số cần có tên, mục đích, công thức, đơn vị, tập phiếu, mốc thời gian, chiều phân tích, nguồn và chủ sở hữu định nghĩa. Ngoài ra cần chốt:

- Dùng múi giờ nào và tính phút liên tục hay theo lịch làm việc?
- Báo cáo phản ánh ảnh chụp tại mốc chốt hay tự cập nhật kết quả mới?
- Xử lý phiếu hủy, sửa số tiền, mở lại, thiếu sự kiện ra sao?
- Quy tắc cấp duyệt có phiên bản nào hiệu lực tại thời điểm chuyển?
- Số liệu được làm tròn khi hiển thị hay ngay trong phép tính?

Với quy trình có phiếu mở lại, cần quyết định đo theo phiếu hay theo từng vòng duyệt. Không đổi đơn vị đếm giữa tử số và mẫu số.

## 5. Xác định nguồn, mức chi tiết và chất lượng dữ liệu

BA không nhất thiết tự thiết kế toàn bộ kho dữ liệu, nhưng phải mô tả đủ để nhóm triển khai không phải đoán.

| Dữ liệu tối thiểu | Mục đích |
|---|---|
| Mã phiếu duy nhất | Đếm phiếu và mở bản ghi gốc |
| Số tiền, đơn vị tiền, phiên bản phiếu | Kiểm tra điều kiện và suy cấp kỳ vọng |
| Kết quả kiểm tra số tiền | Phân biệt bị chặn với đang xử lý |
| Mốc yêu cầu và hoàn tất bổ sung chứng từ | Tách thời gian bổ sung khỏi chờ duyệt |
| Mã sự kiện, loại sự kiện, thời điểm nghiệp vụ | Xác định các lần chuyển và quyết định |
| Cấp duyệt được chọn tại lần chuyển đầu | Đo sai cấp mà không bị trạng thái hiện tại ghi đè |
| Phiên bản quy tắc và thời điểm hiệu lực | Đối chiếu đúng quy tắc lịch sử |
| Thời điểm dữ liệu được nạp | Nhận biết độ trễ của báo cáo |

Một phiếu có thể có nhiều sự kiện và nhiều chứng từ. Nếu nối trực tiếp tất cả các bảng rồi đếm dòng, một phiếu có hai chứng từ và ba sự kiện có thể thành sáu dòng. Vì vậy cần chọn đúng sự kiện đầu tiên và tổng hợp về một dòng mỗi phiếu trước khi tính chỉ số.

Các kiểm tra chất lượng cần có:

- Mã phiếu và mã sự kiện không bị lặp ngoài quy ước; bản ghi lặp không làm tăng số phiếu.
- Không có quyết định trước lần chuyển duyệt tương ứng. Khoảng thời gian âm phải được gắn cờ, không lấy trị tuyệt đối.
- Không có lần chuyển duyệt trước khi số tiền hợp lệ và chứng từ đầy đủ.
- Không có cấp duyệt ngoài danh mục.
- Tổng số phiếu phải đối chiếu được với danh sách chi tiết sau cùng bộ lọc.
- Dữ liệu đến muộn phải có chính sách cập nhật lại kỳ cũ hoặc giữ ảnh chụp, không âm thầm thay đổi ý nghĩa báo cáo.

Đối với thông tin chi tiêu, chỉ hiển thị trường cần cho quyết định. Báo cáo tổng hợp không đồng nghĩa mọi người đều được xem nội dung chứng từ. Quyền mở phiếu gốc và xuất dữ liệu phải phù hợp với vai trò.

## 6. Bài thực hành: thiết kế báo cáo duyệt chi

### 6.1. Đề bài

Chủ quy trình muốn xem báo cáo tại **11:00 ngày 15/04/2026**. Tất cả giờ trong bảng cùng ngày, múi giờ UTC+7; tính phút liên tục. Kỳ báo cáo lần chuyển duyệt đầu tiên là **[09:00, 11:00)**.

Số tiền trong bảng có đơn vị đồng; dấu chấm trong giá trị `12000000.5` là dấu thập phân. Dấu “—” là không có sự kiện. Với phiếu thiếu chứng từ, cột “Đủ chứng từ lúc” ghi thời điểm bổ sung xong, không phải thời điểm gửi yêu cầu bổ sung.

| Phiếu | Số tiền | Gửi phiếu lúc | Đủ chứng từ lúc | Chuyển duyệt lần đầu lúc | Cấp được chọn lần đầu | Quyết định lúc |
|---|---:|---|---|---|---|---|
| P01 | 12000000 | 09:00 | 09:00 | 09:00 | Trưởng bộ phận | 09:30 |
| P02 | 20000000 | 09:10 | 09:10 | 09:10 | Trưởng bộ phận | 10:10 |
| P03 | 25000000 | 08:50 | 09:40 | 09:40 | Giám đốc | 10:40 |
| P04 | 0 | 09:05 | 09:05 | — | — | — |
| P05 | 12000000.5 | 09:15 | 09:15 | — | — | — |
| P06 | 19999999 | 09:20 | 09:20 | 09:20 | Giám đốc | 09:40 |
| P07 | 30000000 | 09:30 | 09:30 | 09:30 | Giám đốc | — |
| P08 | 15000000 | 09:00 | — | — | — | — |

Thông tin bổ sung:

- P03 bị trả để bổ sung chứng từ ngay lúc gửi 08:50; sau khi bổ sung đủ lúc 09:40 mới được chuyển duyệt.
- P08 bị trả để bổ sung chứng từ lúc 09:00 và chưa bổ sung đủ tại mốc chốt.
- P04 và P05 bị chặn ngay ở bước kiểm tra số tiền.
- Không có phiếu hủy, sửa số tiền, sự kiện lặp hoặc vòng duyệt thứ hai. Các phiếu đã có quyết định không mở lại.
- Các mốc quyết định trong bảng là quyết định đầu tiên. Dù chọn sai cấp lần đầu, vẫn dùng mốc chuyển lần đầu để tính thời gian chờ theo định nghĩa của bài.

Hãy thực hiện:

1. Xác định tập phiếu của báo cáo và cấp kỳ vọng của từng phiếu trong tập.
2. Tính tỷ lệ sai cấp lần đầu, thời gian chờ trung bình của phiếu đã có quyết định và tuổi chờ của phiếu còn mở.
3. Viết ba nhận xét tách biệt giữa điều đã thấy, giả thuyết cần kiểm tra và hành động đề xuất.
4. Đề xuất bố cục báo cáo và ít nhất bốn tiêu chí nghiệm thu.

Hãy làm bài trước khi đọc phần tự đối chiếu.

### 6.2. Tự đối chiếu

Tập báo cáo gồm **P01, P02, P03, P06, P07**, tổng cộng năm phiếu. P03 thuộc kỳ vì lần chuyển đầu diễn ra lúc 09:40, dù phiếu được gửi trước 09:00.

P04 không có số tiền dương; P05 không có số tiền nguyên. Cả hai bị chặn trước việc chọn cấp. P08 có số tiền hợp lệ nhưng chưa đủ chứng từ nên chưa vào hàng chờ duyệt.

| Phiếu trong tập | Cấp kỳ vọng | Sai cấp lần đầu? | Chờ đến quyết định | Tuổi chờ nếu còn mở |
|---|---|---|---:|---:|
| P01 | Trưởng bộ phận | Không | 30 phút | — |
| P02 | Giám đốc | Có | 60 phút | — |
| P03 | Giám đốc | Không | 60 phút | — |
| P06 | Trưởng bộ phận | Có | 20 phút | — |
| P07 | Giám đốc | Không | — | 90 phút |

Kết quả:

- Tỷ lệ sai cấp: **2 / 5 = 40%**. P07 vẫn nằm trong mẫu vì đã xác định được cấp được chọn lần đầu.
- Bốn phiếu đã có quyết định: tổng thời gian chờ **170 phút**, trung bình **42,5 phút**.
- Một phiếu đang chờ: P07, tuổi chờ **90 phút** tại 11:00.
- P03 mất **50 phút** để bổ sung chứng từ, từ 08:50 đến 09:40. Khoảng này không cộng vào 60 phút chờ duyệt.

Ba câu nhận xét đúng mức bằng chứng:

- **Quan sát:** Có hai phiếu chuyển sai cấp trong năm phiếu; một trường hợp đúng tại mốc 20 triệu, một trường hợp ngay dưới mốc này.
- **Giả thuyết:** Có thể cấu hình điều kiện biên hoặc thao tác chọn cấp chưa đúng. Tám phiếu giả lập chưa chứng minh nguyên nhân.
- **Đề xuất:** Đối chiếu quy tắc cấu hình và nhật ký chọn cấp của P02, P06; đồng thời kiểm tra người phụ trách P07. Không bỏ bước chứng từ để cải thiện chỉ số.

Không thể từ dữ liệu này khẳng định “giám đốc gây chậm” hay “sai cấp làm tăng thời gian chờ”. Số mẫu nhỏ, có phiếu còn mở và chưa có thông tin khối lượng công việc hoặc lý do xử lý.

## 7. Chuyển phân tích thành đặc tả và nghiệm thu

### 7.1. Bố cục báo cáo tối thiểu

Một báo cáo phục vụ đúng quyết định có thể gồm:

1. **Phạm vi:** kỳ chuyển duyệt, mốc chốt, múi giờ và lần làm mới.
2. **Chỉ số:** số phiếu trong tập; số và tỷ lệ sai cấp; số phiếu đã có quyết định và thời gian chờ trung bình; số phiếu còn mở và tuổi chờ lớn nhất.
3. **Danh sách hành động:** phiếu đang chờ, người phụ trách, cấp kỳ vọng, cấp thực tế, tuổi chờ.
4. **Danh sách đối chiếu:** các phiếu sai cấp và lý do xác định, kèm liên kết phiếu gốc nếu người xem có quyền.
5. **Cảnh báo dữ liệu:** thiếu trường, sự kiện bất thường và độ trễ nguồn.

Nếu cần phân tích xu hướng, chọn chiều theo câu hỏi: cấp duyệt, phòng ban hoặc ngày chuyển đầu. Luôn hiển thị số phiếu bên cạnh tỷ lệ. Một tỷ lệ từ hai phiếu không có độ tin cậy giống tỷ lệ từ hàng nghìn phiếu.

### 7.2. Ví dụ yêu cầu kiểm chứng được

> Khi chủ quy trình chọn kỳ và mốc chốt, hệ thống hiển thị tập phiếu theo lần chuyển duyệt đầu tiên, tính chỉ số theo định nghĩa đã phê duyệt và cho phép xem các phiếu cấu thành từng chỉ số trong phạm vi quyền truy cập.

Tránh yêu cầu như “báo cáo chính xác, đẹp và nhanh”. Cần chuyển thành các điều kiện quan sát được:

| Tiêu chí nghiệm thu | Kết quả kỳ vọng |
|---|---|
| Dùng bộ dữ liệu tại mục 6 và mốc chốt 11:00 | Năm phiếu trong tập; sai cấp 2/5; trung bình 42,5 phút trên bốn phiếu hoàn tất; một phiếu mở tuổi chờ 90 phút |
| Phiếu có số tiền đúng 20.000.000 đồng, hợp lệ và đủ chứng từ | Cấp kỳ vọng là giám đốc |
| Số tiền không nguyên dương | Không xuất hiện trong hàng chờ duyệt; nếu có sự kiện chuyển thì báo lỗi kiểm soát |
| Số tiền hợp lệ nhưng thiếu chứng từ | Chưa chọn cấp; không đưa thời gian bổ sung vào thời gian chờ duyệt |
| Không có phiếu đủ điều kiện trong kỳ | Hiển thị “Không có dữ liệu” cho tỷ lệ và trung bình |
| Người xem không có quyền đọc chứng từ | Không mở hoặc xuất nội dung chứng từ qua báo cáo |

Độ trễ dữ liệu, thời gian phản hồi, định dạng xuất và quyền truy cập cũng phải có tiêu chí đo được. BA cần thương lượng giá trị cụ thể theo nhu cầu sử dụng và khả năng nguồn, không tự cam kết một tần suất cập nhật.

## 8. Đóng vòng hỗ trợ quyết định

Sau khi phát hiện vấn đề, BA ghi lại: bằng chứng nào đã thấy, giả thuyết nào chưa kiểm chứng, ai chịu trách nhiệm hành động và đo lại vào thời điểm nào.

Ví dụ, nếu xác minh được cấu hình sai ở điều kiện biên:

- Sửa đúng quy tắc đã được phê duyệt, không thay quyền duyệt chỉ để làm đẹp báo cáo.
- Chạy kiểm thử với số tiền không hợp lệ, thiếu chứng từ và các giá trị dưới, đúng, trên 20 triệu.
- Đo lại tỷ lệ sai cấp bằng cùng định nghĩa; theo dõi cả số phiếu, thời gian chờ và tồn đọng.
- So sánh các kỳ có cơ cấu công việc tương đương; ghi nhận những thay đổi khác như số nhân sự hoặc khối lượng phiếu.
- Không tuyên bố tác động nhân quả chỉ vì hai chỉ số cùng giảm.

Giá trị của BA không nằm ở số lượng biểu đồ. Nó nằm ở việc người dùng hiểu số liệu đang nói gì, biết điều gì chưa thể kết luận và có đủ bằng chứng để chọn bước tiếp theo.
