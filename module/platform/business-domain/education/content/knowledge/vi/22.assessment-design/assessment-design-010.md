# Thay đổi cấu phần đánh giá sau khi sinh viên đã học

> **Trọng tâm bài học:** Phân tích thay đổi cấu phần khi lớp học phần đang học phải chỉ ra tác động đến từng lần đăng ký, phần đánh giá đã hoàn thành và các quyết định học vụ đã dùng kết quả. **Nguyên tắc cốt lõi:** Chỉ áp dụng thay đổi có căn cứ của đúng cơ sở và phiên bản chính sách; luôn giữ phương án gốc, điểm gốc và lịch sử chuyển tiếp để giải trình kết quả.

## Mục tiêu học tập

- Phân biệt thay đổi cho lần mở lớp sau với thay đổi có hiệu lực ngay trên lớp đang học.
- Xác định đúng sinh viên, lần đăng ký, cấu phần và lần thi bị ảnh hưởng.
- Phân tích tác động của thay đổi trọng số, hình thức, chuẩn chấm và điều kiện đạt.
- Thiết kế phương án chuyển tiếp có căn cứ chính sách, chứng cứ phê duyệt và khả năng giải trình.
- Kiểm chứng việc chuyển phiên bản, tính lại điểm, phúc khảo và lan truyền kết quả sang nghiệp vụ liên quan.

## 1. Vấn đề nghiệp vụ: thay đổi một cam kết đã được thực hiện một phần

Một lớp học phần đã công bố cách đánh giá, sinh viên đã dự học, phân bổ thời gian và nộp bài theo cách đó. Giữa kỳ, giảng viên đề nghị bỏ bài nhóm, tăng trọng số kiểm tra hoặc đổi thi cuối kỳ thành vấn đáp. Đây không chỉ là sửa vài tỷ lệ trong đề cương. Đề xuất có thể thay đổi giá trị của công sức đã bỏ ra, cơ hội chứng minh năng lực, điều kiện dự thi và kết quả học tập được dùng về sau.

Trong phạm vi **BUSINESS_DOMAIN_EDUCATION**, bài này tập trung vào quyết định học vụ: ai được áp dụng phương án mới, điểm đã có được bảo vệ thế nào, điều kiện nào phải kiểm chứng và kết quả nào phải tính lại. Không lặp lại kỹ thuật BA cơ bản của module BUSINESS_ANALYSIS.

> Tất cả mã trường, chính sách, ngưỡng điểm và thời điểm bên dưới là **dữ liệu giả định để học tập**, không phải quy định chung cho các cơ sở đào tạo. Khi áp dụng thực tế, phải thay bằng văn bản có hiệu lực của đúng cơ sở, chương trình, khóa và hình thức đào tạo.

## 2. Xác định đúng đối tượng trước khi bàn đến thay đổi

### 2.1. Các khái niệm không được đồng nhất

| Đối tượng | Ý nghĩa trong tình huống | Vì sao phải tách |
|---|---|---|
| Học phần | Đơn vị nội dung trong chương trình, ví dụ EDU210 | Một học phần có thể mở nhiều lớp, nhiều kỳ và có các phiên bản đề cương |
| Lớp học phần | Một lần tổ chức giảng dạy cụ thể, ví dụ EDU210-01 | Thay đổi cho lớp này không mặc nhiên áp dụng cho lớp khác |
| Kỳ học | Khoảng thời gian học vụ, ví dụ HK1-2026 | Quy định hoặc lịch thi có thể khác giữa các kỳ |
| Lần đăng ký | Một lần sinh viên tham gia học phần, có mã riêng | Lần học lại không được ghi đè lên lần học trước |
| Lần thi | Một lần dự đánh giá thi theo quy định | Thi bổ sung, thi lại và học lại không phải cùng một nghiệp vụ |
| Cấu phần đánh giá | Một phần đóng góp vào đánh giá học phần | Một cấu phần có thể gồm nhiều bài hoặc nhiều minh chứng, không nhất thiết chỉ một lần thi |
| Phiên bản phương án đánh giá | Tập cấu phần, trọng số, thang điểm, quy tắc và phạm vi áp dụng | Cùng điểm đầu vào nhưng hai phiên bản có thể cho kết quả khác nhau |

Ví dụ: sinh viên SV01 có lần đăng ký DK-01 ở HK1-2026 và DK-02 khi học lại ở HK1-2027. Việc đổi cấu phần của lớp EDU210-01 trong HK1-2026 chỉ xem xét DK-01 thuộc phạm vi được duyệt. Nếu SV01 thi bổ sung cho DK-01, phải xác định chính sách gắn với DK-01 và quyết định thi bổ sung; không lấy phương án năm 2027 chỉ vì ngày thi diễn ra trong năm 2027.

### 2.2. Ba lớp phiên bản cần nối được với nhau

1. **Chương trình áp dụng cho khóa:** quy định học phần bắt buộc, số tín chỉ, chuẩn đầu ra, quan hệ tiên quyết và cách học phần được sử dụng trong chương trình.
2. **Chính sách học vụ, khảo thí của cơ sở:** quy định thẩm quyền đổi đánh giá, thời hạn, điều kiện dự thi, đạt học phần, phúc khảo, học lại và công nhận tín chỉ.
3. **Phương án đánh giá của lớp học phần:** cụ thể hóa cấu phần, trọng số, hình thức, lịch và tiêu chí chấm cho lớp.

Phiên bản lớp học phần không được tự làm thay đổi số tín chỉ hoặc quan hệ tiên quyết của chương trình. Nếu đề xuất thực chất thay đổi chuẩn đầu ra hoặc điều kiện công nhận học phần, phải chuyển sang đúng quy trình sửa chương trình/chính sách, không giấu trong thao tác “sửa điểm thành phần”.

## 3. Hồ sơ gốc phải đủ để kiểm chứng đề xuất

Trước khi đánh giá một đề xuất, cần khôi phục được trạng thái mà sinh viên đã được thông báo và đang thực hiện:

| Nhóm dữ liệu | Nội dung tối thiểu |
|---|---|
| Căn cứ áp dụng | Cơ sở/cơ sở thành viên, hình thức đào tạo, chương trình và khóa, phiên bản quy chế, quyết định hoặc điều khoản liên quan |
| Phương án hiện hành | Mã phiên bản, thời gian công bố, cấu phần, trọng số, thang điểm, điều kiện đạt, cách xử lý thiếu điểm và quy tắc làm tròn |
| Tiến độ thực hiện | Nội dung đã dạy, bài đã giao/nộp/chấm/công bố, kỳ thi đã tổ chức, bài chưa bắt đầu |
| Phạm vi người học | Các lần đăng ký trong lớp, trạng thái còn học/rút học phần/bảo lưu, trường hợp học lại hoặc thi bổ sung |
| Ngoại lệ đã duyệt | Miễn đánh giá, điều chỉnh tiếp cận cho người học, lịch thi đặc biệt, điểm đang phúc khảo |
| Tác động downstream | Điểm học phần đã dùng cho tiên quyết, học bổng, cảnh báo học vụ, công nhận tín chỉ hoặc xét tốt nghiệp chưa |

