# Làm rõ câu hỏi nghiệp vụ trước khi lựa chọn kỹ thuật phân tích

## Mục tiêu

Sau bài học, bạn có thể chuyển một yêu cầu như “làm dashboard” hoặc “dùng AI để duyệt nhanh hơn” thành câu hỏi có thể trả lời bằng dữ liệu; thống nhất cách đo; và chọn kỹ thuật phân tích vừa đủ để hỗ trợ quyết định.

Trong phân tích nghiệp vụ (BA), một biểu đồ đẹp chưa chắc giúp thay đổi quy trình. Người phân tích cần biết ai sẽ quyết định điều gì, dựa vào kết quả nào và dữ liệu có đủ tin cậy hay không.

## 1. Bắt đầu từ quyết định, không từ công cụ

Một trưởng phòng đề nghị:

> “Hãy phân tích phiếu đề nghị thanh toán để biết có nên tự động hóa cấp duyệt không.”

Yêu cầu này còn thiếu ít nhất ba điều:

- **Vấn đề cần cải thiện:** chờ lâu, chọn sai cấp hay nhập thiếu chứng từ?
- **Quyết định cần đưa ra:** sửa quy tắc định tuyến, thay cách phân công hay chỉ bổ sung bước kiểm tra đầu vào?
- **Bằng chứng chấp nhận được:** chỉ số nào cho thấy vấn đề đáng xử lý và thay đổi có hiệu quả?

Nếu bắt đầu ngay bằng mô hình dự báo, nhóm có thể dự báo rất tốt một thời gian chờ đang được tính sai. Nếu bắt đầu ngay bằng dashboard, nhóm có thể đưa phiếu chưa đủ chứng từ vào cùng tập với phiếu đang chờ duyệt, rồi quy trách nhiệm sai cho người duyệt.

BA cần nối ba lớp:

**Mục tiêu kinh doanh → quyết định cụ thể → câu hỏi dữ liệu.**

Ví dụ:

| Lớp | Phát biểu rõ hơn |
|---|---|
| Mục tiêu | Giảm thời gian chờ duyệt mà không tăng lỗi phân cấp |
| Quyết định | Có ưu tiên sửa bước chọn cấp duyệt trong đợt thay đổi tiếp theo không? |
| Câu hỏi dữ liệu | Trong các phiếu đủ điều kiện duyệt, bao nhiêu phiếu được chuyển sai cấp lần đầu và thời gian chờ đến đúng người duyệt là bao lâu? |

Câu hỏi cuối đã xác định được đối tượng, lỗi cần đếm và khoảng thời gian cần đo. Nó chưa mặc định rằng tự động hóa là giải pháp tốt nhất.

## 2. Khung làm rõ câu hỏi nghiệp vụ

Trước khi chọn kỹ thuật, BA có thể ghi một bản mô tả ngắn theo sáu thành phần sau.

| Thành phần | Cần thống nhất | Ví dụ |
|---|---|---|
| Người sử dụng kết quả | Ai có quyền ra quyết định và thực hiện thay đổi? | Chủ quy trình thanh toán |
| Quyết định | Hành động nào có thể thay đổi sau phân tích? | Ưu tiên sửa định tuyến hay bổ sung nhân sự duyệt |
| Phạm vi | Đơn vị phân tích, tập được tính, thời kỳ và ngoại lệ | Một phiếu; chỉ phiếu đủ điều kiện; một tháng đã chốt |
| Chỉ số | Công thức, đơn vị, mốc bắt đầu và kết thúc | Phút chờ từ đủ điều kiện đến đúng cấp bắt đầu xử lý |
| Dữ liệu | Nguồn, khóa liên kết, trường cần có, hạn chế | Mã phiếu, số tiền, trạng thái chứng từ, nhật ký chuyển cấp |
| Tiêu chí hành động | Kết quả nào dẫn đến hành động nào? | Chủ quy trình thống nhất trước ngưỡng lỗi cần ưu tiên sửa |

Không tự đặt mục tiêu hay ngưỡng phê duyệt thay người có thẩm quyền. Khi chưa có ngưỡng, có thể phân tích hiện trạng để đề xuất cơ sở thảo luận, nhưng phải ghi “chưa thống nhất tiêu chí quyết định”.

