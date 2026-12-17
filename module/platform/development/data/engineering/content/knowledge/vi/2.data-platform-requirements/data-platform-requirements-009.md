# Ưu tiên trường hợp sử dụng theo giá trị và mức độ sẵn sàng dữ liệu

Một nền tảng dữ liệu có thể nhận đồng thời nhiều đề xuất: báo cáo dòng tiền, cảnh báo thiếu hàng, phân tích yêu cầu hỗ trợ và dự đoán khách rời bỏ. Đề xuất nào cũng có người cần, nhưng đội ngũ, thời gian và ngân sách không đủ để triển khai tất cả cùng lúc.

Ưu tiên tốt không đơn thuần là chọn ý tưởng có lợi ích được mô tả lớn nhất, cũng không phải chọn bảng dễ nạp nhất. Cần kết hợp giá trị của quyết định sẽ được cải thiện với bằng chứng rằng dữ liệu có thể hỗ trợ quyết định đó. Từ đây mới xác định nên triển khai, thử nghiệm, làm công việc chuẩn bị dữ liệu hay tạm hoãn.

Trong kỹ thuật dữ liệu, kết quả ưu tiên định hướng thứ tự xây nguồn tiếp nhận, mô hình warehouse hoặc lakehouse, pipeline theo lô hoặc liên tục, các phép biến đổi dbt và Spark, kiểm tra chất lượng, lineage và năng lực vận hành DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả một trường hợp sử dụng bằng người dùng, quyết định, đầu ra và thước đo thành công.
- Phân biệt giá trị nghiệp vụ với mức độ hấp dẫn về công nghệ.
- Đánh giá mức sẵn sàng dữ liệu dựa trên bằng chứng về nguồn, ngữ nghĩa, chất lượng, quyền và vận hành.
- Sử dụng điều kiện bắt buộc, ma trận và điểm số để hỗ trợ quyết định ưu tiên.
- Phân biệt một dự án cung cấp giá trị trực tiếp với công việc nền tảng giúp nhiều dự án khả thi hơn.
- Lập danh mục triển khai có phụ thuộc, chủ sở hữu, giới hạn thử nghiệm và thời điểm xem xét lại.

## 2. Trường hợp sử dụng cần cụ thể đến mức nào?

“Xây lakehouse”, “dùng Spark” hoặc “làm dữ liệu thời gian thực” mô tả hướng kỹ thuật. Chúng chưa cho biết ai sẽ dùng kết quả và điều gì thay đổi khi đầu ra được cung cấp.

Một trường hợp sử dụng đủ rõ thường có dạng:

> Khi tình huống X xảy ra, nhóm Y cần đầu ra Z trong thời gian T để thực hiện hành động A; kết quả được đánh giá bằng chỉ số M so với đường cơ sở đã thống nhất.

Ví dụ:

> Trước cuộc họp vận hành lúc 09:00, nhóm tài chính cần bảng dòng tiền ngày trước đã được đối soát để xác định khoản chênh lệch cần xử lý; thành công được đo bằng thời gian chuẩn bị báo cáo, thời gian phát hiện chênh lệch và tỷ lệ kỳ báo cáo đạt hợp đồng dữ liệu.

Mô tả này giúp đặt các câu hỏi thiết kế: dòng tiền được ghi nhận theo ngày nào, cần đủ nguồn nào, chấp nhận số liệu tạm không, và ai xử lý khi đối soát không khớp.

### 2.1. Phiếu đề xuất tối thiểu

| Mục | Nội dung cần ghi |
|---|---|
| Người dùng và chủ sở hữu | Ai dùng, ai chịu trách nhiệm về lợi ích và định nghĩa? |
| Quyết định hoặc hành động | Đầu ra sẽ giúp thực hiện việc gì khác hiện tại? |
| Đường cơ sở | Hiện mất bao lâu, sai ở đâu, tốn công gì, bỏ lỡ điều gì? |
| Đầu ra tối thiểu | Bảng, báo cáo, API, cảnh báo hoặc tập dữ liệu nào là đủ cho bước đầu? |
| Nhu cầu dữ liệu | Nguồn, grain, khóa, lịch sử, độ tươi, đầy đủ và chính xác cần có |
| Mức phục vụ | Hạn sẵn sàng, độ trễ, thời gian hỗ trợ và hậu quả khi lỗi |
| Thước đo thành công | Chỉ số đầu ra kỹ thuật và chỉ số kết quả sử dụng |
| Phụ thuộc và giới hạn | Quyền, người phụ trách, hệ thống nguồn, thời hạn và nguồn lực |
| Điều chưa biết | Giả định nào có thể làm thay đổi tính khả thi hoặc lợi ích? |

Không cần hoàn thiện mọi chi tiết trước khi tiếp nhận ý tưởng. Nhưng trước khi cam kết triển khai, những điều có thể làm dự án thất bại phải được nhận diện và có cách kiểm chứng.

## 3. Giá trị nằm ở quyết định được cải thiện

### 3.1. Các dạng giá trị thường gặp