Nếu không biết phương án nào đã được công bố, không nên suy ngược từ trọng số hiện đang nằm trong màn hình quản trị. Màn hình đó có thể đã bị sửa. Bản đề cương được phê duyệt, quyết định áp dụng và bằng chứng công bố là những nguồn phải đối chiếu.

## 4. Phân loại thay đổi để chọn mức kiểm soát

Không phải mọi thay đổi đều có cùng rủi ro; tên gọi “điều chỉnh nhỏ” không quyết định bản chất nghiệp vụ.

| Loại thay đổi | Ví dụ | Kiểm tra trọng tâm |
|---|---|---|
| Sửa lỗi mô tả | Sửa tên cấu phần, không đổi cách tính | Có thật sự không đổi quyền lợi, nghĩa vụ hoặc cách hiểu đã công bố không? |
| Đổi lịch | Dời ngày nộp bài hoặc ngày thi | Trùng lịch, thời gian chuẩn bị, ca học thực tập, điều kiện tiếp cận |
| Đổi hình thức | Từ bài nhóm sang bài cá nhân, từ viết sang vấn đáp | Khả năng đo cùng chuẩn đầu ra, khối lượng, độ khó và tiêu chí tương đương |
| Đổi trọng số | Tăng kiểm tra từ 20% lên 30% | Giá trị của điểm đã có và cơ hội còn lại để cải thiện |
| Bỏ hoặc thêm cấu phần | Bỏ thực hành do không sử dụng được phòng | Chuẩn đầu ra thực hành còn được đo ở đâu, minh chứng cũ được xử lý thế nào? |
| Đổi cách chấm hoặc thang điểm | Thay rubric, đổi từ thang 10 sang thang 100 | Có thể chấm lại công bằng không, có công thức quy đổi được duyệt không? |
| Đổi điều kiện đạt | Thêm điểm sàn cuối kỳ hoặc điều kiện bắt buộc nộp bài | Có tạo nghĩa vụ mới sau khi sinh viên đã lựa chọn cách học không? |

Ví dụ, tăng trọng số bài kiểm tra đã kết thúc có thể bất lợi cho sinh viên đã đạt mục tiêu ở bài đó và dồn sức cho đồ án theo phương án cũ. Giảm trọng số cũng có thể làm mất lợi thế của sinh viên đã đầu tư nhiều. Không thể kết luận “có lợi cho cả lớp” chỉ từ điểm trung bình tăng.

Một cách sửa lỗi nhập điểm khác với một quyết định đổi phương án đánh giá. Sửa lỗi nhập điểm phải dựa trên chứng cứ điểm gốc; không cần tạo ra một cấu phần mới chỉ để hợp thức hóa việc nhập sai. Ngược lại, đổi công thức tính điểm không được xử lý như sửa lỗi dữ liệu.

## 5. Tình huống xuyên suốt và chính sách giả định

### 5.1. Bối cảnh

Cơ sở đào tạo minh họa **CS-A** mở lớp **EDU210-01**, học phần **EDU210**, kỳ **HK1-2026**, cho chương trình **CNTT-2026.0**, khóa **K2026**. Lớp có 40 lần đăng ký đang hiệu lực. Căn cứ quản lý là chính sách học vụ **HV-CS-A-2026.1** và chính sách khảo thí **KT-CS-A-2026.1**.

Phương án **DG-EDU210-v1** đã được duyệt và công bố trước khi lớp bắt đầu:

| Cấu phần | Trọng số | Trạng thái hết tuần 6 |
|---|---:|---|
| P: Dự án nhóm | 20% | Đã nộp, chấm và công bố điểm |
| Q: Kiểm tra cá nhân | 20% | Đã làm, chấm và công bố điểm |
| F: Thi cuối kỳ | 60% | Chưa tổ chức, dự kiến tuần 12 |

Các điểm được ghi theo thang 0–100. Điểm học phần tính từ điểm cấu phần gốc, chỉ làm tròn một lần ở kết quả cuối đến một chữ số thập phân; quy tắc làm tròn số dương là từ 5 tăng lên. Điều kiện đạt là điểm học phần từ 50 trở lên **và** F từ 40 trở lên. Trường hợp thiếu điểm có lý do được duyệt giữ trạng thái chưa hoàn tất, không tự đổi thành 0. Đây là các quy tắc giả định của KT-CS-A-2026.1.

Đầu tuần 7, giảng viên đề nghị **DG-EDU210-v2**: giữ P ở 20%, tăng Q lên 30%, giảm F xuống 50%. Lý do là muốn nhấn mạnh đánh giá trong quá trình học. Đề xuất chưa được phê duyệt; hệ thống chưa được phép đổi phương án của bất kỳ lần đăng ký nào.

### 5.2. Quy tắc quản trị giả định của CS-A

Để giải bài, sử dụng thêm các điều khoản tình huống sau:

- Đổi trọng số sau khi một cấu phần đã hoàn thành là thay đổi có tác động hồi tố, phải có phân tích tác động từng lần đăng ký.
- Giảng viên lập đề xuất; đầu mối chuyên môn thẩm định sự phù hợp chuẩn đầu ra; bộ phận khảo thí kiểm tra cách đánh giá và quy tắc chuyển tiếp; người có thẩm quyền được cơ sở chỉ định phê duyệt. Người đề xuất không tự phê duyệt.
- Mặc định giữ v1 cho lớp đang học. Không có quy tắc mặc định cho phép chọn công thức nào có điểm cao hơn.
- Nếu muốn áp dụng ngoại lệ bảo toàn kết quả bằng cách so sánh hai phương án, phải có quyết định riêng xác định tập người học, công thức, điều kiện đạt, thời hạn và việc xử lý phúc khảo.
- Không sửa kết quả chính thức chỉ vì đã có một đề xuất mới. Thay đổi kết quả chính thức phải theo quy trình điều chỉnh có thẩm quyền và có vết lịch sử.

Các điều khoản trên chỉ tạo một bộ dữ kiện nhất quán cho bài học. Không được lấy chúng làm suy luận rằng mọi trường đều yêu cầu cùng loại phê duyệt hoặc có cùng cơ chế chuyển tiếp.

## 6. Phân tích tác động trước khi chọn phương án

