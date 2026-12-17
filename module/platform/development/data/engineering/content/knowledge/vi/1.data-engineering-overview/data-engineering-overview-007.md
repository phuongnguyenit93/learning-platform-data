# Nhận diện đánh đổi giữa độ trễ, độ tin cậy, chi phí và độ phức tạp

Một nền tảng dữ liệu không thể được đánh giá chỉ bằng việc xử lý nhanh bao nhiêu bản ghi. Người dùng cần dữ liệu đúng lúc, đủ tin cậy để sử dụng, với chi phí có thể duy trì và một thiết kế mà đội ngũ thực sự vận hành được. Khi thay đổi một phần kiến trúc, Data Engineer cần nhận diện ảnh hưởng đến cả bốn mặt này.

Trong Data Engineering, các quyết định như chọn kho dữ liệu hay lakehouse, nạp theo lô hay thời gian thực, dùng phép biến đổi SQL với dbt hay xử lý phân tán bằng Spark đều phải gắn với nhu cầu cụ thể. Điều phối, kiểm tra chất lượng, lineage và DataOps giúp kiểm soát việc triển khai quyết định. Không có một công cụ tự động tối ưu đồng thời mọi tiêu chí.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Chuyển các yêu cầu “nhanh”, “ổn định” và “rẻ” thành tiêu chí có thể đo.
- Phân biệt độ trễ xử lý, độ trễ đầu cuối, độ mới và thời điểm chốt dữ liệu.
- Đánh giá độ tin cậy bằng điều kiện phục vụ dữ liệu thay vì chỉ bằng trạng thái job.
- Ước tính chi phí bao gồm tài nguyên, bảo trì và công sức vận hành.
- Nhận diện độ phức tạp trong thay đổi, điều tra và phục hồi hệ thống.
- Loại phương án vi phạm ràng buộc trước khi so sánh lợi ích của các phương án còn lại.

## 2. Bốn tiêu chí cần được định nghĩa trong cùng một bối cảnh

| Tiêu chí | Câu hỏi thực chất | Ví dụ điều kiện đo |
|---|---|---|
| Độ trễ | Sau khi dữ liệu phát sinh, bao lâu người dùng có kết quả cần thiết? | P95 từ lúc nguồn xác nhận đơn hàng đến lúc bảng phục vụ đọc được thay đổi |
| Độ tin cậy | Dịch vụ có tiếp tục cung cấp dữ liệu đáp ứng điều kiện đã thỏa thuận không? | Tỷ lệ lần đánh giá mà dữ liệu vừa truy cập được, đủ mới và đạt kiểm tra bắt buộc |
| Chi phí | Cần những nguồn lực nào để xây dựng và duy trì mức phục vụ đó? | Chi phí tài nguyên và vận hành theo tháng ở cùng khối lượng |
| Độ phức tạp | Khó đến mức nào để hiểu, thay đổi, điều tra và phục hồi hệ thống? | Số giao diện cần phối hợp, trạng thái phải khôi phục, công sức xử lý thay đổi |

Không tồn tại quy luật rằng giảm độ trễ luôn làm giảm độ tin cậy, hay tăng chi phí luôn làm hệ thống phức tạp hơn. Đầu tư vào tài nguyên, tự động hóa hoặc một dịch vụ được quản lý có thể đồng thời cải thiện nhiều mặt. Ngược lại, thêm nhiều thành phần dự phòng có thể tăng chi phí và gánh nặng vận hành.

Đánh đổi xuất hiện vì nhu cầu, nguồn lực và khả năng kỹ thuật đều có giới hạn. Muốn phân tích đúng, phải so sánh các phương án trong cùng phạm vi: cùng nguồn, khối lượng, loại truy vấn, quy tắc chất lượng và tình huống lỗi.

## 3. Độ trễ: nhanh ở đâu và nhanh đến mức nào?

### 3.1. Độ trễ đầu cuối khác thời gian chạy job

Một pipeline có thể biến đổi dữ liệu trong 10 giây nhưng phải đợi nguồn xuất tệp 6 giờ. Người dùng không nhận dữ liệu sau 10 giây.