- **Tiết kiệm công việc:** giảm tổng hợp thủ công, đối soát lặp lại hoặc thời gian tìm dữ liệu.
- **Cải thiện quyết định:** phát hiện sớm thiếu hàng, xác định chênh lệch hoặc phân bổ nguồn lực tốt hơn.
- **Giảm rủi ro và sai sót:** hạn chế báo cáo sai, bỏ sót đối tượng hoặc sử dụng dữ liệu không đúng phạm vi.
- **Mở khả năng mới:** tạo đầu vào cho một sản phẩm, dịch vụ hoặc quy trình chưa thể thực hiện.
- **Tạo năng lực dùng chung:** chuẩn hóa nguồn, khóa và định nghĩa để giảm công việc lặp giữa nhiều nhóm.

Một lợi ích phải có người tiếp nhận và hành động tương ứng. Cảnh báo nhanh hơn không tạo giá trị rõ ràng nếu không có ai xử lý cảnh báo hoặc không còn thời gian can thiệp.

### 3.2. Phân biệt lợi ích kỳ vọng với lợi ích đã quan sát

Một đề xuất có thể nói “sẽ tiết kiệm 40 giờ mỗi tháng”. Cần hỏi con số đến từ đâu, công việc nào thực sự biến mất, và ai xác nhận. Có thể dùng đo thời gian hiện tại, nhật ký vận hành hoặc một thử nghiệm nhỏ để tạo đường cơ sở.

Ví dụ học tập:

```text
Hiện tại: 2 người × 1,5 giờ/ngày × 20 ngày = 60 giờ công mỗi tháng
Sau thử nghiệm: 2 người × 0,5 giờ/ngày × 20 ngày = 20 giờ công mỗi tháng
Phần thời gian giảm quan sát được = 40 giờ công mỗi tháng
```

Đây là **giờ công**, không phải 40 giờ rút ngắn trên lịch. Cũng chưa thể gọi toàn bộ là tiền tiết kiệm thực nhận nếu tổ chức chỉ phân bổ lại thời gian sang việc khác. Cần ghi đúng đơn vị và ý nghĩa lợi ích.

Trong tài liệu thông thường, có thể viết đơn giản “60 giờ công xuống 20 giờ công mỗi tháng” để tránh nhầm với thời lượng của một cá nhân. Kết quả thử nghiệm còn phụ thuộc phạm vi dữ liệu và thời kỳ quan sát.

### 3.3. Không đếm lợi ích hai lần

Nếu hai báo cáo cùng loại bỏ một công việc đối soát thủ công, không được cộng toàn bộ số giờ giảm của mỗi báo cáo như thể đó là hai công việc độc lập.

Tương tự, chuẩn hóa nguồn khách hàng có thể giúp cả báo cáo và mô hình. Có thể ghi lợi ích mở đường của nguồn dùng chung, nhưng không cộng lại toàn bộ lợi ích của các dự án sử dụng nó vào mọi hạng mục nền tảng.

Khi đo kết quả nghiệp vụ, cần xem những thay đổi khác cùng thời gian. Doanh thu tăng sau khi có dashboard không tự chứng minh dashboard tạo ra toàn bộ mức tăng đó. Thử nghiệm có đối chứng hoặc thiết kế đánh giá phù hợp giúp phân biệt ảnh hưởng khi cần.

## 4. Mức độ sẵn sàng dữ liệu là khả năng đáp ứng yêu cầu cụ thể

Một nguồn đã tồn tại không có nghĩa là đã sẵn sàng cho mọi mục đích. Bảng trạng thái hiện tại có thể đủ cho báo cáo vận hành nhưng không đủ để huấn luyện mô hình cần lịch sử đúng thời điểm.

Hãy đánh giá mức sẵn sàng so với hợp đồng của trường hợp sử dụng, thay vì hỏi nguồn “tốt hay xấu” một cách chung chung.

### 4.1. Nguồn và khả năng tiếp nhận

Các câu hỏi cần kiểm chứng:

- Nguồn thực sự có trường cần thiết hay chỉ được nhắc đến trong tài liệu?
- Có cách đọc được phép và được hỗ trợ không?
- Có thể tiếp nhận trong giới hạn tải của hệ thống nguồn không?
- Nguồn có snapshot, thay đổi tăng dần, CDC hay sự kiện nghiệp vụ?
- Xóa, cập nhật, phát lại và thay đổi schema được biểu diễn thế nào?
- Ai chịu trách nhiệm khi nguồn thay đổi hoặc ngừng cung cấp?

Một tệp xuất thủ công dùng trong thử nghiệm chưa chứng minh có một nguồn tiếp nhận ổn định cho vận hành hằng ngày.

### 4.2. Độ bao phủ và lịch sử

Xác định tập thực thể, thời gian, khu vực và trạng thái cần có. Với dữ liệu học máy, kiểm tra cả nhãn và thời điểm thông tin thực sự khả dụng khi dự đoán.

