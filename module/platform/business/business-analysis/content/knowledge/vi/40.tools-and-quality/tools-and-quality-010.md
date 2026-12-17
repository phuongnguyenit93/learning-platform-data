# Tổng kết bài học và cải tiến bộ công cụ, biểu mẫu của nhóm

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Tổ chức một buổi tổng kết dựa trên bằng chứng thay vì chỉ ghi nhận cảm xúc.
- Chuyển một vấn đề lặp lại thành đề xuất cải tiến có người phụ trách, phạm vi thử nghiệm và tiêu chí thành công.
- Sửa biểu mẫu hoặc cách dùng công cụ mà vẫn giữ được quy tắc nghiệp vụ, dấu vết quyết định và quyền truy cập phù hợp.
- Đánh giá kết quả thử nghiệm trước khi đưa thay đổi thành chuẩn dùng chung.

Trong công việc Business Analysis, bộ công cụ của nhóm gồm cả công cụ số và cách làm: hướng dẫn phỏng vấn, danh mục yêu cầu, sơ đồ BPMN, bảng quyết định, tiêu chí nghiệm thu, bảng đối soát, nhật ký quyết định và biểu mẫu đánh giá giá trị. Bài này tập trung vào cách cải tiến những tài sản đó sau một đợt công việc. Không cần mua công cụ mới mới có thể cải tiến.

> Một cải tiến chỉ được coi là khép vòng khi nhóm đã kiểm tra tác dụng của nó trong công việc thực tế. Hoàn thành biên bản tổng kết hoặc phát hành biểu mẫu mới chưa chứng minh được hiệu quả.

## 1. Phân biệt bài học, hành động và tiêu chuẩn mới

Bốn loại đầu ra này thường bị trộn lẫn:

| Loại đầu ra | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Phát hiện | Điều gì đã xảy ra, có bằng chứng nào? | Trong 40 phiếu đủ điều kiện, 6 phiếu được chuyển sai cấp ở lần định tuyến đầu |
| Bài học | Điều gì giải thích vấn đề và có thể áp dụng lại? | Mô tả ngưỡng bằng lời dễ bỏ sót giá trị đúng bằng ngưỡng; cần thể hiện điều kiện và ví dụ biên |
| Hành động cải tiến | Nhóm sẽ thử thay đổi gì, ai chịu trách nhiệm? | BA sửa phần kiểm tra điều kiện và bổ sung bộ ca kiểm tra cho biểu mẫu |
| Tiêu chuẩn mới | Điều gì đã được kiểm chứng và chính thức áp dụng? | Phiên bản được chủ quy trình chấp thuận, có kết quả thử nghiệm đạt yêu cầu và ngày hiệu lực |

“Cần trao đổi rõ hơn” chưa phải một hành động có thể theo dõi. “Thêm nhiều trường vào biểu mẫu” cũng chưa phải bài học, vì có thể làm người dùng mất thời gian mà không giải quyết nguyên nhân.

Một chuỗi cải tiến đầy đủ có dạng:

```text
Bằng chứng → Vấn đề → Giả thuyết nguyên nhân
→ Thay đổi nhỏ → Thử nghiệm → Đo kết quả
→ Chuẩn hóa, điều chỉnh hoặc dừng
```

Bài học có thể là giữ lại một cách làm tốt. Ví dụ, bảng thuật ngữ chung đã giảm việc các nhóm dùng hai tên cho cùng một trạng thái. Không cần biến mọi buổi tổng kết thành danh sách lỗi.

## 2. Chuẩn bị bằng chứng và giới hạn phạm vi

### 2.1. Chọn một đơn vị tổng kết cụ thể

Có thể tổng kết sau một đợt khảo sát, vòng nghiệm thu, lần bàn giao tích hợp hoặc giai đoạn thử nghiệm. Đặt câu hỏi hẹp, chẳng hạn:

> Trong đợt thử nghiệm quy trình duyệt phiếu, biểu mẫu đặc tả và bộ ca nghiệm thu đã giúp hoặc cản trở việc định tuyến đúng như thế nào?

Câu hỏi này dễ tạo hành động hơn “Làm sao nâng cao chất lượng BA toàn công ty?”.

### 2.2. Thu thập vừa đủ