Một mẫu câu hữu ích:

> Để **[người ra quyết định]** quyết định **[hành động]**, cần biết **[đại lượng/câu hỏi]** trên **[đối tượng, thời kỳ]**, đo bằng **[định nghĩa]**, với các giới hạn **[dữ liệu, ngoại lệ]**.

### Những câu hỏi nên hỏi trong buổi khảo sát

- “Nếu kết quả cao hoặc thấp, anh/chị sẽ làm gì khác?”
- “Một dòng dữ liệu đại diện cho một phiếu, một lần gửi hay một lần chuyển cấp?”
- “Phiếu bị trả bổ sung chứng từ có được tính là đang chờ người duyệt không?”
- “Muốn đo sai cấp lần đầu hay sai cấp tại bất kỳ lần chuyển nào?”
- “Phiếu chưa được xử lý khi chốt số liệu sẽ xuất hiện ở đâu?”
- “Có thể đối chiếu kết quả với một số phiếu và lịch sử xử lý thực tế không?”

Câu trả lời giúp ngăn một lỗi thường gặp: cùng tên chỉ số nhưng mỗi phòng hiểu một cách.

## 3. Thống nhất quy tắc trước khi định nghĩa chỉ số

Với tình huống thanh toán giả lập trong bài này, quy tắc phải được xét đúng thứ tự:

1. **Kiểm tra số tiền là số nguyên dương.** Không đạt thì yêu cầu sửa dữ liệu, chưa chọn cấp duyệt.
2. Số tiền hợp lệ nhưng **thiếu chứng từ** thì trả lại để bổ sung, chưa chọn cấp duyệt.
3. Chỉ khi số tiền hợp lệ và đủ chứng từ mới chọn cấp:
   - Dưới **20.000.000 đồng**: trưởng bộ phận.
   - Từ **20.000.000 đồng**: giám đốc.

Phiếu đúng 20.000.000 đồng thuộc giám đốc. Không được chỉ xét ngưỡng tiền rồi bỏ qua điều kiện đầu vào.

Quy tắc này có thể được mô tả bằng bảng quyết định DMN; luồng trả bổ sung và luồng duyệt có thể được mô hình hóa bằng BPMN. Hai cách biểu diễn giúp làm rõ nghiệp vụ trước khi truy vấn dữ liệu, không thay thế việc thống nhất ý nghĩa chỉ số.

### Hai chỉ số cho câu hỏi đang xét

**Thời gian chờ duyệt của một phiếu**

```text
Thời gian chờ =
thời điểm đúng cấp duyệt bắt đầu xử lý
- thời điểm phiếu trở nên đủ điều kiện duyệt
```

Trong bài này, đo bằng phút thời gian liên tục. Đây không phải thời gian thực hiện thao tác duyệt và không phải toàn bộ thời gian từ lúc nộp phiếu. Nếu doanh nghiệp muốn đo giờ làm việc, phải có lịch làm việc và quy tắc ngày nghỉ riêng.

Nếu phiếu từng thiếu chứng từ, mốc đủ điều kiện là lúc hoàn tất bổ sung và đáp ứng mọi điều kiện, không phải lần gửi đầu. Nếu phiếu bị thay đổi nội dung sau đó, cần thống nhất cách xác định một lượt duyệt mới trước khi tính.

**Tỷ lệ sai cấp lần đầu**

```text
Tỷ lệ sai cấp lần đầu =
số phiếu đủ điều kiện có cấp được chọn lần đầu khác cấp theo quy tắc
/ số phiếu đủ điều kiện đã được chọn cấp lần đầu
× 100%
```

Đây là chỉ số ở cấp **phiếu**, không phải cấp sự kiện chuyển. Một phiếu có nhiều lần chuyển không được nhân lên thành nhiều phiếu trong mẫu số.

Cần tách các trường hợp khác:

- Chuyển cấp khi chưa đủ chứng từ: **vi phạm điều kiện vào luồng duyệt**, báo riêng.
- Đủ điều kiện nhưng chưa được chọn cấp: theo dõi tồn đọng chưa định tuyến, không âm thầm coi là đúng cấp.
- Đã chọn cấp nhưng đúng người chưa bắt đầu xử lý: thời gian chờ còn mở. Báo số phiếu và tuổi chờ tại thời điểm chốt, không gán thời gian bằng 0.
- Thiếu nhật ký: chưa đủ bằng chứng tính, không mặc định là không có lỗi.

## 4. Từ câu hỏi đến kỹ thuật phù hợp

| Câu hỏi | Cách phân tích khởi đầu | Điều chưa được phép kết luận |
|---|---|---|
| Bao nhiêu phiếu sai cấp? | Đối chiếu quy tắc với dữ liệu, đếm và tính tỷ lệ | Chưa biết nguyên nhân gây sai |
| Phiếu chờ bao lâu, nhóm nào chờ nhiều? | Thống kê mô tả, trung vị, phân bố và phân nhóm | Trung bình thấp không bảo đảm mọi phiếu đều nhanh |
| Sai cấp thường xuất hiện ở đâu? | Phân tích nhật ký, đối chiếu BPMN, kiểm tra mẫu với người vận hành | Nhóm có tỷ lệ cao chưa chắc là nguyên nhân |
| Phiếu nào có nguy cơ chờ lâu? | Dự báo, nếu có đủ lịch sử và có hành động can thiệp rõ | Dự báo tốt chưa chứng minh can thiệp sẽ có ích |
| Thay đổi nào giúp giảm chờ? | So sánh phương án, thí điểm và đo sau thay đổi | So sánh trước/sau đơn giản chưa chứng minh quan hệ nhân quả |

Với câu hỏi hiện trạng về sai cấp, kiểm tra quy tắc và tổng hợp bằng SQL hoặc bảng tính thường đã đủ. Chưa có lý do chọn học máy khi kết quả mong muốn được xác định trực tiếp bằng điều kiện số tiền và chứng từ.

Nếu nhật ký không ghi thời điểm đúng người bắt đầu xử lý, BA nên nêu khoảng trống dữ liệu và yêu cầu bổ sung sự kiện. Không dùng thời điểm chọn cấp thay thế rồi vẫn gọi đó là “thời gian chờ duyệt”.

Đối với phân tích trước/sau thay đổi, cần kiểm tra sự khác nhau về số lượng phiếu, giá trị, mức đủ chứng từ và nguồn lực duyệt. Một tháng ít phiếu có thể nhanh hơn mà không phải do giải pháp mới.

## 5. Bài thực hành: làm rõ một yêu cầu “dùng AI”

### Đề bài

Chủ quy trình nói:

> “Tôi muốn dùng AI vì duyệt phiếu chậm. Hãy cho biết có nên ưu tiên tự động chọn cấp duyệt.”

Dùng đúng quy tắc tại mục 3. Bảng dưới là dữ liệu giả lập; mọi thời điểm đều trong ngày **01/06/2026**, cùng múi giờ. “Đủ” nghĩa là chứng từ đã được kiểm tra đầy đủ tại mốc đủ điều kiện. Tất cả số tiền được lưu dưới dạng số nguyên, đơn vị đồng. Dấu “—” nghĩa là không phát sinh sự kiện trong tình huống này, không phải bằng 0.

| Phiếu | Số tiền | Chứng từ | Lúc đủ điều kiện | Cấp chọn lần đầu | Lúc đúng cấp bắt đầu xử lý |
|---|---:|---|---|---|---|
| P01 | 15.000.000 | Đủ | 09:00 | Trưởng bộ phận | 09:12 |
| P02 | 20.000.000 | Đủ | 09:05 | Trưởng bộ phận | 09:35 |
| P03 | 25.000.000 | Đủ | 09:10 | Giám đốc | 09:28 |
| P04 | 18.000.000 | Thiếu | — | Trưởng bộ phận | — |
| P05 | -1.000.000 | Đủ | — | — | — |
| P06 | 10.000.000 | Đủ | 09:20 | Trưởng bộ phận | 09:30 |
| P07 | 19.000.000 | Đủ | 09:25 | Giám đốc | 09:45 |