Ví dụ, muốn dự báo theo mùa nhưng chỉ có sáu tuần dữ liệu thì vấn đề không thể giải quyết bằng việc dùng một công cụ biến đổi mạnh hơn. Có thể cần đổi phạm vi, dùng nguồn khác hoặc dành thời gian tích lũy lịch sử.

Cần phân biệt “không có dữ liệu” với “chưa có quyền đọc” và “có dữ liệu nhưng không hiểu được ý nghĩa”. Ba vấn đề này có đường giải quyết khác nhau.

### 4.3. Ngữ nghĩa, khóa và chất lượng

Những điểm cần làm rõ gồm:

- Grain của mỗi bảng hoặc sự kiện.
- Khóa thực thể, khóa sự kiện và cách nối nguồn.
- Ý nghĩa trạng thái, đơn vị, tiền tệ, múi giờ và ngày nghiệp vụ.
- Tỷ lệ thiếu, trùng, xung đột và sự kiện đến muộn.
- Nguồn tham chiếu hoặc cách đối soát các chỉ tiêu quan trọng.

Một tỷ lệ khóa không rỗng cao không chứng minh khóa nối đúng giữa hai hệ thống. Một tổng tiền khớp không chứng minh từng giao dịch đúng nếu có sai số bù nhau.

### 4.4. Quyền, mục đích và vòng đời

Khả năng kỹ thuật để đọc không thay thế việc xác định dữ liệu được phép dùng cho mục đích đề xuất. Cần biết phạm vi người dùng, trường được lấy, dữ liệu được chia sẻ, thời hạn và cách xử lý bản sao hoặc xóa.

Nếu điều kiện sử dụng bắt buộc chưa được xác định, đây có thể là điểm chặn triển khai. Không nên bù nó bằng điểm giá trị cao trong một công thức tổng hợp.

### 4.5. Chủ sở hữu và khả năng vận hành

Một đầu ra cần người chịu trách nhiệm về định nghĩa, pipeline và cách dùng. Mức sẵn sàng còn phụ thuộc:

- Có người xử lý cảnh báo và dữ liệu lỗi không?
- Có thể chạy lại hoặc backfill đúng phạm vi không?
- Có phép đo độ tươi, đầy đủ và điều kiện công bố không?
- Người dùng có thể truy cập và hiểu trạng thái dữ liệu không?
- Nguồn lực để duy trì pipeline sau triển khai đã được tính chưa?

Một bản thử nghiệm có kết quả tốt không tự trở thành dịch vụ vận hành khi người viết chương trình không còn theo dõi thủ công mỗi ngày.

## 5. Tách điều kiện bắt buộc khỏi điểm ưu tiên

### 5.1. Những điều kiện có thể là điểm chặn

Tùy tổ chức và trường hợp sử dụng, các điều kiện bắt buộc có thể gồm:

- Mục đích và phạm vi sử dụng đã được xác định là phù hợp.
- Có chủ sở hữu nghiệp vụ nhận đầu ra và chịu trách nhiệm sử dụng.
- Nguồn tối thiểu cần thiết tồn tại hoặc có kế hoạch khả thi để tạo.
- Không vi phạm một ràng buộc bắt buộc về dữ liệu hoặc hệ thống.
- Có cách giới hạn hậu quả khi thử nghiệm, đặc biệt với quyết định tự động.

Điểm chặn không nhất thiết có nghĩa bỏ vĩnh viễn ý tưởng. Nó có nghĩa chưa cam kết triển khai theo phạm vi hiện tại. Có thể tiếp tục công việc làm rõ, chuẩn bị hoặc thử bằng dữ liệu tổng hợp trong phạm vi được phép.

### 5.2. Điểm số không tạo ra sự cho phép

Giả sử một đề xuất có giá trị 5/5 nhưng chưa được xác nhận phạm vi sử dụng dữ liệu cá nhân. Điểm giá trị không thay đổi điều kiện đó. Bảng ưu tiên nên ghi rõ trạng thái chờ và việc cần giải quyết, thay vì cho điểm 0 ở một tiêu chí rồi để các điểm khác bù lại.

Tương tự, một báo cáo buộc phải có theo cam kết đã được xác định có thể được xếp vào nhóm công việc bắt buộc. Vẫn cần đánh giá khả thi và nguồn lực, nhưng không nên cạnh tranh với các ý tưởng tùy chọn chỉ bằng một tổng điểm chung.

## 6. Dùng ma trận giá trị và mức sẵn sàng

|  | Mức sẵn sàng dữ liệu cao | Mức sẵn sàng dữ liệu thấp |
|---|---|---|
| Giá trị cao | Ưu tiên đưa vào kế hoạch triển khai nếu nguồn lực và điều kiện bắt buộc phù hợp | Làm rõ và đầu tư chuẩn bị dữ liệu; thử nghiệm giới hạn để kiểm chứng giả định lớn |
| Giá trị thấp | Cân nhắc việc nhỏ, chi phí thấp hoặc gộp cùng nhu cầu khác; tránh để chiếm phần lớn năng lực | Tạm hoãn, đổi phạm vi hoặc loại khỏi danh mục hiện tại |