| Nguồn | Thông tin hữu ích | Cách sử dụng |
|---|---|---|
| Yêu cầu và lịch sử thay đổi | Điều kiện bị sửa, lý do, người xác nhận | Tìm điểm mơ hồ và chỗ mất dấu quyết định |
| Kết quả rà soát, nghiệm thu | Ca thất bại, điều kiện bỏ sót, bước phải làm lại | Xác định nội dung cần bổ sung vào mẫu hoặc checklist |
| Nhật ký vận hành | Mốc thời gian, tuyến xử lý, số lần trả lại | Đo vấn đề thay vì ước lượng theo trí nhớ |
| Phỏng vấn ngắn người sử dụng | Trường khó hiểu, thao tác lặp, thông tin phải nhập lại | Hiểu nguyên nhân phía sau số liệu |
| Phiên bản biểu mẫu thực sự được dùng | Nội dung và ngày hiệu lực | Tránh đánh giá nhầm mẫu mới bằng dữ liệu của mẫu cũ |

Chỉ lấy hồ sơ cần cho vấn đề đang xét. Khi chia sẻ ví dụ, dùng mã giả hoặc che thông tin cá nhân, tài chính không cần thiết. Không sao chép toàn bộ hồ sơ nhạy cảm vào kho biểu mẫu.

Với mỗi phát hiện, ghi rõ: phạm vi, khoảng quan sát, mẫu số, nguồn và phần chưa biết. “Có 6 phiếu sai cấp” thiếu ngữ cảnh; “6 trên 40 phiếu đủ điều kiện trong cửa sổ quan sát, tính lần định tuyến đầu” cho phép người khác kiểm tra.

## 3. Tổ chức buổi tổng kết để tạo được quyết định

Một buổi 45 phút có thể vận hành như sau:

| Thời lượng | Hoạt động | Đầu ra |
|---|---|---|
| 5 phút | Chốt phạm vi, mục tiêu và nguyên tắc trao đổi | Một câu hỏi trọng tâm; không quy lỗi cá nhân |
| 10 phút | Trình bày sự kiện và điểm làm tốt | Danh sách bằng chứng, tách khỏi nhận định |
| 10 phút | Tìm nguyên nhân có thể kiểm chứng | Một hoặc hai giả thuyết ưu tiên |
| 10 phút | Chọn thay đổi nhỏ và thiết kế thử nghiệm | Đề xuất cải tiến, người phụ trách, tiêu chí đo |
| 10 phút | Chốt quyết định và lịch xem lại | Danh sách việc có hạn, trạng thái và người quyết định |

Đây là khung tham khảo, không phải thời lượng bắt buộc. Nếu chưa có dữ liệu, đầu ra hợp lý có thể là một nhiệm vụ thu thập bằng chứng, chưa phải sửa mẫu ngay.

### Vai trò cần có

- **Người điều phối:** giữ cuộc trao đổi trong phạm vi, tách sự kiện với suy đoán.
- **BA hoặc người quản lý tài sản dùng chung:** ghi bài học, tác động đến đặc tả, biểu mẫu và liên kết liên quan.
- **Người sử dụng trực tiếp:** xác nhận cách làm thực tế và chi phí thao tác.
- **Người kiểm thử hoặc rà soát độc lập:** kiểm tra khả năng tái hiện và tiêu chí đạt.
- **Chủ quy trình:** quyết định việc thay đổi cách vận hành trong phạm vi trách nhiệm.

Một người có thể giữ nhiều vai trò trong nhóm nhỏ. Tuy vậy, không nên để người sửa tự xác nhận mọi kết quả rồi tự công bố một thay đổi có ảnh hưởng lớn.

### Các câu hỏi hữu ích

1. Điều gì giúp công việc đi nhanh hoặc đúng hơn? Có nên giữ nguyên không?
2. Vấn đề nào lặp lại, ảnh hưởng đến ai, xảy ra ở bước nào?
3. Bằng chứng nào ủng hộ hoặc bác bỏ giả thuyết nguyên nhân?
4. Nếu sửa biểu mẫu, hành vi nào của người dùng sẽ thay đổi?
5. Cần thấy kết quả gì để tiếp tục, điều chỉnh hoặc dừng thử nghiệm?

