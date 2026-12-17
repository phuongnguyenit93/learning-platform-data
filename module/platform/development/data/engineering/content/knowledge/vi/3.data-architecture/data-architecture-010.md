# Ghi nhận quyết định kiến trúc và kế hoạch phát triển theo giai đoạn

Một sơ đồ kiến trúc cho biết các thành phần được nối với nhau như thế nào, nhưng thường không giải thích vì sao nhóm chọn phương án đó. Khi thay đổi người phụ trách hoặc yêu cầu sử dụng, nhóm có thể tranh luận lại từ đầu, giữ một lựa chọn đã hết phù hợp hoặc hiểu một ý tưởng thử nghiệm như cam kết triển khai.

Ghi nhận quyết định kiến trúc giúp giữ lại **bối cảnh, lựa chọn, lý do và hệ quả**. Kế hoạch phát triển theo giai đoạn chuyển các quyết định đó thành những kết quả có thể triển khai, kiểm tra và vận hành. Hai loại tài liệu bổ sung cho nhau: quyết định nói điều gì được chọn và trong điều kiện nào; kế hoạch nói sẽ tạo ra khả năng sử dụng đó bằng những bước nào.

Trong chương kiến trúc dữ liệu của mô-đun kỹ thuật dữ liệu, bài này giúp bạn:

- Nhận diện những quyết định cần được ghi lại.
- Viết một hồ sơ quyết định có phương án thay thế và bằng chứng.
- Phân biệt quyết định đã chấp nhận với giả định cần kiểm chứng.
- Xây lộ trình dựa trên sản phẩm, phụ thuộc và khả năng vận hành.
- Định nghĩa điều kiện bắt đầu, hoàn tất, chuyển đổi và xem lại.
- Kết nối mã, mô hình, kiểm tra và vận hành trong thực hành DataOps.

## 1. Phân biệt các hiện vật thiết kế

| Hiện vật | Câu hỏi được trả lời | Nội dung điển hình |
| --- | --- | --- |
| Yêu cầu sản phẩm dữ liệu | Người dùng cần điều gì? | Mục đích, grain, chỉ số, độ mới, quyền, lịch sử |
| Sơ đồ và mô tả kiến trúc | Trách nhiệm và đường dữ liệu được tổ chức thế nào? | Nguồn, thu thập, xử lý, lưu trữ, phục vụ, năng lực chung |
| Hồ sơ quyết định kiến trúc | Vì sao chọn phương án này? | Bối cảnh, phương án, quyết định, lý do, hệ quả |
| Kế hoạch theo giai đoạn | Tạo khả năng sử dụng theo thứ tự nào? | Kết quả, phụ thuộc, nguồn lực, điều kiện hoàn tất |
| Runbook | Làm gì trong một tình huống vận hành? | Chẩn đoán, hành động, khôi phục, chuyển cấp |
| Nhật ký thay đổi | Những gì đã thay đổi? | Phiên bản, thời điểm, nội dung phát hành |

Một hồ sơ quyết định không thay thế toàn bộ đặc tả triển khai. Một kế hoạch cũng không nên chỉ là danh sách tên công cụ sẽ cài đặt. Các hiện vật cần liên kết để người đọc đi từ nhu cầu đến quyết định và bằng chứng vận hành mà không phải chép lặp mọi thông tin.

Ví dụ:

```text
Nhu cầu R-12: bảng đơn hàng có độ mới trong 15 phút
    -> ADR-004: chọn thu thập tăng dần theo lô cho giai đoạn hiện tại
        -> Giai đoạn 2: triển khai đường tăng dần và kiểm chứng đầu cuối
            -> Kiểm tra T-12: độ trễ, gửi lại, xóa, dữ liệu đến muộn
            -> Runbook RB-03: xử lý lần nạp thất bại và chạy lại
```

Các mã chỉ phục vụ truy vết. Một nhóm nhỏ có thể dùng cách đặt mã đơn giản hơn miễn là liên kết được duy trì rõ ràng.

## 2. Quyết định nào đáng được ghi lại?

Một quyết định đáng ghi khi nó có hệ quả đáng kể về chất lượng, vận hành, chi phí, trách nhiệm hoặc khả năng thay đổi. Dấu hiệu thường gặp gồm:

- Khó hoặc tốn chi phí để đảo ngược.
- Ảnh hưởng nhiều nhóm, sản phẩm hoặc hợp đồng dữ liệu.
- Có nhiều phương án khả thi với đánh đổi khác nhau.
- Dựa trên giả định có thể thay đổi theo thời gian.
- Tạo ra giới hạn mà người phát triển và vận hành cần hiểu.

Trong kỹ thuật dữ liệu, các ví dụ gồm:

- Chọn kho dữ liệu, lakehouse hoặc tổ hợp các nền tảng.
- Chọn thu thập snapshot, tăng dần hoặc CDC.
- Chọn batch hoặc streaming cho một nhu cầu cụ thể.
- Quyết định lớp nào là điểm bắt đầu tái xử lý được hỗ trợ.
- Chọn thời hạn lưu và cơ chế giữ lịch sử cần thiết.
- Phân quyền sở hữu giữa nhóm nền tảng và các miền.
- Định nghĩa giao diện phục vụ, phiên bản và cách công bố.
- Chọn cơ chế triển khai, cô lập tài nguyên hoặc chuyển đổi dữ liệu.

Không cần một hồ sơ riêng cho mọi tên cột hoặc thay đổi nhỏ. Nếu một chi tiết là cách thực hiện trực tiếp của quyết định đã có và không tạo đánh đổi mới, có thể ghi trong đặc tả hoặc mã liên quan.

### 2.1. Viết quyết định theo vấn đề, không chỉ tên công nghệ

“Dùng Spark” chưa nói rõ Spark giải quyết điều gì, dùng ở đâu và tại sao. Một tiêu đề rõ hơn có thể là:

> Dùng xử lý phân tán cho bước tái tạo bảng chi tiết từ dữ liệu gốc trong phạm vi tải đã kiểm chứng.

Tương tự, “chuyển sang lakehouse” cần được gắn với mục đích, phạm vi và các trách nhiệm được thay đổi. Tên công nghệ có thể xuất hiện trong quyết định, nhưng không nên là toàn bộ lý do.

## 3. Cấu trúc của một hồ sơ quyết định kiến trúc

Hồ sơ quyết định kiến trúc thường được gọi là ADR, viết tắt của Architecture Decision Record. Không có một mẫu duy nhất bắt buộc cho mọi nhóm. Một mẫu hữu ích cần đủ thông tin để người đến sau đánh giá lựa chọn trong bối cảnh khi nó được đưa ra.

| Thành phần | Nội dung cần có |
| --- | --- |
| Mã và tiêu đề | Vấn đề hoặc lựa chọn được quyết định |
| Trạng thái | Đang đề xuất, đã chấp nhận, không chọn, đã được thay thế hoặc trạng thái nhóm thống nhất |
| Ngày và vai trò | Khi ghi, khi chấp nhận, ai phụ trách và ai tham gia quyết định |
| Bối cảnh | Yêu cầu, vấn đề, hệ thống hiện tại và ràng buộc |
| Động lực quyết định | Những tiêu chí quan trọng nhất và cách đánh giá |
| Bằng chứng và giả định | Điều đã đo hoặc xác minh; điều còn phải kiểm tra |
| Phương án | Những lựa chọn khả thi, bao gồm giữ hiện trạng nếu phù hợp |
| Quyết định | Phương án được chọn cùng phạm vi áp dụng |
| Lý do | Vì sao phương án phù hợp với các tiêu chí quan trọng |
| Hệ quả | Lợi ích, chi phí, giới hạn và công việc phát sinh |
| Điều kiện xem lại | Sự kiện hoặc ngưỡng khiến cần đánh giá lại |
| Liên kết | Yêu cầu, thử nghiệm, thiết kế, kế hoạch và quyết định liên quan |

Không nên viết phần hệ quả chỉ như danh sách lợi ích. Nếu lựa chọn làm tăng nhu cầu vận hành hoặc giới hạn khả năng tái xử lý, người triển khai cần biết điều đó.

### 3.1. Phân biệt bằng chứng, giả định và mục tiêu

Ba phát biểu dưới đây có ý nghĩa khác nhau:

- **Mục tiêu:** dữ liệu phải có thể truy vấn trong 15 phút từ thay đổi tại nguồn.
- **Giả định:** nguồn sẽ cung cấp thay đổi với độ trễ đủ nhỏ để đáp ứng mục tiêu.
- **Bằng chứng:** một phép đo được mô tả rõ đã ghi nhận độ trễ đầu cuối trong điều kiện thử nghiệm xác định.

Một kết quả thử nghiệm trong tải nhỏ không được tự chuyển thành bảo đảm cho mọi tải. Hồ sơ nên ghi dữ liệu, cấu hình, phạm vi và giới hạn của bằng chứng liên quan.

## 4. Mẫu ADR thực hành

Mẫu dưới đây là tài liệu Markdown có thể điều chỉnh cho dự án. Các mục chưa biết phải được ghi rõ thay vì điền bằng một giả định không có chủ sở hữu.