### 6.1. Tính riêng từng công thức trên cùng bộ đầu vào

Với tình huống trên:

```text
T_v1 = 0,20 × P + 0,20 × Q + 0,60 × F
T_v2 = 0,20 × P + 0,30 × Q + 0,50 × F
Chênh lệch chưa làm tròn = T_v2 − T_v1 = 0,10 × (Q − F)
```

Hệ quả quan trọng: khi F chưa có, chưa thể khẳng định tác động cuối cùng cho từng sinh viên. Có thể phân tích theo khoảng F hợp lệ hoặc chạy kịch bản, nhưng kết quả mô phỏng không được ghi thành điểm chính thức.

Ví dụ dưới đây giả định F đã có để minh họa tác động đầy đủ:

| Người học | P | Q | F | T_v1 | T_v2 | Chênh lệch |
|---|---:|---:|---:|---:|---:|---:|
| SV-A | 80 | 50 | 75 | 71,0 | 68,5 | −2,5 |
| SV-B | 80 | 90 | 60 | 70,0 | 73,0 | +3,0 |
| SV-C | 90 | 90 | 35 | 57,0 | 62,5 | +5,5 |

- SV-A bị giảm điểm và đi qua mốc 70. Nếu mốc này được dùng trong phân loại hoặc xét học bổng theo một chính sách liên quan, cần đánh giá tác động tiếp; bài này không mặc định đó là mốc xếp loại chính thức.
- SV-B tăng điểm nhưng không vì thế mà đề xuất trở thành công bằng cho toàn lớp.
- SV-C vẫn không đạt vì F dưới 40 trong cả hai phương án. Tổng điểm trên 50 không thay thế điều kiện điểm sàn.

Nếu chỉ so điểm trung bình lớp, trường hợp SV-A có thể bị che khuất. Báo cáo cần chỉ ra số người tăng/giảm/không đổi, mức chênh lệch, số người thay đổi trạng thái đạt, số trường hợp đi qua ngưỡng học vụ liên quan và những người chưa đủ dữ liệu để kết luận.

### 6.2. Kiểm chứng các tác động không thể gói trong một tổng điểm

- **Chuẩn đầu ra:** giảm F có làm yếu việc đo năng lực mà P và Q không đo không?
- **Công sức đã bỏ ra:** sinh viên đã làm bài nhóm, mua vật tư hoặc hoàn thành thực hành theo v1 chưa?
- **Cơ hội tiếp cận:** chuyển sang vấn đáp trực tuyến có bất lợi cho người thiếu thiết bị hoặc có điều chỉnh tiếp cận đã được duyệt không?
- **Lịch:** thêm bài hoặc thi thay thế có trùng lịch lớp học phần khác, lịch thi bổ sung hoặc thực tập không?
- **Học phí và nghĩa vụ:** phương án thay thế có tạo thêm chi phí hoặc bị coi nhầm là một lần học lại phải đóng phí không? Phải kiểm tra chính sách tài chính áp dụng, không tự hứa miễn phí.
- **Kết quả đã sử dụng:** điểm đã được dùng để cho đăng ký học phần sau hay công nhận tín chỉ chưa?

Đánh giá tương đương không có nghĩa là bắt mọi người làm đúng một hình thức. Phương án cho người có ngoại lệ được duyệt có thể khác cách thực hiện, nhưng phải giữ chuẩn đầu ra, tiêu chí và căn cứ so sánh được chấp nhận.

## 7. Các phương án chuyển tiếp và giới hạn

| Phương án | Khi có thể cân nhắc | Điều phải làm rõ |
|---|---|---|
| Giữ v1 cho lớp hiện tại, dùng v2 cho lần mở sau | Thay đổi mang tính cải tiến, chưa có lý do bắt buộc áp dụng ngay | Lớp hiện tại vẫn phải thực hiện được v1; phiên bản sau phải được phê duyệt và công bố đúng hạn |
| Đổi phần chưa triển khai, giữ nguyên phần đã hoàn thành | Phương án còn lại có thể thực hiện tương đương | Giữ trọng số phần đã hoàn thành chưa đủ; thay đổi phần còn lại vẫn có thể đổi cơ hội đạt và cần thẩm quyền |
| Cho lựa chọn theo một cơ chế chuyển tiếp được duyệt | Chính sách cho phép, có khả năng tổ chức các lộ trình tương đương | Cách chọn, thời hạn, quyền rút chọn, trường hợp không phản hồi và người học có ngoại lệ |
| Bảo toàn kết quả theo hai phép tính hoàn chỉnh | Có quyết định ngoại lệ rõ ràng, đủ dữ liệu và khả năng kiểm toán | So sánh điều gì, có bao gồm điều kiện đạt không, xử lý phúc khảo và kết quả đang dở dang ra sao |
| Thay cấu phần không còn thực hiện được bằng đánh giá tương đương | Có gián đoạn thực tế như không thể tiếp cận phòng thực hành | Cách bù chuẩn đầu ra, minh chứng cũ, lịch thay thế, không đánh đồng với miễn đánh giá |

Trong tình huống CS-A, nếu chỉ có lý do “muốn tăng đánh giá quá trình”, lựa chọn phù hợp với chính sách đã nêu là giữ v1 cho lớp hiện tại và xem xét v2 cho lần mở sau. Muốn chọn phương án khác phải có quyết định ngoại lệ, không thể do phần mềm tự ưu tiên điểm cao.

### 7.1. Vì sao “lấy điểm có lợi nhất” vẫn cần thiết kế cụ thể?

Giả sử CS-A ban hành riêng quyết định **QD-CT-07** cho phép lấy tổng cao hơn giữa v1 và v2 cho đúng 40 lần đăng ký đang học. Quyết định giả định giữ nguyên điều kiện F từ 40 và yêu cầu đã có đủ điểm hợp lệ. Khi đó có thể mô tả:

```text
Nếu thiếu điểm hợp lệ: Chưa hoàn tất, chưa chốt kết quả.
Nếu đủ điểm: T_bảo_toàn = max(T_v1, T_v2), rồi làm tròn theo quy định.
Đạt khi T_bảo_toàn ≥ 50 và F ≥ 40.
Lưu cả hai tổng, quy tắc lựa chọn và mã QD-CT-07.
```

Đây chỉ là một phương án giả định **sau khi đã được phê duyệt**, không phải cơ chế đang có sẵn trong đề xuất ban đầu. Nó cũng không chứng minh hai phương án có độ khó tương đương hoặc đo đủ chuẩn đầu ra.

Không lấy riêng đóng góp cao nhất của từng cấu phần rồi cộng lại. Với SV-B, cách ghép sai sẽ lấy P × 20%, Q × 30% và F × 60%: tổng trọng số thành 110%, tạo ra 79 điểm thay vì hai tổng hợp lệ 70 và 73. Đó là một công thức thứ ba chưa từng được duyệt.