```mermaid
flowchart LR
    A[Nguồn xác nhận thay đổi] --> B[Thu thập]
    B --> C[Đợi và xử lý]
    C --> D[Ghi và công bố]
    D --> E[Truy vấn hoặc ứng dụng sử dụng]
```

Khi đặt mục tiêu, cần chọn rõ điểm bắt đầu và điểm kết thúc. Ví dụ:

> Trong điều kiện phục vụ được thỏa thuận, 95% thay đổi đơn hàng phải đọc được ở bảng phân tích trong vòng 3 phút kể từ lúc nguồn xác nhận giao dịch.

Mục tiêu này khác với “95% job hoàn tất trong 3 phút”. Nó cũng chưa bao gồm thời gian làm mới dashboard nếu điểm kết thúc chỉ là bảng phân tích.

### 3.2. Trung bình có thể che giấu những trường hợp rất chậm

Giả sử phần lớn dữ liệu đến trong vài giây nhưng một nhóm bản ghi bị tồn đọng hàng chục phút. Độ trễ trung bình có thể vẫn thấp. Vì vậy thường cần quan sát các phân vị như P50, P95 hoặc P99, cùng số lượng dữ liệu chưa được xử lý.

P95 bằng 90 giây có nghĩa khoảng 95% quan sát trong tập đo có độ trễ không vượt 90 giây, theo phương pháp tính phân vị đã chọn. Nó không nói rằng mọi bản ghi đều dưới 90 giây. Cần nêu tập quan sát, khoảng thời gian đo và cách xử lý các bản ghi chưa hoàn tất. Chỉ đo các bản ghi thành công có thể bỏ quên chính phần dữ liệu bị kẹt.

Không nên dùng số liệu trung bình của ngày yên tĩnh để cam kết cho giờ cao điểm. Phân bố dữ liệu, khóa bị lệch và tốc độ ghi đích có thể làm thay đổi đáng kể độ trễ.

### 3.3. Độ mới không chứng minh dữ liệu đầy đủ

Độ mới mô tả dữ liệu phục vụ đã tiến đến thời điểm hoặc vị trí nào. Nếu chỉ lấy timestamp lớn nhất trong bảng, một bản ghi mới có thể khiến hệ thống có vẻ cập nhật dù một khoảng lớn dữ liệu trước đó chưa được nạp.

Cần phối hợp tín hiệu tiến độ nguồn, đối soát khóa hoặc số lượng trong cùng phạm vi, cùng những kiểm tra phù hợp. “Có dữ liệu mới” và “đã xử lý đủ đến mốc này” là hai phát biểu khác nhau.

### 3.4. Kết quả xuất hiện nhanh có thể chưa được chốt

Một báo cáo theo event time có thể hiển thị tổng tạm thời trước khi nhận đủ dữ liệu trễ. Muốn kết quả chốt chắc hơn, có thể phải đợi lâu hơn hoặc hỗ trợ điều chỉnh sau công bố. Cần ghi rõ người dùng đang xem kết quả tạm thời, kết quả đã chốt theo chính sách hay phiên bản điều chỉnh.

Đây là một đánh đổi về nhu cầu sử dụng: ra quyết định nhanh trên thông tin chưa hoàn chỉnh hay chờ dữ liệu đủ hơn. Data Engineer triển khai cơ chế; người sở hữu nghiệp vụ phải tham gia xác định mức chấp nhận.

## 4. Độ tin cậy: phục vụ được dữ liệu có nghĩa gì?

### 4.1. Đọc được một bảng chưa đủ

Tùy sản phẩm, độ tin cậy có thể bao gồm:

- Đầu ra truy cập được khi cần.
- Dữ liệu đủ mới theo mục tiêu.
- Các điều kiện đầy đủ và hợp lệ bắt buộc được đáp ứng.
- Logic nghiệp vụ và mức chi tiết đúng với định nghĩa đã thống nhất.
- Có khả năng khôi phục khi lỗi mà không làm mất hoặc nhân bản dữ liệu ngoài chính sách.