```markdown
# ADR-<mã>: <quyết định cụ thể>

- Trạng thái: Đề xuất
- Ngày ghi: <ngày>
- Người phụ trách: <vai trò hoặc đầu mối>
- Bên chấp nhận: <vai trò có thẩm quyền>
- Yêu cầu liên quan: <mã hoặc liên kết>

## Bối cảnh
<Vấn đề, sản phẩm, hiện trạng và ràng buộc>

## Tiêu chí quyết định
<Tính đúng, độ mới, chi phí, vận hành, khả năng thay đổi>

## Bằng chứng và giả định
- Đã xác minh: ...
- Cần xác minh: ...
- Người phụ trách và thời hạn xác minh: ...

## Phương án
1. <phương án A>: lợi ích, hạn chế, chi phí hoặc bất định.
2. <phương án B>: lợi ích, hạn chế, chi phí hoặc bất định.
3. <giữ hiện trạng nếu có ý nghĩa>: hệ quả.

## Quyết định
<Chọn gì, áp dụng ở đâu, điều kiện nào phải đạt>

## Lý do và hệ quả
<Vì sao chọn; công việc, giới hạn và rủi ro phát sinh>

## Xem lại và chuyển đổi
<Khi nào xem lại; liên kết kế hoạch triển khai và khôi phục>

## Tài liệu liên quan
<Yêu cầu, thử nghiệm, thiết kế và ADR khác>
```

Cần chọn mức chi tiết theo độ lớn của quyết định. Một ADR dài chưa chắc tốt hơn nếu không nêu được tiêu chí hoặc đánh đổi chính.

## 5. So sánh phương án một cách công bằng

Các phương án cần được đánh giá trên cùng phạm vi và mức phục vụ. So sánh một giải pháp tối giản với một giải pháp có đầy đủ lịch sử, hỗ trợ ngoài giờ và phục hồi sẽ dễ tạo kết luận sai về chi phí.

Những tiêu chí thường cần xem xét:

- Đáp ứng ngữ nghĩa và hợp đồng dữ liệu.
- Khả năng đạt độ mới, độ đầy đủ và thời gian truy vấn.
- Lịch sử, lưu giữ, chạy lại và phục hồi.
- Năng lực đội ngũ và tải hỗ trợ.
- Chi phí xây dựng, định kỳ và chuyển đổi.
- Quyền, quản trị và khả năng quan sát.
- Phụ thuộc nền tảng, nguồn và các nhóm khác.
- Khả năng thay đổi khi nhu cầu tăng hoặc khác đi.

Có thể dùng bảng định tính như phù hợp, có điều kiện và chưa phù hợp kèm lý do. Nếu dùng điểm số, phải nêu cách chấm và trọng số. Một tổng điểm không thể thay thế điều kiện bắt buộc; phương án không xử lý được xóa dữ liệu theo hợp đồng không trở nên phù hợp chỉ vì rẻ ở các tiêu chí còn lại.

### 5.1. Ghi lý do không chọn phương án khác

Không nên mô tả các phương án còn lại như những lựa chọn hiển nhiên kém. Cần ghi điều kiện khiến chúng có thể phù hợp trong tương lai.

Ví dụ, một luồng xử lý liên tục có thể hỗ trợ nhu cầu độ trễ thấp hơn, nhưng hiện tại đòi thêm kỹ năng và công việc vận hành chưa tương ứng với lợi ích. Nếu yêu cầu đổi, lựa chọn đó có thể cần được xem lại.

## 6. Ví dụ ADR: chọn chế độ cập nhật đơn hàng

Tình huống dưới đây là giả định để học cách ghi quyết định. Các số liệu là dữ kiện của tình huống, không phải chuẩn áp dụng chung.

### 6.1. Bối cảnh

Doanh nghiệp cần hai khả năng:

- Báo cáo ngày trước cuộc họp sáng.
- Bảng trạng thái đơn hàng trong giờ làm việc với mục tiêu độ trễ đầu cuối 15 phút, đo từ khi nguồn ghi nhận thay đổi đến khi trạng thái tương ứng có thể truy vấn tại lớp phục vụ.

Nhóm có hai kỹ sư dữ liệu và một người phụ trách mô hình phân tích. Họ có kinh nghiệm batch và vận hành trong giờ làm việc, chưa có kinh nghiệm quản lý trạng thái của một luồng liên tục trong sản xuất.

Nguồn trong tình huống được xác nhận có:

- Khóa `order_id` ổn định.
- Phiên bản tăng dần cho mỗi đơn.
- Trường nhận biết cập nhật và một dấu hiệu xóa mềm theo hợp đồng.
- Cách truy xuất thay đổi tăng dần mà không gây tải vượt giới hạn đã thống nhất.

Tuy vậy, hiệu năng ở tải cao điểm và phục hồi sau gián đoạn chưa được kiểm chứng. Đây là các mục cần thử nghiệm, không được coi là đã đạt chỉ vì truy xuất được dữ liệu.