Nếu hai phương án khác điều kiện dự thi, điều kiện đạt hoặc thang đánh giá, phép `max` trên tổng điểm có thể không có ý nghĩa. Cần một bảng quyết định riêng cho kết quả học vụ; không tự suy ra cách kết hợp có lợi nhất.

### 7.2. Ý kiến sinh viên không thay thế phê duyệt học vụ

Thông báo, xác nhận đã đọc, lấy ý kiến và đồng ý lựa chọn là các hành vi khác nhau:

- Một lượt mở thông báo không chứng minh sinh viên đồng ý đổi cách đánh giá.
- Đa số đồng ý không tự loại bỏ quyền lợi của người không đồng ý.
- Không phản hồi chỉ mang ý nghĩa mà chính sách chuyển tiếp đã quy định và đã công bố, không tự hiểu là đồng ý.
- Sự đồng ý không hợp thức hóa phương án trái chính sách hoặc không đo được chuẩn đầu ra.

Nếu có cơ chế lựa chọn, cần công bố một phương án mặc định được phép, thời hạn hợp lý và đầu mối hỗ trợ. Không yêu cầu sinh viên từ bỏ quyền phúc khảo chỉ để được áp dụng phương án chuyển tiếp.

## 8. Luồng xử lý đề xuất trong cơ sở đào tạo

### Bước 1. Đóng khung đề xuất

Ghi rõ phương án cũ và mới, lý do, lớp/kỳ/lần đăng ký bị ảnh hưởng, mốc công bố dự kiến, các cấu phần đã hoàn thành và phần cần quyết định. Đề xuất đang mở không làm mất hiệu lực v1. Chỉ khóa những thao tác có nguy cơ áp dụng nhầm phiên bản theo quyền hạn hiện có; không dừng vô cớ việc học, nộp bài hoặc ghi nhận minh chứng.

### Bước 2. Thẩm định học thuật và chính sách

Đối chiếu đề cương, chuẩn đầu ra của chương trình áp dụng cho khóa, quy chế khảo thí và phân quyền phê duyệt. Xác định loại nào là đổi đánh giá, loại nào là sửa điểm, loại nào vượt phạm vi và cần sửa chương trình hoặc quy chế.

### Bước 3. Mô phỏng và chọn phương án chuyển tiếp

Chạy trên bản dữ liệu có mốc chụp rõ ràng, giữ nguyên điểm gốc và trạng thái thiếu điểm. Các dự báo phải ghi rõ giả định. Lập danh sách tác động theo lần đăng ký; báo cáo tổng hợp chỉ phục vụ so sánh, không thay thế chi tiết.

### Bước 4. Phê duyệt và công bố

Quyết định phải gắn với đúng phiên bản đề xuất, điều kiện hiệu lực và tập áp dụng. Nếu trọng số bị đổi sau khi phê duyệt, không được giữ nguyên chữ ký phê duyệt cho nội dung đã khác. Chỉ công bố quyết định đã hợp lệ; đồng thời cung cấp cách tính, phần giữ nguyên, mốc thực hiện, kênh hỏi đáp và cách xử lý ngoại lệ.

### Bước 5. Áp dụng có kiểm soát

Kiểm tra lại dữ liệu vừa phát sinh giữa lúc mô phỏng và lúc áp dụng: điểm mới, người rút học phần, phúc khảo, lịch thi. Nếu thay đổi làm mất điều kiện của quyết định, dừng kích hoạt và chuyển thẩm định lại. Áp dụng theo đúng đơn vị được phê duyệt; lớp cùng học phần nhưng không thuộc quyết định không bị đổi theo.

### Bước 6. Đối soát và kết thúc

Đối chiếu số lần đăng ký đã chuyển với danh sách quyết định, các cấu phần không được thay đổi, tổng trọng số, trạng thái kết quả và thông báo. Giữ các ngoại lệ còn xử lý ở trạng thái riêng; không đánh dấu hoàn tất toàn bộ khi còn người chưa có phương án hợp lệ.

Sơ đồ dưới đây thể hiện các cửa kiểm soát trước khi chuyển phiên bản:

```mermaid
flowchart TD
    A["Lập đề xuất và giữ phương án gốc"] --> B["Thẩm định chính sách và chuẩn đầu ra"]
    B --> C{"Đủ căn cứ và hồ sơ?"}
    C -->|Không| D["Từ chối hoặc yêu cầu bổ sung"]
    D -->|Bổ sung hồ sơ| B
    C -->|Có| E["Mô phỏng tác động từng lần đăng ký"]
    E --> F["Phê duyệt đúng phiên bản và phạm vi"]
    F --> G["Công bố quyết định và chờ điều kiện hiệu lực"]
    G --> H{"Đủ điều kiện hiệu lực và đầu vào còn khớp?"}
    H -->|Chưa đủ hiệu lực| G
    H -->|Đầu vào đã đổi| R{"Sau tính lại còn đáp ứng quyết định đã duyệt?"}
    R -->|Có và đã cập nhật bộ đầu vào| H
    R -->|Không| B
    H -->|Đủ và khớp| I["Áp dụng theo từng lần đăng ký"]
    I --> J["Đối soát kết quả và xử lý tác động học vụ"]
```

“Được phê duyệt” chưa đồng nghĩa “đã áp dụng”. Quyết định có thể có ngày hiệu lực tương lai hoặc điều kiện chưa đáp ứng. Nếu cần thu hồi sau khi đã áp dụng, phải có quyết định điều chỉnh và đánh giá tác động; không xóa lịch sử như thể thay đổi chưa từng xảy ra.

## 9. Dữ liệu và các bất biến nghiệp vụ

### 9.1. Bộ dữ liệu tối thiểu để giải trình một kết quả

| Bản ghi | Trường hoặc liên kết đáng chú ý |
|---|---|
| Phương án đánh giá | Mã phiên bản, học phần/lớp, cấu phần, trọng số, thang điểm, quy tắc đạt/làm tròn, căn cứ chính sách |
| Quyết định thay đổi | Nội dung cũ/mới, lý do, người đề xuất/thẩm định/phê duyệt, mốc công bố và hiệu lực, phạm vi, phương án chuyển tiếp |
| Áp dụng cho lần đăng ký | Mã lần đăng ký, phiên bản gốc, phiên bản được áp dụng, ngoại lệ/lựa chọn hợp lệ, căn cứ quyết định |
| Điểm và minh chứng | Mã cấu phần, lần đánh giá/lần thi liên quan, điểm gốc, rubric, trạng thái chấm/công bố/phúc khảo, nguồn minh chứng |
| Kết quả tính | Đầu vào và phiên bản đầu vào, phương án, tổng chưa làm tròn/đã làm tròn, điều kiện đạt, phiên bản kết quả |
| Nhật ký điều chỉnh | Ai thay đổi, lúc nào, trước/sau, lý do, quyết định và tác động đã xử lý |