Không dùng số lượng ý kiến đồng tình làm bằng chứng duy nhất về nguyên nhân.

## 4. Chẩn đoán trước khi thêm công cụ hoặc trường dữ liệu

Cùng một triệu chứng có thể có nguyên nhân khác nhau:

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng cải tiến phù hợp nếu được xác nhận |
|---|---|---|
| Người duyệt hỏi lại điều kiện | Quy tắc chưa rõ hoặc các tài liệu mâu thuẫn | Chốt nguồn quy tắc, ví dụ biên và người sở hữu |
| BA bỏ sót trường hợp đặc biệt | Mẫu không nhắc ngoại lệ; thiếu bước rà soát | Thêm gợi ý ngoại lệ và ca kiểm tra liên quan |
| Người dùng điền sai dù mẫu đã rõ | Chưa được hướng dẫn hoặc giao diện gây hiểu nhầm | Hướng dẫn tại chỗ, nhãn rõ, kiểm tra nhập liệu |
| Có nhiều bản mẫu đang được dùng | Không có bản chuẩn, đường dẫn cũ vẫn lưu hành | Một nơi công bố, quản lý phiên bản và hướng dẫn chuyển đổi |
| Cùng dữ liệu phải nhập nhiều lần | Công cụ không kết nối hoặc trách nhiệm lưu dữ liệu không rõ | Chốt nguồn dữ liệu chính, đánh giá tích hợp có giới hạn |
| Chỉ số không tính được | Thiếu mốc thời gian hoặc định nghĩa mẫu số | Bổ sung dữ liệu đo tối thiểu và quy tắc đối soát |

Ví dụ, thêm trường “người chịu trách nhiệm” không xử lý được việc hai hệ thống đều tự nhận là nguồn trạng thái chính. Trường hợp đó cần quyết định ranh giới trách nhiệm, rồi mới cập nhật biểu mẫu để ghi nhận quyết định.

Có thể hỏi “vì sao?” nhiều lần, nhưng dừng ở giả thuyết có thể kiểm chứng. Không đi đến kết luận “do con người bất cẩn” chỉ vì không còn dữ liệu.

## 5. Chọn cải tiến nhỏ, có thể kiểm chứng

Không cần sửa cả thư viện tài liệu sau mỗi buổi tổng kết. Ưu tiên theo:

- Mức ảnh hưởng đến tính đúng, quyền hạn, dữ liệu và kết quả kinh doanh.
- Tần suất lặp lại và số người chịu ảnh hưởng.
- Độ tin cậy của bằng chứng.
- Chi phí thực hiện, hướng dẫn và bảo trì.
- Khả năng đo hiệu quả trong một thử nghiệm đủ nhỏ.

Lỗi có thể dẫn đến duyệt sai thẩm quyền cần xử lý trước các chỉnh sửa hình thức. Một bảng chấm điểm tiện lợi không được làm mất yêu cầu bắt buộc hoặc rủi ro nghiêm trọng.

### Phiếu cải tiến tối thiểu

```text
Mã cải tiến:
Vấn đề và phạm vi:
Bằng chứng ban đầu:
Giả thuyết nguyên nhân:
Thay đổi đề xuất:
Tài sản, nhóm người dùng bị ảnh hưởng:
Người phụ trách / người chấp thuận:
Phạm vi thử nghiệm và phiên bản:
Chỉ số, cách tính, mục tiêu:
Điều kiện dừng / cách quay lại:
Ngày xem xét:
Kết quả và quyết định:
```

Mỗi mục cần phục vụ một quyết định. Nếu một trường không ai sử dụng, hãy cân nhắc bỏ hoặc chuyển thành tùy chọn. Với trường bắt buộc, cần nói rõ ai điền và ai dùng.

## 6. Ví dụ xuyên suốt: cải tiến mẫu đặc tả duyệt phiếu

### 6.1. Quy tắc nghiệp vụ phải được giữ nguyên

Trong tình huống giả lập này, số tiền tính bằng đồng Việt Nam. Quy trình áp dụng theo đúng thứ tự:

1. **Kiểm tra số tiền là số nguyên dương.** Nếu thiếu, không phải số nguyên hoặc không lớn hơn 0 thì báo dữ liệu không hợp lệ; chưa xét chứng từ và chưa chọn cấp duyệt.
2. **Kiểm tra chứng từ** chỉ khi số tiền hợp lệ. Nếu thiếu chứng từ, trả phiếu để bổ sung; chưa chọn cấp duyệt.
3. **Chọn cấp duyệt** chỉ khi số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận.
   - Từ 20.000.000 đồng: giám đốc.

Giá trị đúng bằng 20.000.000 thuộc cấp giám đốc. Bước kiểm tra hợp lệ không được gộp vào nhánh “dưới 20 triệu”, vì số âm và số 0 cũng nhỏ hơn ngưỡng nhưng không đủ điều kiện xử lý.

Giả định của ví dụ: trạng thái chứng từ đã được người có trách nhiệm xác nhận là “đủ” hoặc “thiếu”. Nếu chưa xác định được trạng thái, không tự coi là “đủ”; cần làm rõ trước khi định tuyến. Bài này không đặt thêm chính sách ủy quyền hoặc ngoại lệ duyệt.

### 6.2. Phát hiện và giả thuyết

Nhóm ghi nhận 6 trên 40 phiếu đủ điều kiện bị định tuyến sai lần đầu. Biểu mẫu cũ chỉ có câu “duyệt theo hạn mức”, không yêu cầu ghi điều kiện hợp lệ, thứ tự xử lý hoặc ca biên.

Giả thuyết của nhóm: thiếu cấu trúc mô tả và ca kiểm tra khiến người triển khai hiểu khác nhau. Đây chưa phải kết luận cuối cùng. Cần kiểm tra cả phiên bản quy tắc mà người triển khai dùng, cách cấu hình và thao tác thực tế.

### 6.3. Thay đổi biểu mẫu có mục đích

| Phần bổ sung vào mẫu | Nội dung cần ghi | Vấn đề được xử lý |
|---|---|---|
| Điều kiện đầu vào | Số nguyên dương; đơn vị đồng | Tránh định tuyến dữ liệu không hợp lệ |
| Thứ tự kiểm tra | Hợp lệ → chứng từ → cấp duyệt | Tránh chọn cấp trước khi trả bổ sung |
| Bảng kết quả | Không hợp lệ / trả bổ sung / trưởng bộ phận / giám đốc | Phân biệt các kết quả |
| Ca biên và ngoại lệ | 0, số âm, số lẻ, thiếu tiền, thiếu chứng từ, sát ngưỡng | Phát hiện khoảng trống trước khi triển khai |
| Dấu vết quyết định | Mã quy tắc, phiên bản, người xác nhận | Truy nguyên khi có khác biệt |
| Hướng dẫn đo | Mốc bắt đầu, kết thúc, mẫu số, xử lý thiếu dữ liệu | So sánh kết quả nhất quán |

Sơ đồ BPMN dùng để thể hiện luồng công việc và trách nhiệm; bảng quyết định hoặc mô hình DMN có thể thể hiện logic chọn kết quả. Nếu dùng cả hai, liên kết chúng đến cùng phiên bản quy tắc, không chép lại các ngưỡng vào nhiều nơi rồi cập nhật riêng lẻ.

Biểu mẫu cần chứa hoặc liên kết được tới bộ ca kiểm tra. Người đọc không phải tự đoán “đạt” nghĩa là gì.

### 6.4. Phiếu cải tiến minh họa

```text
Mã: IMP-01
Vấn đề: Mẫu đặc tả chưa làm rõ thứ tự kiểm tra và giá trị biên.
Bằng chứng: 6/40 phiếu đủ điều kiện bị định tuyến sai lần đầu.
Đề xuất: Bổ sung điều kiện đầu vào, bảng kết quả, ca biên và hướng dẫn đo.
Phạm vi: Một nhóm BA và một luồng duyệt phiếu; không đổi hạn mức.
Người phụ trách: BA phụ trách mẫu.
Người chấp thuận: Chủ quy trình duyệt phiếu.
Kiểm tra độc lập: Người kiểm thử và đại diện người sử dụng.
Phiên bản: v0.2 thử nghiệm; chưa là bản chuẩn.
Thời gian: Hai tuần thử nghiệm; xem lại cuối tuần thứ hai.
Mục tiêu: 0 phiếu sai cấp trong mẫu theo dõi; thời gian chờ trung bình ≤ 3 giờ.
Điều kiện kỹ thuật: Toàn bộ ca kiểm tra bắt buộc đạt; dữ liệu đo đủ để tính chỉ số.
Dừng: Có dấu hiệu duyệt sai thẩm quyền hoặc mất dấu dữ liệu.
Quay lại: Dùng bản chuẩn trước đó, giữ hồ sơ đã phát sinh và ghi rõ cách xử lý
các phiếu đang chạy; không xóa lịch sử để làm đẹp số liệu.
```