### 6.2. Phương án

| Phương án | Lợi ích | Hạn chế hoặc điều kiện |
| --- | --- | --- |
| Chỉ cập nhật hằng đêm | Phù hợp báo cáo sáng, ít nhịp chạy | Không đáp ứng nhu cầu trạng thái trong ngày |
| Batch tăng dần mỗi năm phút | Tận dụng năng lực hiện có, có thể đáp ứng 15 phút nếu toàn tuyến đạt | Cần xử lý mốc, nhận lại, phiên bản, xóa và dữ liệu đến muộn |
| Thu thập và xử lý liên tục | Có thể hỗ trợ nhịp cập nhật thấp hơn khi nguồn và đích phù hợp | Tăng yêu cầu về trạng thái, phục hồi, quan sát và năng lực vận hành |

### 6.3. Quyết định minh họa

**ADR-004: chọn batch tăng dần mỗi năm phút cho sản phẩm trạng thái ở giai đoạn hiện tại, với điều kiện phải kiểm chứng độ trễ đầu cuối và các tình huống phục hồi trước khi công bố mức phục vụ.**

Báo cáo ngày tiếp tục có mốc công bố và kiểm tra riêng. Hai sản phẩm dùng chung định nghĩa đơn hàng và phiên bản nguồn, nhưng không đồng nhất thời điểm chốt hoặc trạng thái hoàn tất.

Nhóm chọn phương án này vì có cơ sở đáp ứng nhu cầu 15 phút và phù hợp hơn với năng lực vận hành hiện tại. Hợp đồng nguồn, dữ liệu tiếp nhận và mô hình chuẩn hóa được thiết kế để có thể thay đổi cách thu thập sau này nếu có bằng chứng cần thiết.

### 6.4. Hệ quả cần ghi

- Phải giữ mốc nạp và chỉ tiến mốc theo cơ chế ghi dữ liệu đã được thiết kế.
- Phải xử lý các bản ghi gửi lại và không để phiên bản cũ ghi đè phiên bản mới.
- Dấu hiệu xóa mềm phải được phản ánh đúng vào bảng hiện hành.
- Phải theo dõi thời gian nguồn, thu thập, xử lý, công bố và mức dữ liệu còn chờ.
- Chạy lại hoặc backfill phải được phối hợp với các lần nạp mới.
- Khung hỗ trợ và hành vi khi chậm phải được nêu cho người dùng.
- Năm phút là nhịp dự kiến, không phải bằng chứng rằng độ trễ đầu cuối luôn dưới 15 phút.

### 6.5. Ngân sách thời gian tham khảo

Nhóm có thể phân bổ thời gian để tìm những chặng cần kiểm chứng:

| Chặng | Khoảng dự kiến, giây |
| --- | ---: |
| Chờ tới lần nạp tiếp theo | 300 |
| Nguồn làm dữ liệu khả dụng | 60 |
| Chờ tài nguyên và điều phối | 60 |
| Thu thập, chuẩn hóa và cập nhật mô hình | 180 |
| Công bố và làm mới lớp phục vụ | 60 |
| Biên dự phòng | 240 |
| **Tổng** | **900** |

900 giây bằng 15 phút. Đây là phân bổ thiết kế giả định, chưa phải số đo. Trong thử nghiệm phải đo toàn tuyến theo hợp đồng, kể cả hàng đợi và độ trễ của giao diện. Nếu mục tiêu được xác định theo phân vị, việc cộng các phân vị riêng từng chặng không tự tạo ra cùng phân vị cho toàn tuyến.

### 6.6. Điều kiện xem lại

ADR cần được xem lại khi:

- Nhu cầu nghiệp vụ yêu cầu độ trễ thấp hơn phạm vi phương án có thể đáp ứng.
- Tải tăng khiến batch không bắt kịp trong mục tiêu đã thống nhất.
- Nguồn thay đổi cơ chế cập nhật, xóa hoặc truy xuất.
- Chi phí đọc lặp hoặc công việc vận hành vượt phạm vi được chấp nhận.
- Nhóm đã có năng lực mới và một phương án khác có bằng chứng mang lại lợi ích phù hợp.

Xem lại không đồng nghĩa chắc chắn phải thay công nghệ. Có thể cần điều chỉnh mô hình, lịch, tài nguyên, phạm vi hoặc hợp đồng.

## 7. Quản lý vòng đời của quyết định

Nhóm cần thống nhất ý nghĩa trạng thái để người đọc biết điều gì đang có hiệu lực. Một tập trạng thái tham khảo gồm:

| Trạng thái | Ý nghĩa |
| --- | --- |
| Đề xuất | Đang xem xét, chưa được coi là quyết định có hiệu lực |
| Đã chấp nhận | Có quyết định áp dụng trong phạm vi và điều kiện đã ghi |
| Không chọn | Phương án hoặc đề xuất này không được áp dụng, giữ lại lý do |
| Đã được thay thế | Có quyết định mới thay toàn bộ hoặc một phần phạm vi |
| Ngừng áp dụng | Không còn dùng trong phạm vi được nêu, có thông tin xử lý liên quan |

Không nên sửa âm thầm một ADR cũ để làm như quyết định mới đã luôn tồn tại. Khi quyết định thay đổi đáng kể, nên tạo hồ sơ mới và liên kết hồ sơ bị thay thế. Những sửa lỗi diễn đạt hoặc bổ sung bằng chứng có thể được cập nhật với lịch sử thay đổi rõ.

Cần phân biệt **đã chấp nhận quyết định** và **đã hoàn tất triển khai**. Một lựa chọn được chấp nhận có thể còn chờ các điều kiện kỹ thuật, dữ liệu hoặc vận hành trước khi được đưa vào sử dụng.

### 7.1. Xác định thẩm quyền theo phạm vi

Không phải mọi ADR đều cần cùng một tập người tham gia. Quyết định về định nghĩa chỉ số cần chủ sở hữu nghiệp vụ; quyết định về tài nguyên dùng chung cần bên chịu trách nhiệm nền tảng; thay đổi hợp đồng có thể cần đại diện bên sử dụng bị ảnh hưởng.

Mục tiêu là có đúng người quyết định, với bằng chứng đủ cho phạm vi tác động. Tránh để hồ sơ trở thành một nghi thức xét duyệt không giúp giải quyết vấn đề, hoặc để người hiện thực hóa tự quyết những điều ngoài thẩm quyền được giao.

## 8. Xây giai đoạn theo khả năng sử dụng

Một giai đoạn nên tạo ra một kết quả có thể kiểm tra, chẳng hạn “người dùng được cấp quyền có thể truy vấn bảng đơn đã đối soát” hoặc “nhóm có thể chạy lại một phạm vi và công bố kết quả mà không tạo trùng”.

Những mốc chỉ ghi “cài Spark”, “thêm dbt” hoặc “tạo catalog” cho biết hoạt động nhưng chưa cho biết nhu cầu nào đã được đáp ứng.

Với mỗi giai đoạn, nên có:

- Kết quả người dùng hoặc vận hành nhận được.
- Sản phẩm và phạm vi dữ liệu.
- Phụ thuộc và điều kiện bắt đầu.
- Người chịu trách nhiệm thực hiện và chấp nhận.
- Nguồn lực, giả định thời gian và chi phí cần thiết.
- Kiểm tra cùng bằng chứng hoàn tất.
- Kế hoạch chuyển đổi, hỗ trợ và xem lại.

### 8.1. Phân biệt phụ thuộc thật với thứ tự thuận tiện

Nếu chưa có khóa và ngữ nghĩa nguồn, khó xây mô hình hiện hành đúng. Đây là phụ thuộc quan trọng. Trong khi đó, một số phần tài liệu, giao diện mẫu hoặc khảo sát người dùng có thể tiến hành song song.

Cần làm rõ đường công việc quyết định lịch hoàn thành và các khoảng chờ bên ngoài, như quyền truy cập nguồn hoặc xác nhận định nghĩa. Không nên cộng giờ công rồi coi đó là thời gian lịch nếu nhiều nhiệm vụ phụ thuộc tuần tự.

## 9. Lộ trình minh họa cho sản phẩm đơn hàng

Lộ trình dưới đây tiếp tục tình huống ADR-004. Thời lượng cụ thể cần được lập từ công suất nhóm và bằng chứng dự án; các giai đoạn thể hiện kết quả và điều kiện chuyển tiếp.

| Giai đoạn | Kết quả cần tạo | Điều kiện quan trọng để hoàn tất |
| --- | --- | --- |
| 0 — Làm rõ yêu cầu và nguồn | Hợp đồng sản phẩm, nguồn, người sở hữu và phạm vi đầu tiên | Định nghĩa, khóa, thời gian, xóa, quyền và mốc công bố được xác nhận; câu hỏi còn mở có đầu mối |
| 1 — Đường dữ liệu cơ bản có thể đối soát | Nạp phạm vi hữu hạn, bảng chuẩn hóa và báo cáo ngày | Kiểm tra grain, khóa, chỉ số, quyền; truy vết từ đầu ra về nguồn; công bố có trạng thái rõ |
| 2 — Cập nhật tăng dần | Trạng thái đơn phục vụ nhu cầu trong ngày | Kiểm chứng mốc nạp, gửi lại, phiên bản, xóa, độ trễ và phục hồi; có cảnh báo và hỗ trợ |
| 3 — Tái xử lý và chuyển đổi an toàn | Chạy lại, backfill và công bố lại theo phạm vi | Có đầu vào, logic, đối soát; không tạo trùng hoặc ghi đè sai trạng thái mới; thử khôi phục |
| 4 — Mở rộng theo nhu cầu | Thêm nguồn, miền hoặc mục tiêu phù hợp | Chi phí, công suất, quyền và trách nhiệm được xem lại; ADR mới nếu thay đổi đáng kể |