Với P02 và P07, nhật ký xác nhận đã chuyển lại đúng cấp trước khi đúng cấp bắt đầu xử lý. Không có phiếu đủ điều kiện nào còn chờ mở khi chốt bảng.

**Nhiệm vụ**

1. Viết lại yêu cầu thành một câu hỏi có thể trả lời bằng dữ liệu và nêu người ra quyết định.
2. Xác định tập phiếu được dùng tính hai chỉ số; giải thích cách xử lý P04 và P05.
3. Tính thời gian chờ từng phiếu được tính, thời gian chờ trung bình và tỷ lệ sai cấp lần đầu.
4. Chọn kỹ thuật đầu tiên. Nêu một kết luận có thể rút ra và một kết luận chưa đủ bằng chứng.
5. Nêu thông tin cần bổ sung trước khi đề xuất triển khai rộng.

### Tự đối chiếu

**Câu hỏi có thể kiểm chứng**

“Để chủ quy trình quyết định có ưu tiên sửa bước chọn cấp hay không, cần biết tỷ lệ sai cấp lần đầu và thời gian chờ đến đúng cấp bắt đầu xử lý của các phiếu đủ điều kiện trong kỳ khảo sát; đồng thời tách phiếu bị đưa vào luồng khi chưa đủ điều kiện.”

**Tập tính và kết quả**

| Phiếu đủ điều kiện | Cấp đúng | Chờ, phút | Sai cấp lần đầu? |
|---|---|---:|---|
| P01 | Trưởng bộ phận | 12 | Không |
| P02 | Giám đốc | 30 | Có |
| P03 | Giám đốc | 18 | Không |
| P06 | Trưởng bộ phận | 10 | Không |
| P07 | Trưởng bộ phận | 20 | Có |

- Tổng thời gian chờ: **90 phút**; trung bình: **90 / 5 = 18 phút/phiếu**.
- Có **2/5 phiếu** sai cấp lần đầu, tương ứng **40%**.
- P04 phải được trả bổ sung trước khi chọn cấp. Ghi nhận riêng **1 phiếu vào luồng sai điều kiện**, không đưa vào hai chỉ số của tập đủ điều kiện.
- P05 có số tiền âm nên chưa đạt bước kiểm tra đầu tiên. Yêu cầu sửa số tiền; không chọn cấp theo giá trị âm.

Kỹ thuật khởi đầu là đối chiếu bảng quy tắc rồi thống kê mô tả. Dữ liệu cho thấy lỗi định tuyến tồn tại trong mẫu, nhưng chưa chứng minh lỗi đó gây toàn bộ thời gian chờ. Không suy ra mức tiết kiệm thời gian nếu tự động hóa chỉ từ hai phiếu sai cấp.

Trước khi triển khai rộng, cần kiểm tra mẫu lớn và đại diện hơn, thời gian sửa định tuyến, tải công việc của người duyệt, chi phí thay đổi và tiêu chí nghiệm thu. Có thể đề xuất thí điểm cơ chế kiểm tra đầu vào và định tuyến theo quy tắc, rồi đo lại bằng cùng định nghĩa chỉ số. Chưa có bằng chứng cần một mô hình AI.

## 6. Sản phẩm bàn giao tối thiểu của BA

Trước khi chuyển sang phân tích hoặc xây dựng báo cáo, bản thống nhất cần có:

- Một câu hỏi nghiệp vụ gắn với người ra quyết định và hành động.
- Phạm vi và đơn vị phân tích rõ ràng.
- Định nghĩa chỉ số, quy tắc xét điều kiện và các trường hợp loại trừ.
- Danh sách dữ liệu cần thiết, nguồn và cách đối chiếu với phiếu gốc.
- Kỹ thuật được chọn cùng lý do, giới hạn kết luận và tiêu chí quyết định còn phải xác nhận.

**Điểm chốt:** chọn kỹ thuật sau khi đã thống nhất câu hỏi. Một phép đếm đúng tập và đúng quy tắc có giá trị hơn một mô hình phức tạp trả lời nhầm vấn đề.