Một bảng luôn truy cập được nhưng không cập nhật trong ba ngày không đáp ứng sản phẩm cần theo dõi theo phút. Một pipeline luôn chạy đúng giờ nhưng sai đơn vị tiền cũng không cung cấp dữ liệu đáng tin.

Các kiểm tra hiện có không thể chứng minh mọi khía cạnh của dữ liệu đều đúng. Cần công bố phạm vi kiểm tra và những rủi ro còn lại thay vì đồng nhất “tất cả kiểm tra đã đạt” với “không thể có sai sót”.

### 4.2. SLI và SLO phải gắn với điều kiện phục vụ

**SLI — Service Level Indicator** là số đo phản ánh mức phục vụ. **SLO — Service Level Objective** là mục tiêu đối với số đo đó trong một khoảng thời gian.

Ví dụ, nhóm lấy 10.000 lần đánh giá cố định trong một kỳ thử nghiệm. Mỗi lần chỉ được tính đạt khi đồng thời:

1. Bảng phục vụ truy cập được.
2. Độ mới không vượt mức đã thỏa thuận.
3. Các kiểm tra chất lượng bắt buộc đã đạt cho phạm vi công bố.

Khi đó:

```text
Tỷ lệ đạt điều kiện phục vụ
= số lần đánh giá đạt / tổng số lần đánh giá
```

Nếu có 8 lần không đạt, tỷ lệ là `(10.000 - 8) / 10.000 = 99,92%`.

Một lần đánh giá vi phạm cả độ mới và chất lượng vẫn chỉ tính là một lần không đạt trong số đo tổng hợp này. Nhóm có thể giữ số đo từng loại lỗi để điều tra. Không được cộng chồng các loại lỗi rồi dùng tổng đó như số lần đánh giá riêng biệt.

Chỉ số này đo tỷ lệ các lần đánh giá đã định nghĩa, không tự tương đương với tỷ lệ thời gian hoạt động hay tỷ lệ bản ghi đúng. Muốn so sánh phương án, phải giữ nguyên cách lấy mẫu và điều kiện đánh giá.

### 4.3. Phục hồi phải được định nghĩa trên dữ liệu

Hai khái niệm thường dùng là:

- **RTO — Recovery Time Objective:** mục tiêu về thời gian khôi phục khả năng phục vụ sau sự cố, với điểm bắt đầu và điều kiện kết thúc rõ ràng.
- **RPO — Recovery Point Objective:** mục tiêu về mức dữ liệu có thể mất khi phục hồi, thường được biểu diễn theo khoảng thời gian hoặc mốc dữ liệu.

Ví dụ, “khởi động lại tiến trình trong 5 phút” chưa đủ nếu cần thêm 2 giờ để đọc lại dữ liệu và đầu ra mới trở nên đúng. Đối với sản phẩm dữ liệu, cần nêu khi nào dữ liệu lại đáp ứng yêu cầu sử dụng.

Một nguồn log lưu giữ đủ lịch sử có thể cho phép đọc lại mà không mất dữ liệu trong một số kịch bản, nhưng thời gian phục vụ vẫn bị ảnh hưởng. Phải kiểm tra cả việc khôi phục vị trí đọc, trạng thái tính toán và tác động đã ghi ra đích.

### 4.4. Dự phòng chỉ hữu ích khi xử lý đúng kiểu lỗi

Thêm worker có thể giúp khi thiếu năng lực xử lý, nhưng không sửa được một quy tắc join sai. Nhân bản dữ liệu không tự xử lý việc cùng một thay đổi schema làm hỏng tất cả bản sao. Thử lại tự động không giải quyết được lỗi dữ liệu vĩnh viễn và có thể gây quá tải nếu không có giới hạn.

Cần phân loại lỗi: tạm thời, dữ liệu không hợp lệ, thay đổi không tương thích, thiếu dữ liệu nguồn, mất trạng thái hay lỗi logic. Sau đó mới chọn cơ chế phục hồi phù hợp.

## 5. Chi phí: tính toàn bộ phần phải duy trì