Tên và số giai đoạn có thể được điều chỉnh. Chất lượng, quyền và khả năng quan sát cần xuất hiện từ phạm vi đầu, rồi được hoàn thiện theo yêu cầu; không nên trì hoãn tất cả đến một giai đoạn mang tên “vận hành”.

### 9.1. Điều kiện bắt đầu và điều kiện hoàn tất khác nhau

Ví dụ với giai đoạn 2:

**Điều kiện bắt đầu:** có hợp đồng nguồn được xác nhận, quyền truy xuất phù hợp, bảng nền và cách diễn giải phiên bản đã được kiểm tra trên phạm vi cơ bản.

**Điều kiện hoàn tất:** đường tăng dần đáp ứng các tình huống đã thống nhất, có bằng chứng độ trễ đầu cuối ở tải đại diện, có giám sát và runbook, người chịu trách nhiệm chấp nhận kết quả trong phạm vi cam kết.

Một công việc có thể đã viết xong mã nhưng chưa hoàn tất giai đoạn vì chưa đo độ trễ hoặc chưa kiểm tra phục hồi. Ngược lại, kết quả học được từ thử nghiệm có thể khiến nhóm thay đổi quyết định trước khi triển khai rộng.

### 9.2. Dùng giai đoạn để giảm bất định

Mỗi giai đoạn nên xử lý một hoặc vài bất định quan trọng. Ví dụ:

- Nguồn có thực sự cung cấp thay đổi đầy đủ không?
- Mô hình hiện hành có diễn giải đúng phiên bản và xóa không?
- Tải cao điểm có làm vượt mục tiêu không?
- Nhóm có thể phục hồi trong cửa sổ nguồn còn phát lại không?
- Chi phí thực tế có phù hợp mô hình ban đầu không?

Nếu một thử nghiệm không thể thay đổi quyết định nào hoặc không giúp kiểm tra điều kiện quan trọng, cần xem lại mục đích của nó.

## 10. Viết tiêu chí hoàn tất bằng bằng chứng

Có thể tổ chức một ma trận như sau:

| Khía cạnh | Tình huống kiểm tra | Bằng chứng mong đợi |
| --- | --- | --- |
| Grain và khóa | Nguồn có nhiều phiên bản và lần nhận lại | Bảng hiện hành đúng một dòng mỗi khóa theo hợp đồng |
| Trạng thái | Phiên bản mới hủy hoặc xóa mềm một đơn | Đầu ra phản ánh đúng quy tắc và không giữ sai trạng thái cũ |
| Độ trễ | Tải đại diện cùng trường hợp chờ tài nguyên | Số đo từ thay đổi nguồn đến truy vấn được đầu ra |
| Dữ liệu đến muộn | Bản ghi tác động tới ngày đã công bố | Cập nhật hoặc điều chỉnh theo chính sách có thể truy vết |
| Chạy lại | Thực hiện hai lần cùng phạm vi và đầu vào | Không tạo tác dụng lặp ngoài ý muốn |
| Lỗi giữa chừng | Gián đoạn trước công bố | Không trình bày một phần kết quả như sản phẩm hoàn tất |
| Quyền | Người dùng có và không có quyền tương ứng | Kết quả truy cập đúng chính sách ở lớp thực thi |
| Vận hành | Người khác làm theo runbook | Có thể chẩn đoán và thực hiện hành động trong phạm vi được giao |
| Chi phí | Chạy thường xuyên và một đợt backfill đại diện | Đo mức dùng, giải thích chênh lệch với dự kiến |

Không cần mọi sản phẩm có cùng bộ kiểm tra. Bộ kiểm tra phải xuất phát từ hợp đồng và những rủi ro quan trọng, tránh viết nhiều kiểm tra chỉ lặp lại cấu trúc mã mà không giúp đánh giá kết quả.

## 11. Lập kế hoạch chuyển đổi và khôi phục

Đưa phiên bản mới vào dùng là một bước kiến trúc và vận hành, không chỉ là chạy lệnh triển khai.

Một kế hoạch chuyển đổi nên xác định:

1. Dữ liệu nền và phạm vi cần nạp hoặc tái tạo.
2. Mốc nguồn và phiên bản logic tương ứng.
3. Cách chạy song song hoặc kiểm tra đầu ra mới nếu phù hợp.
4. Điều kiện so sánh: cùng định nghĩa, cùng phạm vi, cùng thời điểm chốt.
5. Điểm chuyển giao diện hoặc bản công bố hiện hành.
6. Những người dùng và hệ thống cần biết thay đổi.
7. Hành vi khi không đạt điều kiện chuyển đổi.
8. Cách xử lý dữ liệu đã ghi và các tác dụng sau chuyển đổi.
9. Điều kiện kết thúc giai đoạn theo dõi và dọn tài nguyên tạm.

### 11.1. Quay lại mã cũ không tự quay lại dữ liệu cũ

Nếu phiên bản mới đã cập nhật bảng hoặc thay schema, triển khai lại mã cũ có thể không đủ hoặc không còn tương thích. Khôi phục cần xem dữ liệu, schema, trạng thái xử lý, checkpoint và các đầu ra đã công bố.

Một backfill cũng có thể đang diễn ra trong lúc luồng tăng dần tiếp tục chạy. Cần ngăn dữ liệu hoặc logic cũ ghi đè một trạng thái mới hơn ngoài ý muốn. Cơ chế cụ thể có thể là phiên bản dữ liệu, phạm vi ghi, khóa và phiên bản nguồn, hoặc cách công bố tách biệt theo khả năng nền tảng.

### 11.2. Chạy song song cần có tiêu chí so sánh

Hai đường tính có thể khác nhau vì thời điểm chốt, dữ liệu đến sau hoặc định nghĩa mới. So sánh tổng bằng nhau chỉ có ý nghĩa khi các điều kiện tương ứng được kiểm soát.

Nếu mục đích thay đổi chính là sửa lỗi chỉ số, đầu ra mới không nên bị yêu cầu bằng hoàn toàn đầu ra cũ. Cần đối chiếu với quy tắc đã chấp nhận, phân loại phần khác dự kiến và điều tra phần khác chưa giải thích được.

## 12. Kết nối quyết định với mã và DataOps

Hồ sơ quyết định nên được lưu ở nơi nhóm có thể tìm, xem lịch sử và liên kết với thay đổi. Có thể đặt gần mã trong quản lý phiên bản hoặc trong hệ thống tài liệu phù hợp, miễn là tránh để nhiều bản có hiệu lực mâu thuẫn.

Trong một hệ thống dùng dbt, mô hình, kiểm thử và tài liệu có thể liên kết đến yêu cầu cùng ADR liên quan. Một tác vụ Spark có thể ghi metadata về phiên bản logic và phạm vi xử lý cần thiết. Công cụ điều phối quản lý lần chạy và phụ thuộc, còn quy trình triển khai giúp kiểm tra thay đổi trước khi đưa vào môi trường dùng chung.

Các liên kết hữu ích gồm:

- Yêu cầu sản phẩm tới ADR và tiêu chí nghiệm thu.
- ADR tới thiết kế và công việc triển khai.
- Thay đổi mã tới quyết định hoặc yêu cầu được hiện thực hóa.
- Phiên bản công bố tới mã, phạm vi đầu vào và lần chạy cần thiết.
- Runbook tới sơ đồ, cảnh báo và đầu mối sở hữu.
- ADR cũ tới ADR thay thế.

Mức truy vết phải phù hợp nhu cầu. Không nên hứa tái hiện một lần công bố nếu chưa giữ đủ dữ liệu, logic, tham chiếu và metadata cần thiết.

## 13. Theo dõi tiến độ và xem lại kế hoạch

Một kế hoạch cần thể hiện cả tiến độ và mức bất định. Với mỗi hạng mục, nên biết:

- Kết quả nào đã được chứng minh?
- Điều kiện nào chưa đạt và vì sao?
- Có phụ thuộc mới hoặc giả định nào bị bác bỏ không?
- Phạm vi, thời gian, ngân sách hoặc mức phục vụ có cần đổi không?
- Quyết định nào cần cập nhật hoặc thay thế?

Nên phân biệt ngày mục tiêu, ngày dự báo theo thông tin hiện tại và cam kết đã được chấp nhận. Nếu dự báo thay đổi, cần cập nhật cùng lý do và tác động; không âm thầm đổi ngày trong tài liệu rồi bỏ mất thông tin quan trọng.

### 13.1. Quản lý công việc bị hoãn

Một công việc bị hoãn nên có lý do, tác động, cách kiểm soát tạm thời, người sở hữu và điều kiện xem lại. Ví dụ, chưa tự động hóa một bước phục hồi có thể chấp nhận trong một phạm vi nhỏ nếu có quy trình thủ công được kiểm tra và năng lực thực hiện phù hợp.