Trọng số là thuộc tính của phương án, không phải của điểm gốc. Điểm P = 80 vẫn là 80 khi thay trọng số P. Nếu đổi rubric hoặc chấm lại thì đó là một thay đổi điểm/đánh giá khác, phải có căn cứ và phiên bản riêng.

### 9.2. Các bất biến cần giữ

1. Mỗi kết quả phải truy ngược được tới **một bộ quy tắc áp dụng xác định**. Không lấy trọng số v2, điểm sàn v1 và làm tròn theo một cấu hình “mới nhất” không có căn cứ.
2. Tổng trọng số đóng góp đạt 100% cho phương án dùng trung bình có trọng số; cấu phần đạt/không đạt hoặc điều kiện bắt buộc được mô hình riêng, không cố ép thành tỷ lệ.
3. Thiếu điểm, được miễn, vắng không phép và điểm 0 không phải một trạng thái.
4. Cấu phần đã có điểm không bị xóa khỏi lịch sử khi bị thay thế hoặc không còn đóng góp vào tổng.
5. Phiên bản đã áp dụng và kết quả chính thức không bị sửa tại chỗ làm mất dấu giá trị cũ.
6. Quyền xem minh chứng, quyền sửa điểm, quyền duyệt phương án và quyền công bố kết quả được phân biệt theo phân quyền của cơ sở.
7. Chạy lại cùng đầu vào và cùng quyết định cho cùng kết quả, không tạo thêm một lần học, lần đăng ký hoặc lần thi giả.
8. Lần học lại giữ liên kết với lịch sử nhưng có căn cứ áp dụng riêng; không kế thừa tự động phương án cũ hoặc mới chỉ dựa trên mã sinh viên.

## 10. Tranh chấp thời điểm, phúc khảo và điều chỉnh kết quả

### 10.1. Điểm hoặc danh sách thay đổi trong lúc đang áp dụng

Giả sử báo cáo tác động được chụp lúc 09:00, đến 10:00 một kết quả phúc khảo Q được duyệt, và 10:30 bắt đầu chuyển phương án. Nếu dùng báo cáo 09:00 để ghi đè điểm hiện tại, hệ thống có thể làm mất kết quả phúc khảo.

Về nghiệp vụ, cần kiểm tra lại phiên bản điểm, lần đăng ký và quyết định trước khi chốt. Nếu đầu vào đã đổi, phải tính lại kết quả bị ảnh hưởng và xác định có cần thẩm định lại hay không. Màn hình nên phân biệt “báo cáo tác động tại mốc chụp” với “kết quả tính từ dữ liệu hiện hành”.

Với một đợt áp dụng theo lớp, nếu mới xử lý 25/40 người rồi xảy ra lỗi, không được hiển thị như toàn bộ lớp đã chuyển. Lưu rõ từng trạng thái, cho phép tiếp tục an toàn và không công bố bảng điểm chứa kết quả trộn phiên bản ngoài cơ chế chuyển tiếp đã duyệt.

### 10.2. Phúc khảo sau khi đổi phương án

Phúc khảo xử lý điểm hoặc kết quả theo phạm vi được chính sách cho phép; không phải cơ hội tự chọn lại trọng số. Ví dụ Q của SV-A tăng sau phúc khảo:

- Giữ điểm gốc, điểm điều chỉnh và quyết định phúc khảo.
- Tính lại bằng đúng phương án đang áp dụng cho DK của SV-A.
- Nếu có QD-CT-07, tính lại cả hai tổng theo chính quyết định đó rồi chọn lại; không giữ nhánh đã thắng trước đây khi điểm đầu vào đã thay đổi.
- Xử lý công bố, thời hạn và tác động học vụ theo quy định liên quan; không tự mở lại hoặc đóng quyền phúc khảo chỉ vì phiên bản thay đổi.

Trường hợp bỏ cấu phần Q nhưng Q đang bị phúc khảo vẫn cần kết luận theo quy trình được cơ sở quy định. “Không còn đóng góp vào tổng” không đồng nghĩa có thể xóa khiếu nại và minh chứng.

### 10.3. Kết quả đã đi vào nghiệp vụ khác

Nếu điểm đã được sử dụng, điều chỉnh phải tạo danh sách ảnh hưởng thay vì tự động xóa giao dịch đã xảy ra:

- **Đăng ký học phần tiếp theo:** kiểm tra điều kiện tiên quyết theo chương trình áp dụng cho khóa và mốc đánh giá điều kiện. Điểm giảm không tự cho phép hủy một đăng ký đã được duyệt nếu chưa có chính sách xử lý.
- **Tranh suất cuối và danh sách chờ:** nếu quyết định học vụ yêu cầu hủy hoặc khôi phục đăng ký, mọi thay đổi suất phải qua quy tắc đăng ký học phần. Không sửa trực tiếp sĩ số rồi tự đẩy người khác lên hoặc ra khỏi danh sách chờ.
- **Trùng lịch:** nếu đổi hình thức đánh giá kéo theo thi bổ sung hoặc học bù, phải kiểm tra lịch liên quan trước khi giao nghĩa vụ mới.
- **Học lại:** xác định việc điều chỉnh có làm phát sinh hoặc loại bỏ nhu cầu học lại không, cách chọn điểm cho tích lũy theo chính sách nào; không xóa lần học cũ.
- **Công nhận tín chỉ:** xác định quyết định công nhận dùng kết quả nào và có cần thẩm định lại không; thay điểm ở cơ sở nguồn không tự thay quyết định công nhận của cơ sở nhận.
- **Xét tốt nghiệp, học bổng, cảnh báo học vụ, học phí:** chuyển cho đúng quy trình có thẩm quyền, lưu phiên bản kết quả mà quyết định trước đây đã dựa vào và căn cứ điều chỉnh nếu có.

Các kiểm tra này phải dựa trên chương trình áp dụng cho từng khóa và chính sách của cơ sở có hiệu lực cho trường hợp tương ứng, không dùng một quy chế toàn hệ thống để suy diễn mọi kết quả.

## Sản phẩm mẫu: hồ sơ áp dụng QD-CT-07 cho một lần đăng ký