“Cao” và “thấp” phải được định nghĩa trong bối cảnh danh mục. Một việc giá trị vừa phải nhưng chỉ cần vài ngày có thể phù hợp trong lúc chờ một phụ thuộc của việc lớn. Tuy nhiên, không nên để toàn bộ đội ngũ liên tục chọn việc dễ khiến các nhu cầu quan trọng không bao giờ được chuẩn bị.

Ma trận giúp chọn **loại hành động**, không chỉ tạo thứ tự một, hai, ba. Kết quả có thể là triển khai một trường hợp, làm khảo sát nguồn cho trường hợp thứ hai và tạm hoãn trường hợp thứ ba.

## 7. Thiết kế thang điểm có thể giải thích

Một mô hình đơn giản có thể dùng hai điểm riêng: giá trị `V` và mức sẵn sàng `R`. Chi phí và thời lượng được ghi riêng để tránh tạo một con số trông chính xác nhưng che nhiều giả định.

### 7.1. Điểm giá trị

Ví dụ thang từ 1 đến 5, được định nghĩa và hiệu chỉnh cho một danh mục cụ thể:

| Thành phần giá trị | Câu hỏi | Trọng số minh họa |
|---|---|---:|
| Tác động | Nếu đầu ra được dùng tốt, quyết định hoặc công việc cải thiện đáng kể thế nào? | 40% |
| Phạm vi/tần suất sử dụng | Bao nhiêu hoạt động có ích sẽ sử dụng, với tần suất nào? | 20% |
| Tính cấp thiết | Trì hoãn gây mất cơ hội hoặc ảnh hưởng thế nào? | 20% |
| Phù hợp mục tiêu | Có hỗ trợ mục tiêu và trách nhiệm đang được ưu tiên không? | 20% |

```text
V = 0,4 × tác động
  + 0,2 × phạm vi/tần suất
  + 0,2 × cấp thiết
  + 0,2 × phù hợp mục tiêu
```

Cần có mô tả cho các mức điểm, chẳng hạn mức 1 là ảnh hưởng nhỏ, cục bộ và chưa có bằng chứng rõ; mức 3 có vấn đề được xác nhận và lợi ích có thể đo; mức 5 giải quyết nhu cầu quan trọng với chủ sở hữu và bằng chứng mạnh. Sau đó điều chỉnh mô tả riêng cho từng thành phần.

Không cố tình tăng điểm tần suất chỉ vì dashboard được mở nhiều. Việc sử dụng phải liên quan một hành động hoặc nhu cầu có ý nghĩa.

### 7.2. Điểm mức sẵn sàng

Trong ví dụ này, dùng bốn nhóm có trọng số bằng nhau:

1. Nguồn và đường tiếp nhận.
2. Độ bao phủ và lịch sử.
3. Ngữ nghĩa và chất lượng.
4. Chủ sở hữu và khả năng vận hành.

```text
R = (nguồn + bao phủ + ngữ nghĩa/chất lượng + vận hành) / 4
```

Một thang bằng chứng tham khảo:

| Mức | Bằng chứng về nhóm tiêu chí đang xét |
|---:|---|
| 0 | Chưa xác định được hoặc không có bằng chứng |
| 1 | Đã nhận diện nhu cầu hoặc nguồn, còn thiếu thông tin quan trọng |
| 2 | Có dữ liệu mẫu hoặc khảo sát ban đầu, chưa đủ đại diện |
| 3 | Có thử nghiệm theo phạm vi cụ thể và biết các khoảng trống chính |
| 4 | Đã kiểm chứng trên dữ liệu đại diện, các giới hạn còn lại có cách xử lý |
| 5 | Đã có bằng chứng đáp ứng ổn định trong phạm vi yêu cầu, trách nhiệm và vận hành rõ |

Mức 0 nghĩa là chưa có bằng chứng, không tự có nghĩa khả thi bằng 0. Ngược lại, trung bình cao có thể che một thành phần thấp. Nếu trường hợp sử dụng bắt buộc cần hai năm lịch sử nhưng nguồn chỉ có một tháng, phải thể hiện giới hạn đó trực tiếp, dù các nhóm khác đạt điểm 5.

Quyền và mục đích sử dụng trong ví dụ được xử lý như điều kiện bắt buộc, không nằm trong phép trung bình để bù điểm.

### 7.3. Điểm tổng chỉ dùng cho tập ứng viên phù hợp

Có thể dùng một điểm thảo luận:

```text
P = 0,6 × V + 0,4 × R
```

Đây là trọng số minh họa, không phải chuẩn chung. Chỉ so sánh những ứng viên đã vượt điều kiện bắt buộc và có phạm vi tương đối tương thích. Giữ cả `V`, `R`, các khoảng trống và chi phí bên cạnh `P`.

Không kết luận rằng chênh lệch 0,02 điểm đủ quyết định thứ tự khi các đầu vào đều là nhận định có bất định. Cần xem xét độ tin cậy, năng lực đội ngũ, phụ thuộc và lợi ích của việc giảm điều chưa biết.