### 5.1. Những khoản thường bị bỏ sót

| Nhóm chi phí | Ví dụ |
|---|---|
| Tính toán | Thu thập, biến đổi, truy vấn, xử lý lại và tài nguyên dự phòng |
| Lưu trữ | Dữ liệu gốc, lớp trung gian, bảng phục vụ, lịch sử, checkpoint và bản sao |
| Truyền dữ liệu | Di chuyển giữa vùng, nền tảng hoặc hệ thống theo mô hình tính phí áp dụng |
| Bảo trì | Gộp tệp, dọn trạng thái, tối ưu bảng, kiểm tra và nâng cấp |
| Khả năng quan sát | Lưu log, metric, metadata, lineage và cảnh báo |
| Công sức con người | Phát triển, xử lý sự cố, thay đổi nguồn, nạp bù và hỗ trợ người dùng |
| Chuyển đổi | Di chuyển dữ liệu, chạy song song, đào tạo và ngừng hệ thống cũ |

Không phải mọi khoản đều quy thành tiền chính xác ngay lập tức. Nhưng bỏ qua công sức trực sự cố hoặc sửa dữ liệu sẽ làm phương án trông rẻ hơn thực tế.

Khi cộng chi phí, cần tránh tính hai lần cùng một hạng mục. Ví dụ, một giá dịch vụ đã bao gồm lưu trữ thì không cộng lại phần lưu trữ đó như khoản độc lập.

### 5.2. Chi phí cần so với đơn vị phục vụ phù hợp

Có thể theo dõi chi phí theo ngày, theo sản phẩm dữ liệu, theo số bản ghi hợp lệ hoặc theo khối lượng dữ liệu được xử lý. Đơn vị phải phục vụ câu hỏi quản lý.

Giảm chi phí cho mỗi triệu bản ghi nhưng tổng số bản ghi bị xử lý lại tăng mười lần chưa chắc giúp giảm tổng chi phí. Tương tự, giảm chi phí bằng cách bỏ kiểm tra bắt buộc có thể gây tăng công sức xử lý sự cố và thiệt hại do dữ liệu sai.

### 5.3. Độ trễ thấp có thể tạo thêm chi phí ở nhiều tầng

Khi giảm khoảng kích hoạt, số lần khởi tạo, commit và ghi metadata có thể tăng. Khi duy trì xử lý liên tục, có thể phải cấp tài nguyên thường trực và giữ trạng thái lâu dài. Khi tăng dự phòng, có thể phải duy trì bản sao hoặc vùng phục hồi.

Tuy vậy, xử lý tăng dần tốt có thể tránh việc tính lại toàn bộ lịch sử, qua đó giảm cả độ trễ lẫn chi phí. Vì vậy cần đo phương án cụ thể, không suy chi phí chỉ từ nhãn batch hay streaming.

## 6. Độ phức tạp: khả năng đội ngũ làm chủ hệ thống

### 6.1. Không chỉ là số lượng công cụ

Một hệ thống dùng ít công cụ nhưng chứa nhiều script phụ thuộc ngầm vẫn có thể rất khó vận hành. Một nền tảng có nhiều thành phần được chuẩn hóa, có tài liệu và cơ chế tự động hóa có thể dễ làm chủ hơn.

Các nguồn tạo độ phức tạp bao gồm:

- Nhiều giao diện nguồn và đích có cơ chế thay đổi khác nhau.
- Trạng thái phân tán, checkpoint và quy tắc phục hồi khó kiểm chứng.
- Logic nghiệp vụ lặp lại ở nhiều nơi.
- Phụ thuộc giữa các nhóm nhưng thiếu chủ sở hữu rõ ràng.
- Nhiều cách triển khai hoặc cấu hình thủ công.
- Thiếu khả năng giải thích một số liệu đã được tạo ra từ đâu.
- Chỉ một người hiểu một bước quan trọng.

### 6.2. Độ phức tạp thường bộc lộ khi có thay đổi

Một pipeline chạy tốt trong tháng đầu có thể trở nên khó quản lý khi nguồn đổi schema, phải tính lại lịch sử hoặc thêm một miền dữ liệu. Khi đánh giá thiết kế, nên thử những câu hỏi cụ thể:

1. Nếu một trường bị đổi tên, cần sửa và kiểm chứng ở bao nhiêu nơi?
2. Nếu đầu ra sai trong ba ngày, có xác định được nguồn và lần chạy gây lỗi không?
3. Có thể nạp bù một tháng mà không làm hỏng dữ liệu đang cập nhật không?
4. Nếu người tạo hệ thống vắng mặt, người khác có thể xử lý sự cố theo tài liệu không?
5. Nếu cần thay nền tảng, phần nào bị phụ thuộc sâu vào cơ chế riêng?

Những câu hỏi này hữu ích hơn việc gán một điểm “đơn giản” chỉ theo cảm giác. Có thể ghi mức thấp, trung bình hoặc cao để trao đổi, nhưng nên kèm bằng chứng và giả định về năng lực đội ngũ.

### 6.3. DataOps có thể giảm công việc lặp lại

Quản lý phiên bản, kiểm tra tự động, triển khai nhất quán, tài liệu và quan sát giúp giảm rủi ro thay đổi. Chúng cũng có chi phí xây dựng và duy trì. Đối với một luồng quan trọng được thay đổi thường xuyên, đầu tư này có thể mang lại lợi ích lớn; với một tác vụ ngắn hạn, mức đầu tư cần phù hợp tuổi thọ và rủi ro.

Tự động hóa một quy tắc sai chỉ làm quy tắc sai được thực hiện đều hơn. Cần làm rõ ngữ nghĩa và điều kiện kiểm chứng trước khi chuẩn hóa quy trình.

## 7. Những đánh đổi thường gặp và câu hỏi cần đặt ra

| Quyết định | Lợi ích có thể có | Phần phải trả hoặc rủi ro mới | Câu hỏi kiểm chứng |
|---|---|---|---|
| Giảm khoảng kích hoạt | Dữ liệu chờ ít hơn | Nhiều commit, chi phí điều phối và tệp nhỏ | Độ trễ thực tế có giảm không, hay đang nghẽn ở đích? |
| Giữ trạng thái lâu hơn | Hỗ trợ dữ liệu trễ hoặc lịch sử dài hơn | Dùng thêm tài nguyên, phục hồi lâu hơn | Cần giữ theo nhu cầu nào và giới hạn bao nhiêu? |
| Công bố kết quả sớm | Người dùng có thông tin nhanh | Có thể phải điều chỉnh sau công bố | Người dùng chấp nhận mức tạm thời nào? |
| Thêm kiểm tra trước công bố | Phát hiện lỗi sớm hơn | Tăng thời gian và chi phí xử lý | Kiểm tra nào bắt buộc, kiểm tra nào có thể chạy sau? |
| Thêm bản sao hoặc vùng phục hồi | Chịu được một số kiểu sự cố | Tăng lưu trữ, đồng bộ và quy trình chuyển đổi | Đã thử chuyển đổi và xác nhận dữ liệu chưa? |
| Dùng dịch vụ được quản lý | Giảm một phần công việc hạ tầng | Phí dịch vụ và phụ thuộc giao diện nền tảng | Đã tính công sức tiết kiệm và khả năng di chuyển chưa? |
| Hợp nhất công cụ | Giảm giao diện và kiến thức phải duy trì | Có thể phải chấp nhận một số giới hạn | Những giới hạn có vi phạm yêu cầu bắt buộc không? |
| Giữ thêm dữ liệu gốc | Tăng khả năng truy vết và tính lại | Thêm lưu trữ, bảo vệ và xử lý lưu giữ | Dữ liệu nào thực sự cần, trong thời hạn nào? |

Một quyết định có thể tạo lợi ích ở nhiều phía. Chẳng hạn, làm rõ khóa và xây phép ghi idempotent có thể giảm lỗi, giảm công sức sửa và giảm xử lý lại. Không nên mặc định mọi cải tiến đều bắt buộc phải làm xấu một tiêu chí khác.