Người phụ trách phải phân biệt việc sửa **mẫu đặc tả** với việc sửa **hệ thống chạy quy tắc**. Công bố mẫu mới không tự động cập nhật cấu hình hay dữ liệu trong hệ thống.

## 7. Đo xem cải tiến có thực sự giúp ích

### 7.1. Định nghĩa trước khi nhìn kết quả

Trong ví dụ này, nhóm thống nhất:

- **Phiếu đủ điều kiện:** số tiền hợp lệ và đã đủ chứng từ tại thời điểm định tuyến.
- **Thời gian chờ duyệt:** từ lúc phiếu đủ điều kiện được đưa vào hàng chờ duyệt đến lần ghi nhận quyết định duyệt đầu tiên. Dùng giờ liên tục và cùng múi giờ. Chỉ số này không bao gồm thời gian bổ sung chứng từ.
- **Phiếu sai cấp:** phiếu có cấp nhận ở lần định tuyến đầu khác cấp theo quy tắc, kể cả sau đó đã được sửa đúng.
- **Mẫu theo dõi:** một tập phiếu đủ điều kiện, mỗi mã phiếu chỉ tính một lần cho chỉ số sai cấp. Ví dụ tính thời gian trên những phiếu có đủ hai mốc hợp lệ; phải công bố riêng các phiếu còn chờ hoặc thiếu mốc.

```text
Tỷ lệ sai cấp =
  Số phiếu đủ điều kiện bị định tuyến sai lần đầu
  / Tổng số phiếu đủ điều kiện được định tuyến lần đầu
  × 100%

Thời gian chờ trung bình =
  Tổng thời gian chờ của các phiếu có đủ mốc hợp lệ
  / Số phiếu có đủ mốc hợp lệ
```

Nếu không có phiếu trong mẫu, báo “chưa tính được”, không báo 0%. Với dữ liệu thời gian bị thiếu, không thay bằng 0 và không âm thầm bỏ khỏi báo cáo. Phiếu đang chờ chưa có thời gian hoàn tất, cần công bố số lượng và tuổi chờ hiện tại; nếu chỉ nhìn phiếu đã xong, nhóm có thể bỏ qua những phiếu chậm nhất.

Bên cạnh trung bình, có thể theo dõi trung vị và các phiếu chờ lâu để tránh một giá trị tổng hợp che khuất trải nghiệm xấu. Muốn đo toàn bộ thời gian từ nộp phiếu đến quyết định, phải đặt một chỉ số khác có cả giai đoạn bổ sung chứng từ.

### 7.2. Dữ liệu kết quả giả lập

Hai cửa sổ quan sát có cùng quy tắc, cùng cách tính và mỗi cửa sổ có 40 phiếu đủ điều kiện. Cả 40 phiếu ở mỗi cửa sổ đều đã có mốc quyết định hợp lệ tại ngày chốt dữ liệu; không còn phiếu đang chờ trong hai mẫu này. Hai tập phiếu độc lập, không phải đo lặp trên cùng 40 phiếu.

| Chỉ số | Trước cải tiến | Thử nghiệm v0.2 |
|---|---:|---:|
| Phiếu đủ điều kiện | 40 | 40 |
| Phiếu sai cấp lần đầu | 6 | 2 |
| Tổng thời gian chờ | 160 giờ | 100 giờ |
| Thời gian chờ trung bình | 4 giờ | 2,5 giờ |
| Tỷ lệ sai cấp | 15% | 5% |

Kết quả cho thấy:

- Thời gian chờ trung bình giảm 1,5 giờ, tương đương 37,5% so với mức 4 giờ.
- Tỷ lệ sai cấp giảm **10 điểm phần trăm**, từ 15% xuống 5%. Không gọi đây là “giảm 10%”.
- Mục tiêu thời gian chờ đã đạt; mục tiêu 0 phiếu sai cấp chưa đạt.

Không được kết luận “đã sẵn sàng chuẩn hóa” chỉ vì mọi chỉ số đều tốt hơn trước. Hai phiếu sai cấp còn lại cần được phân tích và xử lý trước khi chấp thuận. Nếu phát hiện sai thẩm quyền đã xảy ra, áp dụng điều kiện dừng và xử lý theo chủ quy trình.

Số liệu trước và sau cũng chưa chứng minh toàn bộ thay đổi do mẫu v0.2 gây ra. Cần kiểm tra khác biệt về số người duyệt, mức độ phức tạp của phiếu, tải công việc và cách hỗ trợ trong thử nghiệm. Ghi rõ giới hạn này trong quyết định.

### 7.3. Theo dõi tác dụng phụ

Cải tiến tốc độ nhưng tăng lỗi hoặc đẩy công việc sang nhóm khác có thể làm tổng thể xấu đi. Chọn thêm một vài chỉ số bảo vệ:

- Thời gian điền biểu mẫu và số trường phải nhập lại.
- Tỷ lệ hồ sơ bị trả do thiếu chứng từ, với mẫu số là hồ sơ hợp lệ được kiểm tra chứng từ.
- Số lỗi bỏ qua kiểm tra hợp lệ hoặc định tuyến khi thiếu chứng từ.
- Số người vẫn dùng phiên bản cũ.
- Phản hồi về trường khó hiểu và dữ liệu không tìm được.

Đừng thêm tất cả chỉ số chỉ vì có thể đo. Mỗi chỉ số cần gắn với một rủi ro hoặc quyết định cụ thể.

## 8. Quản trị biểu mẫu và công cụ sau thử nghiệm

### 8.1. Vòng đời rõ ràng

```text
Đề xuất → Bản nháp → Thử nghiệm → Được chấp thuận → Có hiệu lực → Ngừng dùng
                   ↘ Điều chỉnh hoặc hủy
```

Mỗi tài sản dùng chung nên có:

- Tên, mục đích và phạm vi áp dụng.
- Người sở hữu nội dung và người chấp thuận thay đổi.
- Phiên bản, ngày hiệu lực và tóm tắt thay đổi.
- Ví dụ đã điền, hướng dẫn ngắn và tiêu chí kiểm tra.
- Liên kết tới tài sản liên quan.
- Nơi gửi phản hồi và cách tìm bản chuẩn.

Bản đang thử phải được nhận diện rõ để không bị dùng như chính sách chính thức. Khi phát hành bản chuẩn, đánh dấu bản cũ ngừng dùng và hướng dẫn chuyển đổi. Không xóa bằng chứng lịch sử hoặc đổi nhãn tài liệu cũ để tạo cảm giác tất cả đều dùng phiên bản mới.

Với hồ sơ đang xử lý, cần quy định giữ phiên bản cũ hay chuyển đổi, ai quyết định và cách ghi nhận. Không tự áp dụng hồi tố một quy tắc mới.

### 8.2. Chọn công cụ theo công việc

Một biểu mẫu có thể được triển khai bằng tài liệu, bảng tính, kho quản lý yêu cầu hoặc hệ thống quy trình. Đánh giá bằng một tác vụ cụ thể, không chỉ bằng danh sách tính năng:

| Nhu cầu | Câu hỏi kiểm tra |
|---|---|
| Một nguồn nội dung chuẩn | Người dùng có tìm được đúng bản và nhận biết bản cũ không? |
| Liên kết yêu cầu và kiểm thử | Có truy từ quy tắc đến ca kiểm tra và kết quả được không? |
| Phân quyền | Ai xem, ai sửa, ai chấp thuận; có vô tình lộ dữ liệu không? |
| Lịch sử và khôi phục | Có thấy ai đổi gì, vì sao và quay lại được không? |
| Đo và xuất dữ liệu | Có xuất được dữ liệu cùng định nghĩa để kiểm tra độc lập không? |
| Chi phí sử dụng | Mất bao lâu để điền, học, quản trị và bảo trì? |
| Khả năng rời công cụ | Có lấy lại nội dung và liên kết quan trọng được không? |