## 8. Tình huống: chọn việc cho một nền tảng thương mại

Tất cả dữ kiện và điểm số trong phần này là giả định phục vụ học tập. Các ước lượng công sức không phải cam kết triển khai.

### 8.1. Bốn đề xuất

| Mã | Trường hợp sử dụng | Hiện trạng và khoảng trống chính |
|---|---|---|
| A | Bảng dòng tiền ngày để đối soát trước cuộc họp vận hành | Nguồn thanh toán đã có đường tiếp nhận; cần hoàn thiện mô hình và điều kiện công bố |
| B | Cảnh báo thiếu hàng gần thời điểm xảy ra | Giá trị cao nhưng lịch sử tồn kho thiếu, thời điểm cập nhật không nhất quán, chưa có đối soát nguồn |
| C | Báo cáo khối lượng hỗ trợ theo ngày và nhóm vấn đề | Nguồn khá đầy đủ, định nghĩa có thể xác nhận, phạm vi đầu ra nhỏ |
| D | Dự đoán khách rời bỏ để chọn hành động chăm sóc | Chưa chốt mục đích/phạm vi dùng dữ liệu hành vi, nhãn và lịch sử còn hạn chế |

Giả sử A, B và C đã vượt các điều kiện bắt buộc để khảo sát và triển khai trong phạm vi đề xuất. D còn chờ quyết định về phạm vi sử dụng, nên không được đưa vào tập ứng viên cam kết triển khai.

### 8.2. Tính điểm giá trị

| Mã | Tác động | Phạm vi/tần suất | Cấp thiết | Phù hợp mục tiêu | V |
|---|---:|---:|---:|---:|---:|
| A | 5 | 5 | 4 | 5 | 4,8 |
| B | 5 | 5 | 5 | 5 | 5,0 |
| C | 3 | 4 | 3 | 3 | 3,2 |
| D | 4 | 3 | 3 | 4 | 3,6 |

D vẫn có thể có nhận định sơ bộ về giá trị để hiểu lý do cần làm rõ. Việc ghi điểm giá trị không thay đổi trạng thái chưa đủ điều kiện triển khai.

### 8.3. Tính mức sẵn sàng

| Mã | Nguồn | Bao phủ/lịch sử | Ngữ nghĩa/chất lượng | Vận hành | R |
|---|---:|---:|---:|---:|---:|
| A | 5 | 4 | 5 | 4 | 4,50 |
| B | 2 | 2 | 1 | 2 | 1,75 |
| C | 5 | 4 | 4 | 5 | 4,50 |
| D | 4 | 2 | 2 | 2 | 2,50 |

Điểm của B chỉ ra lý do chưa nên hứa hẹn một cảnh báo vận hành hoàn chỉnh: ngữ nghĩa và chất lượng chưa đủ rõ, không chỉ thiếu compute. Với D, điểm kỹ thuật được ghi để theo dõi khoảng trống, nhưng chưa thay thế điều kiện về mục đích và phạm vi.

### 8.4. Tổng hợp để quyết định hành động

| Mã | V | R | P cho tập đủ điều kiện | Công sức sơ bộ, ngày công | Hướng hành động |
|---|---:|---:|---:|---|---|
| A | 4,8 | 4,50 | 4,68 | 15–25 | Ưu tiên xây đầu ra tối thiểu có đối soát |
| B | 5,0 | 1,75 | 3,70 | 40–70 | Thực hiện khảo sát và chuẩn bị dữ liệu có giới hạn trước khi cam kết sản phẩm |
| C | 3,2 | 4,50 | 3,72 | 8–12 | Cân nhắc tiếp sau A hoặc song song nếu không tranh chấp người và phụ thuộc |
| D | 3,6 | 2,50 | Chưa xếp hạng triển khai | 25–45 | Làm rõ phạm vi; chỉ tiếp tục những hoạt động khảo sát được phép |

Các khoảng công sức giả định bao gồm phần xây, kiểm tra và bàn giao vận hành trong phạm vi đã mô tả. Ngày công không phải số ngày lịch: 20 ngày công không tự trở thành 10 ngày lịch chỉ vì bố trí hai người, do phụ thuộc và công việc khó chia song song.

A có thể là việc triển khai đầu tiên vì vừa có giá trị cao vừa có bằng chứng dữ liệu tốt. C và B có `P` gần nhau, nhưng hướng hành động khác nhau: C có thể tạo một đầu ra nhỏ sớm; B cần giảm khoảng trống dữ liệu để bảo vệ một cơ hội giá trị lớn.

### 8.5. Không biến kết quả thành “chỉ làm việc dễ”

Nếu đội ngũ chỉ triển khai A rồi liên tục nhận các báo cáo giống C, B có thể mãi không khả thi. Có thể dành một phần năng lực phù hợp cho công việc chuẩn bị B: xác định grain tồn kho, đối soát trạng thái và kiểm chứng độ trễ nguồn.

Phần năng lực đó cần được đưa vào kế hoạch thực sự, không coi là việc phụ miễn phí. Sau một khoảng khảo sát được giới hạn trước, cập nhật bằng chứng và quyết định tiếp tục, thu hẹp hay dừng.