## 8. Quy trình lựa chọn có thể kiểm chứng

### Bước 1: Xác định nhu cầu và người quyết định

Mô tả quyết định hoặc tác vụ người dùng cần thực hiện, thời điểm cần dữ liệu và hậu quả khi dữ liệu chậm hoặc sai. Xác định ai sở hữu định nghĩa nghiệp vụ, ai chịu trách nhiệm vận hành và ai quyết định ngân sách.

### Bước 2: Tách ràng buộc bắt buộc khỏi ưu tiên

Ví dụ:

- Bắt buộc: P95 độ trễ không quá 3 phút.
- Bắt buộc: tỷ lệ đạt điều kiện phục vụ ít nhất 99,9% theo phép đo thống nhất.
- Bắt buộc: tổng chi phí thường xuyên không quá 25 triệu VND/tháng.
- Ưu tiên: giảm số bước xử lý sự cố thủ công.
- Ưu tiên: tận dụng kỹ năng hiện có của đội.

Không nên để một điểm số chi phí tốt bù cho việc vi phạm điều kiện chất lượng bắt buộc. Nếu không có phương án đáp ứng mọi ràng buộc, cần làm rõ điều kiện nào có thể thương lượng hoặc tìm phương án khác.

### Bước 3: So sánh trên cùng dữ kiện

Dùng cùng khối lượng, kiểu cập nhật, dữ liệu trễ, phân bố khóa, cấu hình phục vụ và tình huống lỗi. Tách số liệu đã đo, ước lượng và điều chưa biết.

Đối với giải pháp dùng dbt hoặc Spark, phép so sánh cần xét cả cơ chế tăng dần, chi phí nạp, tổ chức bảng và truy vấn phục vụ. So một bên đã được tối ưu với một bên dùng cấu hình mặc định có thể dẫn đến kết luận không công bằng.

### Bước 4: Loại phương án không khả thi rồi xét ưu tiên

Sau khi lọc các ràng buộc, có thể so chi phí, độ đơn giản, khả năng mở rộng và năng lực đội ngũ. Nếu dùng điểm số có trọng số, phải công khai cách chấm, trọng số và độ nhạy khi trọng số thay đổi. Điểm số là công cụ trao đổi, không phải bằng chứng thay thế số đo.

Một phương án có thể bị loại khi một phương án khác tốt ít nhất bằng ở mọi tiêu chí được xem xét và tốt hơn ở ít nhất một tiêu chí, với cùng giả định. Tuy nhiên, nếu còn một yếu tố quan trọng chưa đo như khả năng di chuyển nền tảng, cần bổ sung trước khi kết luận.

### Bước 5: Kiểm chứng bằng tải và sự cố đại diện

Thử giờ cao điểm, nguồn đến trễ, bản ghi trùng, đích tạm ngừng, checkpoint hoặc lần chạy bị gián đoạn, thay đổi schema và nạp bù. Không phải lúc nào cũng cần thử mọi lỗi có thể tưởng tượng; chọn những kịch bản liên quan đến mức phục vụ và rủi ro thực tế.

### Bước 6: Ghi lại quyết định và điều kiện xem xét lại

Một bản ghi quyết định nên nêu nhu cầu, phương án, số liệu, lựa chọn, rủi ro chấp nhận, chủ sở hữu và dấu hiệu cần đánh giá lại. Ví dụ: khối lượng tăng gấp đôi, thời gian phục hồi vượt mục tiêu hoặc công sức vận hành vượt ngưỡng trong ba kỳ liên tiếp.

## 9. Bài tập định lượng: lựa chọn phương án phục vụ

### 9.1. Bối cảnh và giả định

Một doanh nghiệp cần bảng đơn hàng cập nhật để điều hành. Nhóm đang so bốn thiết kế A, B, C và D. Đây là dữ liệu học tập giả định, không phải giá hay hiệu năng của một sản phẩm thực tế.

Các phương án được thử với cùng bộ tải đại diện và cùng kỳ quan sát. Yêu cầu bắt buộc:

- P95 độ trễ đầu cuối từ nguồn xác nhận đến bảng đọc được không vượt **3 phút**.
- Tỷ lệ đạt điều kiện phục vụ ít nhất **99,9%**, tính trên **10.000 lần đánh giá** đã định nghĩa như nhau.
- Tổng chi phí thường xuyên không vượt **25 triệu VND/tháng**.

Để đơn giản hóa việc tính chi phí, giả sử:

- Chi phí tài nguyên trong bảng đã gồm tính toán, lưu trữ và những dịch vụ hạ tầng liên quan được xét ở bài này.
- Công sức vận hành tính theo mức quy đổi **0,5 triệu VND/giờ**.
- Các khoản tài nguyên và công sức không chồng nhau.
- Chưa xét chi phí chuyển đổi một lần; phải bổ sung khoản này trước quyết định triển khai thực tế.

| Phương án | P95 độ trễ | Lần đánh giá không đạt / 10.000 | Tài nguyên mỗi tháng | Công sức vận hành mỗi tháng | Đặc điểm vận hành |
|---|---:|---:|---:|---:|---|
| A | 4 phút | 15 | 8 triệu VND | 6 giờ | Tác vụ định kỳ, phục hồi theo từng lô |
| B | 90 giây | 8 | 14 triệu VND | 8 giờ | Cập nhật tăng dần, có quy trình nạp bù |
| C | 15 giây | 20 | 14 triệu VND | 20 giờ | Nhiều trạng thái, còn bước phục hồi thủ công |
| D | 45 giây | 5 | 22 triệu VND | 16 giờ | Có thêm năng lực dự phòng và quy trình chuyển đổi |

Các số liệu không cho biết phân bố P99, mức mất dữ liệu hoặc đầy đủ chi tiết các lỗi. Không được tự suy ra những giá trị đó từ P95 hoặc số lần đánh giá không đạt.

### 9.2. Yêu cầu tự làm

1. Tính tỷ lệ đạt điều kiện phục vụ và tổng chi phí tháng của từng phương án.
2. Xác định phương án nào đáp ứng đồng thời ba ràng buộc.
3. Giải thích vì sao phương án có độ trễ thấp nhất chưa chắc là lựa chọn phù hợp.
4. Nếu yêu cầu đổi thành P95 không quá 60 giây, giữ nguyên các yêu cầu khác, còn phương án khả thi không?
5. Nêu ba điều cần kiểm chứng thêm trước khi quyết định triển khai.

Hãy hoàn thành bảng tính và lập luận trước khi đọc phần đối chiếu.

### 9.3. Phần tự đối chiếu

Chi phí vận hành được quy đổi bằng số giờ nhân 0,5 triệu VND/giờ. Tỷ lệ phục vụ dùng đúng mẫu số 10.000 của bài tập.

| Phương án | Tỷ lệ đạt | Chi phí công sức | Tổng chi phí / tháng | Đánh giá theo yêu cầu ban đầu |
|---|---:|---:|---:|---|
| A | 99,85% | 3 triệu VND | 11 triệu VND | Không đạt độ trễ và tỷ lệ phục vụ |
| B | 99,92% | 4 triệu VND | 18 triệu VND | Đạt cả ba ràng buộc |
| C | 99,80% | 10 triệu VND | 24 triệu VND | Không đạt tỷ lệ phục vụ |
| D | 99,95% | 8 triệu VND | 30 triệu VND | Vượt ngân sách |

Ví dụ cách tính cho B:

```text
Tỷ lệ đạt = (10.000 - 8) / 10.000 × 100% = 99,92%
Chi phí công sức = 8 × 0,5 = 4 triệu VND/tháng
Tổng chi phí = 14 + 4 = 18 triệu VND/tháng
```

**B là phương án duy nhất đáp ứng đồng thời các điều kiện của đề ban đầu.** Điều đó khiến B trở thành ứng viên phù hợp để tiếp tục kiểm chứng, chưa có nghĩa số liệu thử nghiệm tự bảo đảm mọi tình huống sản xuất.