Đây là nhánh giả định **sau khi QD-CT-07 ở mục 7.1 đã được duyệt và công bố hợp lệ**, không phải trạng thái của đề xuất chưa duyệt ở tuần 7. Minh họa xử lý đầu-cuối cho SV-A với mã lần đăng ký bổ sung **DK-EDU210-A**, thuộc tập 40 lần đăng ký của quyết định. Các lần đăng ký khác vẫn phải đối soát riêng, không suy ra đã hoàn tất cả lớp từ mẫu này.

### Đầu vào và đường đi xử lý

- Phạm vi: CS-A, CNTT-2026.0, K2026, HK1-2026, EDU210-01; căn cứ HV-CS-A-2026.1, KT-CS-A-2026.1 và QD-CT-07.
- Tại mốc xử lý, P = 80, Q = 50 và F = 75 đã hợp lệ; F thuộc lần thi cuối kỳ của chính DK-EDU210-A. Điểm chưa bị phúc khảo điều chỉnh và chưa có kết quả học phần chính thức cần thu hồi trong nhánh mẫu này.
- Hồ sơ có phương án v1 đã công bố, nội dung v2 đã thẩm định và bằng chứng QD-CT-07 có hiệu lực cho DK-EDU210-A. Cơ chế duyệt giữ F ≥ 40 và yêu cầu đủ điểm; không đổi rubric hay điểm gốc.

Người xử lý kiểm chứng phạm vi và chứng cứ phê duyệt trước, sau đó chụp bộ điểm hợp lệ để tính cả hai tổng. Trước khi ghi kết quả, đối chiếu lại phiên bản điểm và quyết định. Khi đầu vào còn khớp, ghi bản áp dụng, công bố cách tính theo quyền hạn của cơ sở và đối soát riêng DK-EDU210-A. Hồ sơ chỉ được kết thúc khi kết quả khớp phép tính, thông báo truy vết được và không có ngoại lệ chưa giải quyết cho lần đăng ký này.

### Phiếu kết quả hoàn chỉnh của nhánh mẫu

| Trường kiểm chứng | Giá trị hoặc kết luận |
|---|---|
| Đơn vị áp dụng | DK-EDU210-A của SV-A tại EDU210-01, HK1-2026 |
| Phương án gốc | DG-EDU210-v1: P 20%, Q 20%, F 60% |
| Căn cứ chuyển tiếp | QD-CT-07, so sánh hai tổng hoàn chỉnh của v1 và v2; không thay điểm cấu phần |
| Bộ đầu vào được dùng | P = 80, Q = 50, F = 75; liên kết đến minh chứng và phiên bản điểm tại lần tính |
| Tổng v1 chưa làm tròn | 0,20 × 80 + 0,20 × 50 + 0,60 × 75 = 71 |
| Tổng v2 chưa làm tròn | 0,20 × 80 + 0,30 × 50 + 0,50 × 75 = 68,5 |
| Kết quả được chọn | max(71; 68,5) = 71; sau làm tròn là **71,0**, nhánh v1 |
| Điều kiện đạt | Đủ điểm, 71,0 ≥ 50 và F = 75 ≥ 40: **Đạt** |
| Lịch sử phải lưu | Cả hai phép tính, đầu vào có phiên bản, v1/v2, quyết định áp dụng, người và thời điểm xử lý, bằng chứng công bố và đối soát |
| Nội dung hiển thị cho SV-A | Điểm P/Q/F giữ nguyên; kết quả 71,0 theo QD-CT-07; giải thích hai tổng và đầu mối/phương thức phúc khảo theo KT-CS-A-2026.1 |
| Phạm vi kết thúc | DK-EDU210-A đã áp dụng và đối soát; không đánh dấu toàn bộ 40 lần đăng ký đã xong |

Phiếu thực tế phải chứa mã bản ghi và dấu thời gian thật để mở được minh chứng; các giá trị mô tả trong mẫu không thay thế bằng chứng phê duyệt hoặc nhật ký vận hành.

### Quy tắc nghiệm thu và nhánh ngoại lệ

| Mã | Given: trạng thái đầu vào | When: hành động | Then: đầu ra phải quan sát được |
|---|---|---|---|
| AC-01 | Chỉ có đề xuất v2, chưa có quyết định hợp lệ | Yêu cầu chuyển DK-EDU210-A sang cơ chế bảo toàn | Từ chối chuyển; v1 vẫn có hiệu lực, không công bố điểm theo đề xuất |
| AC-02 | QD-CT-07 có hiệu lực, đúng phạm vi, đủ điểm 80/50/75 và phiên bản không đổi | Chốt kết quả của DK-EDU210-A | Lưu cả 71 và 68,5, chọn 71,0, kết luận Đạt, không sửa điểm gốc |
| AC-03 | Một lần đăng ký thuộc phạm vi nhưng F đang thiếu có lý do được duyệt | Tính theo QD-CT-07 | Giữ Chưa hoàn tất; không dùng F = 0, không chọn tổng dự báo để chốt |
| AC-04 | Q được điều chỉnh bằng quyết định phúc khảo sau mốc chụp | Chuẩn bị ghi kết quả từ bộ điểm cũ | Dừng ghi bộ cũ, tính lại cả hai tổng bằng Q hợp lệ mới; giữ lịch sử hai bộ đầu vào |
| AC-05 | DK-EDU210-A đã được xử lý thành công và đầu vào không đổi | Chạy lại cùng quyết định | Kết quả vẫn 71,0; không tạo thêm lần đăng ký, lần thi hoặc kết quả chính thức trùng |

Nếu F = 35 như SV-C ở mục 6, tổng cao hơn vẫn không làm mất điều kiện điểm sàn: phải kết luận Không đạt khi đã đủ điểm hợp lệ. Nếu phát sinh thi bổ sung, phải kiểm tra lịch, căn cứ tổ chức và liên kết đúng lần đăng ký trước khi bổ sung điểm, không tạo một lần học lại thay thế tùy tiện.

### Vì sao chọn thiết kế này?