## 9. Công việc nền tảng: đánh giá theo phụ thuộc và khả năng dùng lại

### 9.1. Tách đầu ra người dùng với năng lực hỗ trợ

Một nguồn tiếp nhận thanh toán chuẩn hóa có thể phục vụ bảng dòng tiền, phân tích hành vi mua và đối soát hoàn tiền. Đây là năng lực dùng chung. Việc xây catalog, quản lý quyền hoặc cơ chế công bố cũng có thể hỗ trợ nhiều đầu ra.

Nên lập sơ đồ phụ thuộc:

```mermaid
flowchart TD
    S[Nguồn thanh toán được kiểm soát] --> A[Bảng dòng tiền ngày]
    S --> E[Phân tích thanh toán]
    S --> F[Đối soát hoàn tiền]
    I[Định nghĩa và khóa tồn kho] --> B[Cảnh báo thiếu hàng]
    Q[Kiểm tra chất lượng và lineage] --> A
    Q --> B
    Q --> E
```

Không nên tính cùng chi phí nguồn thanh toán đầy đủ cho từng trường hợp sử dụng rồi cộng tất cả, nếu đó thực sự là cùng một hạng mục dùng chung. Ngược lại, cũng không giả định khả năng dùng lại miễn phí: mỗi đầu ra vẫn có hợp đồng, kiểm tra và tải riêng.

### 9.2. Tránh xây nền tảng không có người dùng gần hạn

“Có thể sẽ cần cho mọi thứ” chưa phải bằng chứng đủ để triển khai một lớp phức tạp. Một năng lực nền tảng nên có các trường hợp sử dụng cụ thể, phạm vi tối thiểu, chủ sở hữu và cách đo mức sử dụng hoặc chi phí giảm.

Ví dụ, không cần triển khai Spark chỉ vì nó nằm trong danh mục công nghệ của nền tảng. Nếu A có thể đáp ứng bằng SQL trên engine hiện tại với chi phí phù hợp, nên dùng cách đó và giữ khả năng thay đổi khi có bằng chứng quy mô.

Tương tự, lakehouse có thể là lựa chọn kiến trúc phù hợp với các yêu cầu đã xác định, nhưng “di chuyển toàn bộ dữ liệu” cần được chia thành các đầu ra và phụ thuộc có thể nghiệm thu. Giá trị của việc di chuyển phải gắn với năng lực hoặc hạn chế được giải quyết.

## 10. Dùng thử nghiệm để giảm điều chưa biết

### 10.1. Phân biệt thử nghiệm dữ liệu với sản phẩm vận hành

Một thử nghiệm nên trả lời một câu hỏi có khả năng làm thay đổi quyết định, chẳng hạn:

- Có thể ghép thanh toán với đơn bằng khóa đáng tin cậy không?
- Có đủ dữ liệu để đo đúng trạng thái tồn kho tại thời điểm cần cảnh báo không?
- Có bao nhiêu phần trăm nhãn đủ thời gian quan sát?
- Nguồn có thể cung cấp thay đổi trong giới hạn độ trễ cần thiết không?

Thử nghiệm cần có phạm vi, thời lượng hoặc ngân sách công sức, dữ liệu được phép dùng, tiêu chí kết luận và người quyết định bước tiếp theo.

### 10.2. Ví dụ thử nghiệm cho B

Trong một phạm vi kho hàng và khoảng dữ liệu được phép, nhóm có thể:

1. Ghi rõ grain của thay đổi tồn kho và khóa sản phẩm/kho.
2. So sánh một chuỗi thay đổi với snapshot tham chiếu tại các mốc đã chọn.
3. Đo phần cập nhật đến muộn hoặc không có thời điểm đáng tin cậy.
4. Mô phỏng cảnh báo mà chưa tác động tới quyết định nhập hàng thật.
5. Kết luận liệu cần đổi nguồn, tích lũy lịch sử hoặc giảm mức độ thời gian thực.

Không có dữ liệu đủ để dựng trạng thái không đồng nghĩa với mô hình cảnh báo sai; đó là kết quả cho thấy giả định đầu vào chưa đạt. Một thử nghiệm giúp dừng sớm phạm vi không khả thi cũng có giá trị vì giảm công sức triển khai sai hướng.

### 10.3. Tiêu chí dừng cần được đặt trước

Có thể đặt các câu hỏi kết thúc như:

- Đã có khóa nối đủ tin cậy cho phạm vi yêu cầu chưa?
- Những sai lệch quan trọng có giải thích và xử lý được không?
- Có người sở hữu nguồn và chấp nhận trách nhiệm cung cấp không?
- Phạm vi tối thiểu có còn tạo hành động hữu ích không?

Nếu sau giới hạn khảo sát vẫn không trả lời được, cần đưa ra quyết định cụ thể. Kéo dài thử nghiệm mà không giảm điều chưa biết làm danh mục tiêu tốn nguồn lực nhưng không tiến gần đầu ra.