C nhanh nhất nhưng tỷ lệ phục vụ thấp hơn mục tiêu. Công sức vận hành của C cũng cho thấy phần giá phải trả mà chi phí hạ tầng đơn thuần không phản ánh. D có tỷ lệ phục vụ cao nhất trong bảng nhưng vượt mức chi phí cho phép. A rẻ nhất nhưng không cung cấp mức phục vụ được yêu cầu.

Với yêu cầu P95 không quá **60 giây**, B không còn đạt độ trễ. C vẫn không đạt tỷ lệ phục vụ; D vẫn vượt ngân sách; A vẫn không đạt. **Không có phương án nào trong bảng đáp ứng tất cả điều kiện mới.** Nhóm cần tìm thiết kế khác, cải thiện một phương án, bổ sung ngân sách hoặc thương lượng yêu cầu với người có thẩm quyền. Không nên tự chọn C rồi bỏ qua yêu cầu độ tin cậy.

Những điều nên kiểm chứng thêm gồm:

- Số liệu có đại diện cho giờ cao điểm, dữ liệu trễ và thay đổi trạng thái thực tế không?
- Cơ chế phục hồi có giữ đúng dữ liệu, chống trùng và đáp ứng RTO/RPO được thống nhất không?
- Chi phí còn thiếu khoản nào, đặc biệt là chuyển đổi, đào tạo và vận hành trong những kỳ có sự cố?
- Đội ngũ có thể xử lý theo quy trình mà không phụ thuộc một cá nhân không?
- Các kiểm tra bắt buộc có đủ để phát hiện những lỗi có tác động lớn nhất tới người dùng không?

## 10. Một mẫu ghi quyết định ngắn

Mẫu sau có thể dùng trong dự án kho dữ liệu, lakehouse hoặc pipeline theo lô và thời gian thực. Nội dung phải được thay bằng dữ kiện thực tế của dự án.

```text
Nhu cầu sử dụng:
- Ai dùng dữ liệu và để thực hiện tác vụ nào?

Ràng buộc bắt buộc:
- Độ trễ và cách đo:
- Điều kiện phục vụ và cách đo:
- Phục hồi và mức mất dữ liệu chấp nhận:
- Ngân sách, quyền truy cập và lưu giữ:

Phương án đã xem xét:
- Đầu vào, phạm vi và giả định chung:
- Số liệu đã đo:
- Ước lượng và điều còn chưa biết:

Quyết định:
- Phương án được chọn và lý do:
- Đánh đổi được chấp nhận:
- Rủi ro còn lại và cách theo dõi:

Kiểm chứng và vận hành:
- Kịch bản tải hoặc sự cố cần thử:
- Chủ sở hữu:
- Điều kiện xem xét lại:
```

Một bản ghi hữu ích không cần dài, nhưng phải đủ để người khác hiểu vì sao lựa chọn phù hợp ở thời điểm đó. Khi nhu cầu hoặc dữ kiện thay đổi, có thể đánh giá lại mà không phải đoán ý định ban đầu.

## 11. Câu hỏi tự kiểm tra

- Vì sao số job thành công không phản ánh đầy đủ độ tin cậy của sản phẩm dữ liệu?
- Một bản ghi mới nhất có thể che giấu thiếu dữ liệu ở những khoảng trước như thế nào?
- Khi nào giảm khoảng kích hoạt có thể làm độ trễ thực tế không cải thiện?
- Những chi phí nào vẫn tồn tại nếu một nền tảng tự quản lý phần lớn hạ tầng?
- Vì sao một thiết kế có ít thành phần vẫn có thể khó thay đổi hoặc phục hồi?
- Nếu không có phương án đáp ứng tất cả ràng buộc, nhóm cần đưa thông tin gì cho người quyết định?

Một quyết định kỹ thuật dữ liệu có cơ sở cần chỉ rõ nhu cầu được đáp ứng, bằng chứng đo lường và phần đánh đổi được chấp nhận. Khi bốn tiêu chí được đặt trong cùng bối cảnh, Data Engineer có thể lựa chọn thiết kế phù hợp, kiểm chứng nó và nhận biết thời điểm cần thay đổi.