1. **Gắn theo lần đăng ký thay vì mã sinh viên:** ngăn việc lần học lại ở kỳ khác bị chuyển theo QD-CT-07 chỉ vì cùng người học, đồng thời giữ đúng chương trình áp dụng cho khóa.
2. **So sánh hai phương án nguyên vẹn rồi mới làm tròn:** thực hiện đúng quyết định bảo toàn, tránh ghép trọng số thành 110% hoặc che chênh lệch nhỏ giữa hai tổng do làm tròn sớm.
3. **Tách phép tính khỏi quyền áp dụng:** tổng điểm có thể mô phỏng trước, nhưng chưa có phê duyệt/công bố/hiệu lực thì chưa được chuyển; phần mềm không thay cơ quan có thẩm quyền.
4. **Kiểm tra phiên bản trước khi chốt và giữ lịch sử:** bảo vệ kết quả phúc khảo mới phát sinh, cho phép tính lại an toàn và chuyển kiểm tra tiên quyết, học lại hoặc công nhận tín chỉ khi kết quả đã được sử dụng.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa hướng phân tích |
|---|---|---|
| Chỉ kiểm tra tổng trọng số bằng 100% | Công thức hợp lệ về số học nhưng có thể bất công hoặc thiếu chuẩn đầu ra | Đối chiếu từng chuẩn đầu ra với minh chứng còn được dùng; tính tác động và điều kiện đạt cho từng lần đăng ký như SV-A và SV-C |
| Dùng phiên bản mới nhất cho mọi lớp | Hồi tố sang khóa/kỳ/lần đăng ký không thuộc phạm vi | Lưu quyết định và tập lần đăng ký áp dụng; DK của lần học lại ngoài tập QD-CT-07 không được chuyển theo |
| Điểm trung bình tăng nên coi như không ai bị thiệt | Che trường hợp giảm điểm hoặc đổi trạng thái đạt | Xuất riêng nhóm tăng, giảm, thiếu điểm và thay đổi trạng thái; nêu SV-A giảm 2,5 thay vì chỉ báo trung bình lớp |
| Coi sự cố tổ chức là lỗi sinh viên | Ghi 0 hoặc bắt học lại khi cấu phần không thể tổ chức | Ghi nhận nguyên nhân và điều khoản xử lý gián đoạn; trình đánh giá tương đương về chuẩn đầu ra, lịch và minh chứng, không tự gán 0 |
| Coi thông báo là đồng ý | Không chứng minh được quyền lựa chọn và phương án mặc định | Lưu riêng đã công bố, đã đọc, lựa chọn hợp lệ và phê duyệt; không phản hồi chỉ đi theo phương án mặc định đã được duyệt và công bố |
| Đổi điểm trực tiếp để “khớp” tổng mới | Không còn đối chiếu được bài làm và điểm gốc | Giữ P = 80 trên minh chứng gốc; thay trọng số trong phương án có phiên bản và lưu kết quả tính mới, không sửa P để bù chênh lệch |
| Tự lấy điểm cao nhất | Áp dụng ngoại lệ không có căn cứ, có thể bỏ qua điểm sàn | Khi chưa có QD-CT-07 thì giữ v1; khi có quyết định hợp lệ mới so sánh hai tổng hoàn chỉnh và vẫn kiểm tra F ≥ 40 |
| Sửa kết quả rồi coi công việc đã xong | Để sót tiên quyết, tín chỉ, học phí hoặc tốt nghiệp | Lập danh sách quyết định đã dùng kết quả cũ, chuyển đúng đầu mối thẩm quyền và ghi kết luận từng tác động; không tự sửa sĩ số hay thứ tự chờ |

## Checklist nghiệm thu

Trước khi chuyển yêu cầu cho triển khai hoặc vận hành, có thể đối chiếu các câu sau:

- [ ] Xác định đúng cơ sở, chương trình/khóa, kỳ, lớp và các lần đăng ký thuộc phạm vi.
- [ ] Có phương án gốc đã công bố và căn cứ xác định phần đã hoàn thành.
- [ ] Liệt kê đủ thay đổi trọng số, hình thức, thang điểm, rubric, điều kiện đạt, lịch và khối lượng.
- [ ] Có căn cứ chính sách cho thẩm quyền và cơ chế chuyển tiếp; không dùng đồng thuận thay cho thẩm quyền.
- [ ] Đã phân tích cả người bị giảm điểm, trường hợp chưa có đủ điểm và người có ngoại lệ.
- [ ] Các ví dụ tính toán dùng cùng đầu vào, đúng thang điểm, làm tròn và điều kiện đạt.
- [ ] Có cách xử lý điểm đang phúc khảo, rút học phần, học lại và thi bổ sung.
- [ ] Đổi phiên bản không làm mất điểm gốc, minh chứng, quyết định và kết quả đã công bố.
- [ ] Có kiểm tra đầu vào thay đổi giữa mô phỏng và áp dụng, cùng cách xử lý đợt áp dụng dở dang.
- [ ] Có thông báo dễ hiểu, đầu mối giải đáp và trạng thái rõ ràng cho người chưa được xử lý xong.
- [ ] Đã xác định tác động tới các quyết định học vụ liên quan và người có thẩm quyền xử lý.

Đầu ra tốt không chỉ là một bảng trọng số mới. Đó là một quyết định có thể thực hiện và giải trình: **đổi gì, cho ai, từ khi nào, theo căn cứ nào, bảo vệ kết quả đã có ra sao và xử lý hậu quả thế nào**.

## Bài thực hành

Sử dụng đúng bối cảnh CS-A, HV-CS-A-2026.1, KT-CS-A-2026.1 và v1/v2 ở mục 5. Các câu dưới đây độc lập, không cộng dồn quyết định ngoại lệ giữa các câu.

### Đề bài