## 11. Từ ưu tiên thành kế hoạch thực hiện

Một kế hoạch hữu ích nên thể hiện cả hạng mục cung cấp giá trị lẫn hạng mục chuẩn bị:

| Hạng mục | Đầu ra của giai đoạn | Điều kiện hoàn tất | Quyết định tiếp theo |
|---|---|---|---|
| A: triển khai tối thiểu | Bảng dòng tiền có định nghĩa, đối soát và hạn công bố | Đạt các ca kiểm tra, người dùng xác nhận và có chủ sở hữu vận hành | Mở rộng nguồn hoặc chỉ tiêu khi có nhu cầu |
| B: khảo sát dữ liệu | Báo cáo bằng chứng về khóa, lịch sử và độ trễ tồn kho | Giải thích được khoảng trống và phương án xử lý | Cam kết đầu ra giới hạn, chuẩn bị thêm hoặc hoãn |
| C: chuẩn bị phạm vi | Phiếu đề xuất và mô hình đầu ra nhỏ | Có định nghĩa, người dùng, ước lượng và quyền | Xếp lịch theo năng lực còn lại |
| D: làm rõ điều kiện | Quyết định về mục đích và phạm vi dữ liệu | Bên có trách nhiệm chốt hướng xử lý | Đánh giá lại kỹ thuật hoặc tạm dừng |

Mỗi việc cần người chịu trách nhiệm, phụ thuộc và giới hạn công việc đang làm. Việc mở cùng lúc quá nhiều đề xuất có thể làm mọi đầu ra chậm hơn dù mỗi đề xuất đều có ưu tiên cao trên giấy.

Không nên coi triển khai code là điểm hoàn tất duy nhất. Với pipeline dữ liệu, hoàn tất còn gồm kiểm tra, quyền, quan sát, hướng dẫn chạy lại, bàn giao và việc người dùng nhận được đầu ra đúng mục đích.

## 12. Cập nhật ưu tiên khi bằng chứng thay đổi

Ưu tiên là một quyết định theo thời điểm, không phải thuộc tính cố định của một ý tưởng. Nên xem lại khi:

- Nguồn mới được cung cấp hoặc nguồn cũ thay đổi.
- Một thử nghiệm xác nhận hoặc bác bỏ giả định quan trọng.
- Chủ sở hữu hoặc mục tiêu nghiệp vụ thay đổi.
- Chi phí, phụ thuộc hoặc yêu cầu phục vụ thay đổi đáng kể.
- Đầu ra đã cung cấp nhưng không được dùng hoặc không tạo kết quả như kỳ vọng.
- Công việc bắt buộc hoặc sự cố vận hành làm thay đổi năng lực triển khai.

Lưu phiên bản điểm, bằng chứng và lý do quyết định. Không cần chấm lại toàn bộ danh mục sau mọi thay đổi nhỏ; tập trung vào thay đổi có thể làm khác hành động.

Sau triển khai, đối chiếu lợi ích kỳ vọng với kết quả quan sát. Nếu pipeline chạy ổn nhưng người dùng vẫn làm thủ công, cần tìm nguyên nhân: định nghĩa chưa phù hợp, đầu ra quá muộn, chưa có quy trình tiếp nhận hay công việc cũ chưa được thay thế.

## 13. Các sai lầm thường gặp

### Ưu tiên theo người đề xuất có tiếng nói lớn nhất

Cần ghi người dùng, hành động và bằng chứng cho mọi đề xuất bằng cùng một mẫu. Trách nhiệm điều phối vẫn cần, nhưng tiêu chí và quyết định nên giải thích được.

### Ưu tiên theo độ dễ mà bỏ qua giá trị

Đội ngũ có thể hoàn thành nhiều bảng nhưng không cải thiện quyết định nào đáng kể. Giữ một danh mục công việc chuẩn bị cho cơ hội giá trị cao, thay vì chỉ triển khai nguồn đã sạch.

### Ưu tiên theo công nghệ mới

Công cụ có thể hữu ích để học hoặc xây năng lực, nhưng cần phân biệt mục tiêu học tập với mục tiêu sản phẩm. Nếu là thử nghiệm công nghệ, ghi rõ câu hỏi và giới hạn của nó.

### Lấy dữ liệu mẫu đẹp làm bằng chứng vận hành

Mẫu nhỏ có thể không có cuối kỳ, thay đổi schema, sự kiện muộn hoặc trạng thái hiếm. Mức sẵn sàng cần dữ liệu đại diện và ca lỗi tương ứng với rủi ro của đầu ra.

### Coi điểm tổng là quyết định tự động

Các điểm dựa trên nhận định có thể bị sai hoặc thiên lệch. Dùng chúng để tìm bất đồng và câu hỏi cần kiểm chứng; giữ các điều kiện bắt buộc, thành phần điểm và phạm vi bằng chứng ở ngay bên cạnh.

### Không tính công việc duy trì