Nếu vấn đề chỉ là thiếu ca kiểm tra biên, hãy thử bổ sung vào mẫu hiện có trước. Chuyển sang hệ thống mới chỉ hợp lý khi lợi ích cần thiết vượt chi phí chuyển đổi và vận hành.

### 8.3. Điều kiện để đóng một cải tiến

Có thể đóng khi:

1. Thay đổi đã hoàn thành và được kiểm tra theo phạm vi đã chốt.
2. Có kết quả thử nghiệm và quyết định chấp thuận, điều chỉnh hoặc hủy.
3. Nếu chấp thuận, đã công bố bản chuẩn, hướng dẫn sử dụng và cách xử lý bản cũ.
4. Có người tiếp tục sở hữu tài sản và ngày kiểm tra lại khi cần.

Một cải tiến bị hủy vẫn có thể tạo bài học tốt: ghi lý do và bằng chứng, tránh nhóm khác thử lại cùng cách mà không biết kết quả cũ. Trạng thái “đã sửa file” chỉ là tiến độ thực hiện, chưa phải kết luận về giá trị.

## 9. Bài thực hành

### Đề bài

Bạn là BA phụ trách cải tiến biểu mẫu duyệt phiếu ở mục 6. Dùng đúng quy tắc số tiền, chứng từ và cấp duyệt của tình huống đó; không tự thêm chính sách.

**Phần A: Viết đề xuất cải tiến**

Từ phát hiện “6/40 phiếu đủ điều kiện bị định tuyến sai lần đầu”, lập một phiếu cải tiến ngắn gồm:

- Vấn đề, bằng chứng và giả thuyết cần kiểm chứng.
- Hai hoặc ba thay đổi tối thiểu đối với biểu mẫu.
- Người phụ trách, người chấp thuận và người kiểm tra.
- Mục tiêu, cách thử nghiệm và điều kiện dừng.
- Cách phân biệt bản thử nghiệm với bản chuẩn.

**Phần B: Hoàn thiện ca kiểm tra**

Các số dưới đây là giá trị dữ liệu theo đơn vị đồng, không phải chuỗi hiển thị đã định dạng. “Thiếu” ở cột số tiền là không có giá trị.

| Mã ca | Số tiền | Chứng từ | Kết quả mong đợi cần điền |
|---|---:|---|---|
| T01 | Thiếu | Đủ | ? |
| T02 | 0 | Thiếu | ? |
| T03 | -500 | Thiếu | ? |
| T04 | 1500000.5 | Đủ | ? |
| T05 | 19999999 | Thiếu | ? |
| T06 | 20000000 | Thiếu | ? |
| T07 | 19999999 | Đủ | ? |
| T08 | 20000000 | Đủ | ? |
| T09 | 20000001 | Đủ | ? |
| T10 | 1 | Đủ | ? |

Với mỗi ca, nêu bước dừng xử lý. Chỉ nêu cấp duyệt nếu phiếu đủ điều kiện.

**Phần C: Ra quyết định từ số liệu**

Dùng bảng kết quả ở mục 7.2:

1. Tự tính hai tỷ lệ sai cấp và hai thời gian chờ trung bình.
2. Phân biệt giảm điểm phần trăm với giảm tương đối.
3. Đề xuất chuẩn hóa, tiếp tục thử hay dừng; nêu lý do và thông tin còn cần.
4. Chọn hai chỉ số bảo vệ để tránh cải tiến một chỗ nhưng gây vấn đề ở chỗ khác.

**Sản phẩm nộp:** một phiếu cải tiến, bảng kết quả 10 ca và quyết định ngắn kèm phép tính. Không cần thiết kế hệ thống mới.

### Tự đối chiếu

Chỉ đọc phần dưới sau khi hoàn thành.

#### Kết quả các ca