1. SV-D có P = 70, Q = 40, F = 80. Tính tổng theo hai phương án và kết luận đề xuất v2 có lợi hay bất lợi về tổng điểm. Nếu v2 chưa được duyệt, hệ thống được dùng tổng nào để chốt?
2. Ở tuần 7, SV-E đã có P = 90, Q = 60 nhưng chưa thi F. Giảng viên khẳng định v2 chắc chắn giúp SV-E. Lập ba trường hợp F dưới/bằng/trên Q, nêu chiều thay đổi tổng và trạng thái được phép ghi lúc chưa có F.
3. Phòng học thực hành không sử dụng được nên giảng viên muốn đổi P thành một bài cá nhân, dù bài nhóm đã nộp và có điểm. Nêu ít nhất bốn nội dung phải quyết định ngoài trọng số.
4. Giả sử QD-CT-07 đã được duyệt đúng như mục 7.1. SV-F có P = 80, Q = 50, F = 70. Sau đó Q được phúc khảo lên 90. Tính lại hai tổng và nhánh được chọn; nêu lịch sử phải giữ.
5. Một kết quả đã công bố được sửa từ đạt thành không đạt, trong khi sinh viên đã có chỗ ở học phần tiên quyết tiếp theo và lớp đó đang có danh sách chờ. Viết kết luận có được tự hủy chỗ và đưa người đầu danh sách chờ vào không; lập danh sách căn cứ phải kiểm tra và nêu cách bảo vệ suất cuối nếu quyết định hủy được ban hành.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. T_v1 = 14 + 8 + 48 = **70,0**; T_v2 = 14 + 12 + 40 = **66,0**. SV-D giảm 4 điểm. Nếu không có quyết định hợp lệ thay đổi áp dụng, tiếp tục v1 và các điều kiện đạt của v1, không dùng v2 chỉ vì đã cấu hình xong.
2. Chênh lệch là 0,10 × (60 − F). V2 tăng tổng khi F dưới 60, bằng khi F bằng 60 và giảm khi F trên 60. Chưa có F thì không thể khẳng định chắc chắn có lợi; giữ Chưa hoàn tất khi F chưa có hợp lệ, không chốt điểm học phần hoặc ghi thiếu điểm thành 0, vì dấu của chênh lệch còn phụ thuộc F.
3. Cần quyết định xử lý bài/điểm nhóm đã có, độ tương đương chuẩn đầu ra và rubric của bài cá nhân, công sức và thời gian làm thêm, lịch/điều kiện tiếp cận, phương án ngoại lệ và thẩm quyền phê duyệt. Sự cố phòng không tự làm mất giá trị một bài đã hoàn thành.
4. Trước phúc khảo: T_v1 = 16 + 10 + 42 = **68,0**; T_v2 = 16 + 15 + 35 = **66,0**, chọn 68,0. Sau phúc khảo: T_v1 = 16 + 18 + 42 = **76,0**; T_v2 = 16 + 27 + 35 = **78,0**, chọn 78,0. F = 70 thỏa điểm sàn. Phải giữ Q cũ/mới, quyết định phúc khảo, hai lần tính, căn cứ QD-CT-07 và lịch sử công bố; không giữ nhánh v1 chỉ vì trước đây nó cao hơn.
5. Không tự làm chỉ vì kết quả tính lại không đạt. Phải kiểm tra quyết định điều chỉnh điểm, chương trình áp dụng cho khóa và quy định đánh giá tiên quyết theo mốc, quy trình xử lý đăng ký đã duyệt, cùng quy tắc tranh suất/danh sách chờ của cơ sở. Nếu được quyết định hủy hoặc khôi phục chỗ, thực hiện qua quy trình đăng ký để tránh hai người cùng chiếm suất cuối và bảo toàn thứ tự chờ hợp lệ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đổi trọng số khác với sửa điểm cấu phần do nhập nhầm, dù cả hai có thể làm thay đổi tổng điểm?
2. Quyết định cho một lớp học phần có tự áp dụng cho toàn học phần hoặc mọi lần đăng ký của cùng sinh viên không?
3. Khi nào phép chọn tổng cao hơn giữa hai phương án không đủ để xác định kết quả Đạt?
4. Vì sao xác nhận đã đọc thông báo không thể được lưu như đồng ý chọn phương án chuyển tiếp?
5. Hai phiên bản cùng đo một chuẩn đầu ra và có tổng trọng số 100% đã đủ để kết luận công bằng chưa?
6. Vì sao một đợt chuyển phương án mới hoàn thành 25/40 người chưa được đánh dấu Đã đối soát cho cả lớp?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đổi trọng số thay quy tắc kết hợp các điểm và cần căn cứ đổi phương án; sửa nhập nhầm khôi phục điểm đúng theo minh chứng. Trộn hai việc sẽ làm mất dấu điểm gốc và có thể bỏ qua phê duyệt học vụ.
2. Không. Quyết định phải xác định đúng lớp, kỳ và tập lần đăng ký; học phần có nhiều lớp và một sinh viên có thể có nhiều lần học. Lần thi bổ sung còn phải truy về đúng lần đăng ký và căn cứ tổ chức của nó.
3. Khi chưa đủ điểm hợp lệ, không thỏa điều kiện điểm sàn hoặc hai phương án khác thang/điều kiện đạt mà chưa có quy tắc chuyển tiếp tương ứng. Chọn tổng cao không thể tự loại bỏ các điều kiện này; phép chọn cũng chỉ hợp lệ khi đã được phê duyệt.
4. Đã đọc chỉ chứng minh tiếp cận thông tin, còn lựa chọn cần hành vi và bằng chứng theo cơ chế được duyệt. Nếu hệ thống gộp hai trạng thái, người chưa lựa chọn có thể bị áp dụng nghĩa vụ mới ngoài căn cứ công bố.
5. Chưa. Vẫn phải xét độ tương đương đánh giá, công sức đã thực hiện, lịch, khả năng tiếp cận và tác động từng lần đăng ký; giá trị số học đúng không chứng minh mọi người có cơ hội tương đương.
6. Còn 15 người chưa có kết luận áp dụng và có thể có ngoại lệ hoặc lỗi. Cần lưu tiến độ từng người, tiếp tục an toàn, đối soát toàn phạm vi và không công bố một bảng kết quả trộn phiên bản ngoài cơ chế đã duyệt.

</details>

## Kết luận

Thay đổi cấu phần sau khi sinh viên đã học là thay đổi một cam kết học vụ đang được thực hiện. Phân tích đúng phải giữ được mối nối giữa chương trình áp dụng cho khóa, chính sách cơ sở, phiên bản đánh giá và từng lần đăng ký. Công thức đúng chỉ là một phần; kết quả còn phải đo đúng năng lực, xử lý công bằng phần đã hoàn thành và có thể truy nguyên mọi quyết định sau đó.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức để đối chiếu nguyên tắc thiết kế đánh giá, không phải căn cứ tự động cho phép hồi tố tại CS-A hay tại một cơ sở Việt Nam. Khi dùng thực tế, phải bổ sung quy chế cơ sở, phiên bản chương trình và quyết định áp dụng có hiệu lực cho trường hợp đang xử lý.

1. [QAA — UK Quality Code, Advice and Guidance: Assessment](https://www.qaa.ac.uk/docs/qaa/quality-code/advice-and-guidance-assessment.pdf).
   Tra cứu các nguyên tắc về sự phù hợp chuẩn đầu ra, độ tin cậy, công bằng và minh bạch của tiêu chí, trọng số và quy trình đánh giá; dùng để rà soát lý do và tác động khi đề xuất đổi cấu phần.
2. [ENQA và nhóm E4 — Standards and Guidelines for Quality Assurance in the European Higher Education Area, ESG 2015](https://www.enqa.eu/esg-standards-and-guidelines-for-quality-assurance-in-the-european-higher-education-area/).
   Đọc bản ESG 2015 từ trang chính thức, đặc biệt mục 1.3 về học tập và đánh giá lấy người học làm trung tâm; đối chiếu công bố tiêu chí, áp dụng nhất quán và thủ tục khiếu nại.
3. [European Commission — ECTS Users’ Guide 2015](https://education.ec.europa.eu/sites/default/files/document-library-docs/ects-users-guide_en.pdf).
   Tra cứu mục 3.5 về học, dạy và đánh giá, cùng mục 7.1 về Course Catalogue; đối chiếu mô tả học phần, chuẩn đầu ra và thông tin đánh giá khi quản lý phiên bản và công nhận tín chỉ.