Một đầu ra có thể rẻ để viết nhưng đắt để đối soát, sửa lỗi và đáp ứng hạn công bố. Ước lượng cần bao gồm phần kiểm tra, điều phối, giám sát và bàn giao phù hợp, thay vì chỉ tính số ngày viết SQL.

## 14. Bài tập tự kiểm tra

### Bài 1: Viết lại đề xuất công nghệ

Một nhóm đề xuất: “Xây pipeline thời gian thực bằng Spark cho toàn bộ dữ liệu bán hàng”.

Hãy viết các câu hỏi cần làm rõ về người dùng, quyết định, độ tươi, nguồn, chất lượng và thước đo thành công trước khi xếp ưu tiên. Nêu một phạm vi thử nghiệm có thể thay thế lời hứa “toàn bộ”.

### Bài 2: Tính điểm và đọc đúng kết quả

Hai trường hợp sử dụng đã vượt điều kiện bắt buộc:

- X có `V = 4,5`, `R = 2,0`.
- Y có `V = 3,5`, `R = 4,0`.

Dùng công thức minh họa `P = 0,6V + 0,4R` để tính điểm. Sau đó giải thích vì sao chưa thể kết luận trường hợp có P cao hơn phải được triển khai trước mà không xem chi phí, phụ thuộc và loại hành động cần làm.

### Bài 3: Không dùng điểm để bù điều kiện bắt buộc

Một mô hình đề xuất có giá trị cao và dữ liệu đã nằm trong warehouse. Tuy nhiên, mục đích dùng một nhóm dữ liệu chưa được bên có trách nhiệm xác nhận.

Nên ghi trạng thái ưu tiên thế nào? Những công việc khảo sát nào có thể được cân nhắc trong phạm vi được phép, và điều gì không được suy ra chỉ từ việc dữ liệu đã có sẵn?

### Bài 4: Lợi ích dùng chung và công sức

Ba báo cáo cùng cần một nguồn thanh toán chuẩn hóa. Ước lượng nguồn dùng chung là 10 ngày công; mô hình phục vụ riêng cho mỗi báo cáo là 4 ngày công.

Nếu các hạng mục đúng như giả định và không có thêm công việc, tổng công sức là bao nhiêu? Vì sao không tính thành ba lần 14 ngày công? Cần khảo sát thêm gì trước khi coi nguồn là hoàn toàn dùng chung?

## 15. Gợi ý tự đối chiếu

**Bài 1:** Cần hỏi ai hành động trên dữ liệu, hành động thay đổi ra sao nếu dữ liệu mới hơn, giới hạn trễ nào có ý nghĩa, nguồn có thể cung cấp gì, tập dữ liệu kỳ vọng và cách chứng minh đúng. Có thể thử một nguồn, một nhóm sản phẩm hoặc một báo cáo với mục tiêu đo độ trễ và đối soát, rồi quyết định có cần xử lý liên tục và Spark hay không.

**Bài 2:** X có `P = 0,6 × 4,5 + 0,4 × 2,0 = 3,5`; Y có `P = 0,6 × 3,5 + 0,4 × 4,0 = 3,7`. Y có thể thuận lợi cho triển khai, X có thể cần chuẩn bị dữ liệu để bảo vệ cơ hội lớn hơn. Điểm không phản ánh toàn bộ công sức, thời hạn, phụ thuộc hoặc mức bất định, nên cần xem chúng trước khi chốt thứ tự.

**Bài 3:** Ghi là chờ làm rõ điều kiện bắt buộc, chưa cam kết triển khai theo phạm vi hiện tại. Có thể tiếp tục mô tả mục đích, rà danh mục và thiết kế thử bằng dữ liệu tổng hợp nếu phù hợp với quyền đã có. Không suy ra dữ liệu được phép dùng cho mục đích mới chỉ vì có thể truy vấn nó trong warehouse.

**Bài 4:** Công sức là `10 + 3 × 4 = 22 ngày công`. Tính ba lần 14 thành 42 ngày công đã đếm lặp phần nguồn. Tuy nhiên, cần xác nhận cùng grain, lịch sử, độ tươi, quyền và mức chất lượng có đáp ứng cả ba báo cáo không; nếu một đầu ra cần thêm điều kiện riêng thì phải tính phần bổ sung. Cũng cần xét khả năng các công việc chạy song song trước khi ước lượng thời lượng trên lịch.

## 16. Ghi nhớ

Ưu tiên trường hợp sử dụng cần nhìn đồng thời giá trị của hành động và bằng chứng dữ liệu có thể hỗ trợ hành động đó. Điều kiện bắt buộc được xử lý trước; điểm số, chi phí, phụ thuộc và mức bất định hỗ trợ lựa chọn hành động sau đó.

Kết quả tốt không chỉ là một danh sách xếp hạng. Nó là kế hoạch có đầu ra triển khai, công việc chuẩn bị dữ liệu, thử nghiệm giới hạn, trách nhiệm vận hành và thời điểm xem lại. Cách làm này giúp nền tảng dữ liệu phát triển theo nhu cầu có thể kiểm chứng, thay vì tích lũy công cụ, bảng và pipeline chưa rõ giá trị sử dụng.