| Mã ca | Kết quả đúng | Lý do và điểm dừng |
|---|---|---|
| T01 | Dữ liệu không hợp lệ | Thiếu số tiền; dừng ở bước 1 |
| T02 | Dữ liệu không hợp lệ | 0 không phải số nguyên dương; không trả bổ sung chứng từ ở bước này |
| T03 | Dữ liệu không hợp lệ | Số âm; dừng ở bước 1 |
| T04 | Dữ liệu không hợp lệ | Không phải số nguyên; dừng ở bước 1 |
| T05 | Trả bổ sung chứng từ | Số tiền hợp lệ nhưng thiếu chứng từ; chưa chọn trưởng bộ phận |
| T06 | Trả bổ sung chứng từ | Thiếu chứng từ; chưa chọn giám đốc dù số tiền bằng ngưỡng |
| T07 | Trưởng bộ phận | Hợp lệ, đủ chứng từ, dưới 20.000.000 |
| T08 | Giám đốc | Hợp lệ, đủ chứng từ, đúng bằng 20.000.000 |
| T09 | Giám đốc | Hợp lệ, đủ chứng từ, trên 20.000.000 |
| T10 | Trưởng bộ phận | 1 là số nguyên dương và dưới ngưỡng |

#### Phép tính và quyết định

- Trước cải tiến: `6 / 40 × 100 = 15%`; `160 / 40 = 4` giờ.
- Thử nghiệm: `2 / 40 × 100 = 5%`; `100 / 40 = 2,5` giờ.
- Tỷ lệ sai cấp giảm 10 điểm phần trăm; mức giảm tương đối là `(15 - 5) / 15 × 100 ≈ 66,7%`.
- Thời gian chờ trung bình giảm `(4 - 2,5) / 4 × 100 = 37,5%`.

Với dữ liệu hiện có, **chưa chuẩn hóa v0.2** vì còn hai phiếu sai cấp, chưa đạt mục tiêu 0. Cần xác minh hai trường hợp, sửa nguyên nhân và kiểm tra lại. Nếu phát hiện duyệt sai thẩm quyền thì dừng theo điều kiện đã chốt; nếu chưa chạm điều kiện dừng và rủi ro được kiểm soát, có thể tiếp tục thử có giới hạn sau khi chủ quy trình chấp thuận.

Cần kiểm tra thêm kết quả bộ ca bắt buộc, sự đầy đủ của dữ liệu, khác biệt giữa hai nhóm quan sát và tác dụng phụ. Hai chỉ số bảo vệ phù hợp là thời gian điền mẫu và lỗi định tuyến khi thiếu chứng từ. Lựa chọn khác vẫn hợp lý nếu giải thích được rủi ro cần bảo vệ và cách tính.

Phiếu cải tiến tốt không nhất thiết dài. Nó phải cho người khác biết sẽ thử điều gì, vì sao, ai quyết định và bằng chứng nào đủ để kết luận.

## 10. Checklist mang vào công việc

Trước khi công bố một thay đổi cho nhóm, kiểm tra:

- [ ] Vấn đề có bằng chứng, phạm vi và mẫu số rõ ràng.
- [ ] Sự kiện, giả thuyết và quyết định được ghi tách biệt.
- [ ] Thay đổi xử lý đúng nguyên nhân, không chỉ thêm giấy tờ.
- [ ] Các quy tắc bắt buộc, thứ tự xử lý và ca biên vẫn được giữ đúng.
- [ ] Có một người phụ trách và người có quyền chấp thuận.
- [ ] Bản thử nghiệm, bản chuẩn và bản ngừng dùng dễ phân biệt.
- [ ] Có mục tiêu, chỉ số bảo vệ, điều kiện dừng và cách quay lại.
- [ ] Kết quả được đo bằng định nghĩa nhất quán; dữ liệu thiếu được công bố.
- [ ] Người sử dụng đã được hướng dẫn và biết nơi phản hồi.
- [ ] Quyết định cuối cùng nêu rõ chuẩn hóa, điều chỉnh hay hủy và lý do.

**Điểm cần nhớ:** chất lượng bộ công cụ BA nằm ở việc giúp nhóm ra quyết định đúng và làm việc tốt hơn. Tổng kết có giá trị khi bài học được chuyển thành thay đổi nhỏ, được kiểm chứng và được duy trì bởi một người chịu trách nhiệm rõ ràng.