Điều này khác với một rủi ro không được nhận diện. Nếu mức phục vụ phụ thuộc vào thao tác mà không ai có thể thực hiện đúng hạn, việc ghi nó vào danh sách “làm sau” không làm quyết định trở nên khả thi.

### 13.2. Đo kết quả thay vì chỉ số hoạt động

Số ADR đã viết hoặc số công cụ đã cài không phản ánh trực tiếp giá trị. Có thể theo dõi thời gian đưa thay đổi vào sử dụng, mức đạt độ mới, tỷ lệ sự cố liên quan đến thay đổi, thời gian phục hồi, mức dùng sản phẩm và chênh lệch chi phí.

Các chỉ số cần được định nghĩa theo phạm vi và cách đo rõ. Mục tiêu là đánh giá khả năng phục vụ và vận hành, không tạo một bộ số liệu khiến nhóm tối ưu số lượng tài liệu hoặc tác vụ.

## 14. Những sai lầm cần tránh

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| ADR chỉ ghi tên công cụ và người chọn | Không biết bối cảnh hay đánh đổi | Ghi vấn đề, phương án, tiêu chí và hệ quả |
| Mô tả giả định như sự thật | Cam kết dựa trên điều chưa được kiểm chứng | Tách bằng chứng, giả định, mục tiêu và đầu mối xác minh |
| Chỉ ghi lý do ủng hộ phương án chọn | Khó đánh giá lại khi điều kiện đổi | Ghi giới hạn và khi nào phương án khác đáng cân nhắc |
| Sửa hồ sơ cũ để che mất quyết định trước | Không truy được quá trình thay đổi | Liên kết quyết định mới và hồ sơ bị thay thế |
| Giai đoạn chỉ là danh sách công cụ | Hoàn thành hoạt động nhưng chưa có sản phẩm dùng được | Định nghĩa kết quả và bằng chứng hoàn tất |
| Để chất lượng, quyền và phục hồi đến cuối | Phát hiện quá muộn các phụ thuộc quan trọng | Đưa yêu cầu thiết yếu vào từ phạm vi đầu |
| Coi viết xong mã là hoàn tất | Chưa có bằng chứng vận hành hoặc nghiệm thu | Kiểm tra đầy đủ điều kiện của giai đoạn |
| Coi rollback mã là rollback toàn hệ thống | Dữ liệu, trạng thái và schema có thể không tương thích | Lập kế hoạch khôi phục riêng cho các phần liên quan |

## 15. Bài tập vận dụng

Một nhóm đề xuất chuyển toàn bộ pipeline sang streaming vì người dùng muốn xem đơn mới trong mười phút. Hệ thống hiện chạy batch mỗi giờ. Nhóm chưa đo độ trễ nguồn, chưa biết dữ liệu có được gửi lại không và chỉ có một người từng vận hành luồng liên tục. Họ dự kiến giai đoạn đầu “cài công cụ”, giai đoạn sau “xây báo cáo” và giai đoạn cuối “thêm chất lượng dữ liệu”.

Hãy thực hiện:

1. Viết một tiêu đề ADR gắn với vấn đề thay vì tên công nghệ.
2. Liệt kê ít nhất ba điều cần xác minh trước khi chấp nhận phương án.
3. Đưa ra hai phương án thay thế có thể đánh giá cùng nhu cầu mười phút.
4. Viết quyết định theo điều kiện, nếu bằng chứng hiện tại chưa đủ.
5. Thay kế hoạch hoạt động bằng các giai đoạn có kết quả sử dụng hoặc vận hành.
6. Viết một điều kiện xem lại và một tiêu chí hoàn tất có thể kiểm tra.

**Gợi ý tự đối chiếu:** hồ sơ nên tập trung vào cách đáp ứng độ mới đơn hàng đầu cuối, xem cả batch tăng dần đủ nhanh và xử lý liên tục theo khả năng nguồn. Cần xác minh ngữ nghĩa thay đổi, gửi lại, thứ tự, xóa, độ trễ, tải, cửa sổ đọc lại và năng lực hỗ trợ. Một quyết định có thể chấp nhận bước thử nghiệm để thu bằng chứng mà chưa công bố mức phục vụ chưa được kiểm chứng. Các giai đoạn nên tạo hợp đồng nguồn, đường dữ liệu cơ bản đúng, khả năng cập nhật trong mục tiêu, phục hồi và chuyển đổi được kiểm tra. Chất lượng, quyền và quan sát thiết yếu phải đi cùng sản phẩm từ phạm vi đầu. Điều kiện xem lại cần gắn với thay đổi nhu cầu hoặc bằng chứng, còn tiêu chí hoàn tất cần nêu tình huống, cách đo và kết quả mong đợi.
