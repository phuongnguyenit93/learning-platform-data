# Lựa chọn máy chủ, nền tảng ứng dụng hoặc hạ tầng container

> **Trọng tâm bài học:** Chọn nơi chạy ứng dụng Python bằng điều kiện bắt buộc, ranh giới trách nhiệm và bằng chứng phù hợp với tải công việc. **Nguyên tắc cốt lõi:** Loại phương án không đạt điều kiện bắt buộc trước khi so ưu tiên; đóng gói thành container hay dùng nền tảng được quản lý không chuyển hết trách nhiệm ứng dụng và dữ liệu cho bên cung cấp.

## Mục tiêu học tập

- Phân biệt máy chủ tự quản lý, PaaS và container với giao diện WSGI/ASGI.
- Lập hồ sơ tải công việc, dữ liệu và điều kiện bắt buộc cho một ứng dụng Python.
- Phân công trách nhiệm về runtime, phụ thuộc, dữ liệu và phục hồi trong từng mô hình.
- Đối chiếu số liệu hiệu năng với đúng tải đầu vào và tính tổng điểm giả định cùng phạm vi.
- Lập quyết định hạ tầng có điều kiện, nêu khoảng trống bằng chứng và giới hạn tương thích khi quay lui.

Một ứng dụng Python chạy được trên máy phát triển mới chứng minh được một phần của bài toán. Khi đưa ứng dụng vào sử dụng, còn phải quyết định ai chịu trách nhiệm giữ tiến trình hoạt động, cập nhật môi trường, bảo vệ dữ liệu, theo dõi lỗi và phục hồi khi có sự cố. Lựa chọn hạ tầng là phân chia những trách nhiệm đó theo nhu cầu của ứng dụng và năng lực vận hành của nhóm.

Bài này hướng dẫn so sánh ba hướng: tự quản lý máy chủ, sử dụng nền tảng ứng dụng được quản lý và triển khai trên hạ tầng container. Mục tiêu là đưa ra một quyết định có điều kiện và có bằng chứng, không chọn công nghệ theo độ phổ biến.

Toàn bộ tình huống và số liệu dưới đây là **dữ liệu học tập giả lập do bài học đặt ra**, dùng để phân tích ngoại tuyến trên giấy. Chúng không phải kết quả đo, báo giá, cam kết của nhà cung cấp hay hướng dẫn triển khai thật. Không cần tạo tài khoản, thuê tài nguyên, mở kết nối mạng, cung cấp thông tin bí mật hoặc chạy bất kỳ lệnh nào.

## 1. Xác định đúng thứ đang lựa chọn

### 1.1. Ba hướng vận hành và phần giao nhau

**Máy chủ tự quản lý** là hướng nhóm nhận một máy vật lý hoặc máy ảo và chịu trách nhiệm cho nhiều lớp bên trong máy. Nhóm quyết định cách cài môi trường Python, chạy tiến trình, cập nhật hệ điều hành, ghi nhận lỗi và phục hồi ứng dụng. Nếu máy do một bên khác cung cấp, phần cứng hoặc lớp ảo hóa có thể nằm ngoài trách nhiệm của nhóm; điều đó không tự động làm cho hệ điều hành và ứng dụng được quản lý hộ.

**Nền tảng ứng dụng được quản lý**, thường được gọi là PaaS, nhận một đầu vào triển khai theo hợp đồng của nền tảng, chẳng hạn mã nguồn, gói dựng hoặc ảnh container. Nền tảng có thể đảm nhiệm khởi chạy và thay thế tiến trình, định tuyến yêu cầu, quản lý một phần môi trường chạy và cung cấp giao diện quan sát. Mức độ quản lý cụ thể khác nhau. Người chọn phải kiểm tra nền tảng nhận loại ứng dụng nào và phần nào vẫn thuộc nhóm.

**Hạ tầng container** chạy ứng dụng đã đóng gói thành ảnh container. Nó có thể chỉ là một máy chạy container, một cụm do nhóm tự quản lý, hoặc một dịch vụ container được quản lý. Container mô tả cách đóng gói và cô lập tiến trình; nó không tự xác định ai vá máy chủ, ai vận hành cụm hay ai chịu trách nhiệm sao lưu.

Ba nhãn này không loại trừ nhau hoàn toàn:

- Một máy ảo tự quản lý có thể chạy ứng dụng trong container.
- Một PaaS có thể nhận ảnh container nhưng vẫn che phần lớn công việc vận hành bên dưới.
- Một dịch vụ container được quản lý có thể quản lý nút chạy, trong khi nhóm vẫn phải thiết kế tài nguyên, cấu hình và khả năng phục hồi của ứng dụng.

Do đó, quyết định cần ghi rõ **mô hình cụ thể** thay vì chỉ viết “dùng container”. Trong bài, khi so sánh ba phương án, ta quy ước:

| Ký hiệu | Mô hình dùng để so sánh | Phạm vi quản lý giả định |
|---|---|---|
| A | Một máy ảo do nhóm tự quản lý | Bên cung cấp quản lý phần cứng và lớp ảo hóa; nhóm quản lý hệ điều hành trở lên |
| B | PaaS ứng dụng được quản lý | Nền tảng quản lý máy chạy, hệ điều hành và cơ chế duy trì tiến trình theo hợp đồng giả lập |
| C | Dịch vụ container được quản lý | Dịch vụ quản lý hạ tầng nút; nhóm quản lý ảnh, khai báo ứng dụng và chính sách vận hành ở cấp ứng dụng |

Đây là ranh giới của tình huống học tập, không phải mô tả mọi dịch vụ mang cùng tên.

### 1.2. Tách mô hình hạ tầng khỏi máy chủ ứng dụng Python

WSGI và ASGI là các giao diện giữa ứng dụng Python và máy chủ ứng dụng phù hợp. Chúng không phải lựa chọn thay thế cho máy ảo, PaaS hay container. Một ứng dụng theo WSGI vẫn có thể nằm trên cả ba hướng; ứng dụng theo ASGI cũng vậy nếu môi trường hỗ trợ yêu cầu của nó.

Cần phân biệt:

- **Máy chủ hạ tầng**: tài nguyên tính toán và môi trường hệ điều hành.
- **Máy chủ ứng dụng**: tiến trình tiếp nhận yêu cầu và gọi ứng dụng Python theo giao diện phù hợp.
- **Bộ định tuyến hoặc proxy phía trước**: chuyển yêu cầu tới tiến trình thích hợp, có thể do nhóm hoặc nền tảng quản lý.

Việc nền tảng có một địa chỉ truy cập cho ứng dụng không chứng minh rằng cách chạy tiến trình đã phù hợp. Ngược lại, việc đóng gói được máy chủ ứng dụng trong một ảnh container cũng không chứng minh ứng dụng có khả năng chịu lỗi.

## 2. Bắt đầu từ hồ sơ ứng dụng, không từ tên nền tảng

Trước khi so sánh, lập một hồ sơ ngắn về tải công việc. Một mục “chưa biết” hữu ích hơn một giả định bị bỏ quên.

| Câu hỏi | Vì sao ảnh hưởng đến lựa chọn |
|---|---|
| Ứng dụng là CLI, API, giao diện web hay tác vụ theo lịch? | Một công việc chạy xong rồi thoát không nhất thiết cần dịch vụ web thường trực |
| Tác vụ kéo dài bao lâu? Có kết nối duy trì lâu không? | Cần đối chiếu giới hạn vòng đời công việc, yêu cầu và kết nối |
| Tải thiên về I/O hay CPU? | Tăng số yêu cầu đồng thời không tự tạo thêm năng lực xử lý CPU |
| Có thư viện nhị phân hoặc phụ thuộc hệ điều hành đặc biệt không? | Môi trường dựng và môi trường chạy phải tương thích |
| Dữ liệu nào phải tồn tại sau khi tiến trình hoặc máy bị thay? | Quyết định nơi lưu trữ bền vững, sao lưu và khôi phục |
| Có tiến trình nền, hàng đợi hoặc lịch chạy không? | Phải xác định cách khởi chạy, quan sát và ngăn xử lý trùng ngoài ý muốn |
| Chấp nhận gián đoạn, mất dữ liệu đến mức nào? | Quyết định số bản chạy, dự phòng và mục tiêu phục hồi |
| Nhóm dành bao nhiêu công sức vận hành? | Một phương án rẻ về tài nguyên có thể vượt quá năng lực trực sự cố |
| Có ràng buộc về vị trí, quyền truy cập hoặc nơi lưu dữ liệu không? | Đây có thể là điều kiện loại trực tiếp, không phải tiêu chí để bù điểm |
| Thời hạn bàn giao là khi nào? | Chi phí học và xây quy trình mới có thể ảnh hưởng khả năng hoàn thành |

Đối với hệ sinh thái ứng dụng Python, cần xét cả môi trường và phụ thuộc. Gói Python thuần, gói có thành phần biên dịch và thư viện hệ thống có thể đòi hỏi cách dựng khác nhau. Môi trường ảo giúp tách phụ thuộc Python, nhưng không thay thế quản lý hệ điều hành, dữ liệu hay tài nguyên tính toán. Ảnh container giúp mô tả môi trường chạy rõ hơn, nhưng vẫn cần kiểm soát phiên bản phụ thuộc và cập nhật ảnh.

Một bản hồ sơ nên kết thúc bằng hai danh sách:

1. **Điều kiện bắt buộc**: thiếu một điều kiện thì phương án không hợp lệ.
2. **Ưu tiên có thể đánh đổi**: ví dụ muốn giảm thao tác thủ công nhưng chấp nhận ít quyền tùy biến hệ điều hành hơn.

Không dùng tổng điểm cao để bù cho một điều kiện bắt buộc bị vi phạm.

## 3. So sánh theo trách nhiệm vận hành

### 3.1. Ma trận trách nhiệm

Trong bảng sau, “nhóm” là nhóm chịu trách nhiệm cho ứng dụng. Các cột B và C tuân theo đúng giả định của mục 1; ngoài tình huống này phải đọc lại phạm vi dịch vụ.

| Công việc | A: máy ảo tự quản lý | B: PaaS ứng dụng | C: container được quản lý |
|---|---|---|---|
| Phần cứng, lớp ảo hóa | Bên cung cấp theo thỏa thuận | Nền tảng | Dịch vụ hạ tầng |
| Hệ điều hành của máy chạy | Nhóm | Nền tảng | Dịch vụ, với phần nút đã nhận quản lý |
| Môi trường Python | Nhóm cài đặt và cập nhật | Phân chia theo cơ chế runtime của nền tảng | Nhóm duy trì runtime trong ảnh |
| Gói Python và thư viện ứng dụng | Nhóm | Nhóm | Nhóm |
| Khởi chạy lại tiến trình | Nhóm thiết kế cơ chế | Nền tảng cung cấp cơ chế; nhóm xác định ứng dụng khỏe hay lỗi | Dịch vụ thực hiện theo khai báo; nhóm thiết kế khai báo và tín hiệu sức khỏe |
| Số bản chạy và tài nguyên | Nhóm | Nhóm chọn cấu hình, nền tảng cấp tài nguyên theo khả năng hỗ trợ | Nhóm chọn tài nguyên và chính sách, dịch vụ thực thi trong giới hạn |
| Dữ liệu nghiệp vụ | Nhóm chịu trách nhiệm | Nhóm chịu trách nhiệm | Nhóm chịu trách nhiệm |
| Sao lưu và kiểm chứng khôi phục | Nhóm | Nhóm xác định nhu cầu và kiểm chứng phần dịch vụ cung cấp | Nhóm xác định nhu cầu và kiểm chứng phần dịch vụ cung cấp |
| Quyền truy cập và cấu hình nhạy cảm | Nhóm | Nhóm cấu hình đúng trong cơ chế nền tảng | Nhóm cấu hình đúng trong cơ chế dịch vụ |
| Log, số đo, cảnh báo và người nhận | Nhóm thiết kế, tích hợp | Nhóm chọn dữ liệu cần theo dõi, thời gian lưu và người xử lý | Nhóm chọn dữ liệu cần theo dõi, thời gian lưu và người xử lý |
| Quyết định phát hành và quay lui | Nhóm | Nhóm | Nhóm |

“Có cơ chế” khác với “đã có quy trình hoạt động”. Nền tảng có thể thay tiến trình bị dừng, nhưng không tự hiểu một giao dịch nghiệp vụ bị xử lý sai. Một cơ chế sao lưu có thể tồn tại, nhưng nhóm vẫn phải biết dữ liệu nào được sao lưu, khôi phục đến đâu và ai có thể làm điều đó.

### 3.2. Khi nào từng hướng có thể phù hợp?

**Máy chủ tự quản lý** đáng cân nhắc khi ứng dụng thực sự cần quyền điều khiển hệ điều hành hoặc phụ thuộc mà hai mô hình còn lại không đáp ứng được. Nhóm phải có khả năng duy trì máy, cập nhật, quan sát, thay thế khi hỏng và quản lý thay đổi. Một máy duy nhất là một miền lỗi rõ ràng; việc có nhiều tiến trình trên máy đó không loại bỏ rủi ro mất máy.

**PaaS ứng dụng** đáng cân nhắc khi tải công việc nằm trong hợp đồng của nền tảng và nhóm muốn giảm công việc ở lớp máy chạy. Đổi lại, phải kiểm tra các giới hạn có liên quan: phụ thuộc hệ thống, loại tiến trình, thời gian chạy, kết nối dài, lưu trữ cục bộ, khả năng quan sát và quy trình phát hành. Không được suy “được quản lý” thành “không có việc vận hành”.

**Container được quản lý** đáng cân nhắc khi cần một ảnh chạy nhất quán, có nhiều loại tiến trình hoặc tổ chức đã có năng lực vận hành theo mô hình này. Lợi ích phải đi cùng công sức duy trì ảnh, phân bổ tài nguyên, theo dõi triển khai và xử lý sự cố. Nếu nhóm chỉ cần một API nhỏ và chưa có quy trình container, thêm nhiều lớp điều phối có thể làm quyết định khó vận hành hơn mà chưa giải quyết một nhu cầu bắt buộc nào.

Đừng chọn máy chủ chỉ vì “được toàn quyền”, PaaS chỉ vì “nhàn”, hoặc container chỉ vì “dễ mở rộng”. Hãy viết rõ quyền nào cần dùng, trách nhiệm nào giảm được và giới hạn nào vẫn phải chấp nhận.

## 4. Vẽ kiến trúc tối thiểu trước khi so điểm

Một ứng dụng web Python có tác vụ nền có thể được mô tả ở mức khái niệm như sau:

```text
Yêu cầu nghiệp vụ
        |
        v
Lớp tiếp nhận và định tuyến
        |
        v
Tiến trình web Python  ----->  Kho dữ liệu bền vững
        |
        v
Hàng đợi công việc  -------->  Tiến trình nền Python
                                      |
                                      v
                              Kho dữ liệu bền vững

Quan sát: log, số đo, dấu vết lỗi ở từng phần cần thiết
Phát hành: hiện vật đã kiểm thử, cấu hình và kế hoạch quay lui
```

Sơ đồ Mermaid tương ứng làm rõ các quan hệ; đây chỉ là mô hình đọc ngoại tuyến, không biểu diễn điểm truy cập hay cấu hình chạy thật:

```mermaid
flowchart LR
    R["Yêu cầu nghiệp vụ"] --> P["Tiếp nhận và định tuyến"]
    P --> W["Tiến trình web Python"]
    W --> D["Kho dữ liệu bền vững"]
    W --> Q["Hàng đợi công việc"]
    Q --> B["Tiến trình nền Python"]
    B --> D
    W --> O["Quan sát web và tiến trình nền"]
    B --> O
    F["Hồ sơ phát hành và tương thích"] -.-> W
    F -.-> B
```

Sơ đồ này không quy định số máy hay số bản chạy. Nó buộc người lựa chọn xác định ranh giới giữa các vai trò:

- Web xử lý yêu cầu; tác vụ lâu không mặc nhiên phải giữ yêu cầu chờ cho đến khi hoàn tất.
- Tiến trình nền có vòng đời và cơ chế theo dõi riêng. Phải tính cả nguồn lực của nó trong phương án.
- Dữ liệu bền vững không nên bị đồng nhất với thư mục tạm của một bản chạy có thể bị thay thế.
- Hai bản chạy web cùng phụ thuộc vào một thành phần dữ liệu chưa có khả năng phục hồi thì toàn hệ thống vẫn có điểm yếu ở thành phần đó.
- Mở rộng web không tự mở rộng cơ sở dữ liệu, hàng đợi hoặc năng lực xử lý của tiến trình nền.

Đối với CLI chạy theo lô, có thể bỏ lớp tiếp nhận web và thay bằng một công việc có đầu vào, thời hạn, kết quả và điều kiện chạy lại rõ ràng. Đóng gói ứng dụng không nhất thiết dẫn đến việc vận hành một dịch vụ luôn bật.

## 5. Hiệu năng: chuyển kỳ vọng thành điều có thể kiểm chứng

### 5.1. Viết mục tiêu theo trải nghiệm và tải

“Chạy nhanh” chưa đủ làm tiêu chí. Một kỳ vọng cần chỉ rõ:

- Loại thao tác được quan sát, ví dụ truy vấn báo cáo hay nhận yêu cầu tạo công việc.
- Tải đầu vào: số yêu cầu mỗi giây, mức đồng thời, kích thước dữ liệu và thời gian duy trì tải.
- Độ trễ, tỷ lệ lỗi và thời gian hoàn thành công việc chấp nhận được.
- Tình trạng lúc đo: đã khởi động ổn định hay vừa thay bản chạy; có phụ thuộc bên ngoài hay không.
- Phạm vi kết luận: cấu hình, phiên bản hiện vật và thời điểm của bằng chứng.

Phân vị p95 biểu thị mức mà ít nhất khoảng 95% quan sát không vượt quá trong tập số liệu xét. Nó không phải độ trễ lớn nhất và không chứng minh 100% người dùng được đáp ứng dưới ngưỡng đó. Độ trễ trung bình thấp cũng có thể che giấu một nhóm yêu cầu rất chậm.

Phân biệt ba lớp thông tin:

| Loại thông tin | Ví dụ trong hồ sơ quyết định | Có thể kết luận gì? |
|---|---|---|
| Mục tiêu | Muốn p95 không quá 450 ms tại tải đã nêu | Cho biết điều cần đạt, chưa chứng minh đạt |
| Khả năng theo hợp đồng | Mô hình cho phép tiến trình nền độc lập | Cho biết khả năng hỗ trợ, chưa chứng minh hiệu năng ứng dụng |
| Bằng chứng quan sát | Kết quả của một phép đo có cấu hình và điều kiện rõ | Hỗ trợ kết luận trong phạm vi phép đo, không bảo đảm mọi tải tương lai |

Dữ liệu giả lập của bài học chỉ dùng tập lập luận về lớp thứ ba; nó không thay cho phép đo thực tế.

### 5.2. Không suy hiệu năng từ nhãn hạ tầng

- Container không tự làm thuật toán Python nhanh hơn. Nó thay đổi cách đóng gói và chạy; hiệu năng còn phụ thuộc tài nguyên, ứng dụng và các thành phần dữ liệu.
- ASGI và xử lý bất đồng bộ có thể phù hợp với nhiều công việc chờ I/O, nhưng không biến một tác vụ nặng CPU thành tác vụ không tốn CPU. Công việc đồng bộ gây chặn trong luồng xử lý vẫn cần được xem xét.
- Thêm tiến trình có thể tăng khả năng xử lý ở một số tải, nhưng cũng tiêu thụ thêm bộ nhớ và tăng số kết nối tới dữ liệu. Không có một số tiến trình đúng cho mọi ứng dụng.
- Tự động tăng bản chạy cần tín hiệu, thời gian khởi động và tài nguyên khả dụng. Nó không bảo đảm hấp thụ tức thì mọi đợt tải tăng.
- Hai cấu hình khác tài nguyên, bộ dữ liệu hoặc bộ nhớ đệm không tạo thành một so sánh hiệu năng công bằng chỉ vì cùng chạy một ứng dụng.

Ở giai đoạn lựa chọn, nên ghi những bằng chứng còn thiếu và cách xác nhận chúng về sau. Bài này chỉ mô tả nội dung cần có của bằng chứng, không thực hiện đo tải hoặc triển khai.

### 5.3. Khả năng phục hồi cũng phải có chỉ tiêu riêng

Một hệ thống đáp ứng nhanh khi mọi thành phần khỏe chưa chắc khôi phục được sau lỗi. Có thể mô tả yêu cầu bằng:

- **RTO**: mục tiêu thời gian khôi phục dịch vụ sau gián đoạn.
- **RPO**: mục tiêu về khoảng dữ liệu có thể mất, thường biểu diễn bằng thời gian giữa trạng thái có thể khôi phục và lúc sự cố.

Ví dụ giả định “RTO không quá 60 phút, RPO không quá 15 phút” là yêu cầu để thiết kế và kiểm chứng; chỉ ghi hai con số đó không tạo ra khả năng phục hồi. Lưu bản sao mà chưa xác nhận tính dùng được của bản sao cũng chưa đủ bằng chứng.

## 6. Sản phẩm mẫu: chọn nơi chạy ứng dụng Sổ việc

### 6.1. Đề bài và dữ kiện sở hữu trong bài

Nhóm học tập sở hữu một ứng dụng Python giả định tên **Sổ việc**, chỉ dùng dữ liệu tổng hợp về công việc nội bộ. Mô hình cần đánh giá gồm một API, một tiến trình nền xuất báo cáo, hàng đợi và kho dữ liệu bền vững. Không có dữ liệu cá nhân thật, dịch vụ thật hay yêu cầu kết nối ra ngoài.

Các điều kiện bắt buộc của tình huống:

1. Web và tiến trình nền có thể chạy độc lập. Một công việc xuất báo cáo giả định dài 8 phút không phải giữ một yêu cầu web mở trong suốt thời gian đó.
2. Dữ liệu nghiệp vụ và tệp kết quả phải nằm ở nơi bền vững ngoài vòng đời bản chạy ứng dụng.
3. Có cách nhận biết phát hành lỗi, quay lại hiện vật trước và quan sát cả web lẫn tiến trình nền ở mức thiết kế.
4. Công sức vận hành định kỳ không vượt **10 giờ quy đổi mỗi tháng** của nhóm.
5. Kỳ vọng cho API ở tải ổn định 40 yêu cầu/giây với bộ dữ liệu tổng hợp đã cố định: **p95 không quá 450 ms**, **tỷ lệ lỗi không quá 0,5%**.
6. Đợt tăng tải cần xem xét riêng: 80 yêu cầu/giây trong 5 phút, cùng hai ngưỡng p95 và lỗi. Không được lấy kết quả tải ổn định thay cho kết quả đợt tăng tải.

Nhóm không cần quyền sửa nhân hệ điều hành, không cần phần cứng chuyên biệt và chưa có một cụm container sẵn được nhóm khác vận hành hộ. Mục tiêu RTO là 60 phút, RPO là 15 phút; chưa phương án nào có bằng chứng khôi phục trong bộ dữ kiện này.

Để tập so sánh, bài học cung cấp ba hồ sơ giả lập sau. Mọi phương án đều giả định có cùng các vai trò dữ liệu và hàng đợi; chi phí và thời gian vận hành bên dưới tính cho toàn phạm vi đó, tránh so một phương án đầy đủ với một phương án thiếu thành phần.

| Thuộc tính giả lập | A: máy ảo tự quản lý | B: PaaS ứng dụng | C: container được quản lý |
|---|---|---|---|
| Chạy web và tiến trình nền riêng | Có | Có theo hợp đồng giả lập | Có |
| Dữ liệu bền vững ngoài bản chạy | Có trong thiết kế | Có trong thiết kế | Có trong thiết kế |
| Mô tả được quan sát và quay lui hiện vật | Có | Có | Có |
| Công sức định kỳ | 18 giờ quy đổi/tháng | 6 giờ quy đổi/tháng | 9 giờ quy đổi/tháng |
| Công sức chuẩn bị một lần | 24 giờ quy đổi | 12 giờ quy đổi | 32 giờ quy đổi |
| Chỉ số tài nguyên và dịch vụ mỗi tháng | 80 điểm | 120 điểm | 110 điểm |

“Điểm” là đơn vị chi phí giả định trong bài, không phải một loại tiền và không quy đổi sang giá dịch vụ nào. “Giờ quy đổi” là ước lượng học tập về công sức của nhóm, chưa phải thời gian thực đo. Không dùng bảng này làm căn cứ mua dịch vụ.

Bộ bằng chứng hiệu năng dưới đây cũng được **dựng giả lập**, không có lần chạy thử nào đã diễn ra. Ta giả định chúng cùng phiên bản ứng dụng, dữ liệu, hỗn hợp yêu cầu và cách tính tỷ lệ lỗi; phần tài nguyên của mỗi hồ sơ đã được ghi nhận trong thiết kế giả lập.

| Quan sát được dựng cho bài tập | A | B | C |
|---|---:|---:|---:|
| API p95 tại 40 yêu cầu/giây, trạng thái ổn định | 310 ms | 340 ms | 320 ms |
| Tỷ lệ lỗi tại 40 yêu cầu/giây | 0,2% | 0,2% | 0,2% |
| API p95 trong đợt 80 yêu cầu/giây, 5 phút | 690 ms | 420 ms | 390 ms |
| Tỷ lệ lỗi trong đợt tăng tải | 1,2% | 0,4% | 0,3% |

Không có dữ kiện về khởi động nguội, mất một bản chạy, khôi phục dữ liệu, thay đổi lược đồ hoặc sự cố hàng đợi. Đây là các khoảng trống cần được nêu ra, không được tự điền bằng kết luận “được nền tảng lo”.

**Yêu cầu tự làm trước khi đọc phần đối chiếu:**

- Lọc phương án không đáp ứng điều kiện bắt buộc.
- Chọn một phương án để tiếp tục thẩm định và giải thích vì sao chưa thể phê duyệt vận hành thật.
- Dùng mô hình chi phí học tập ở mục 6.2 để tính tổng cho ba tháng.
- Ghi hai trách nhiệm vẫn thuộc nhóm dù chọn B hoặc C.
- Nêu một thay đổi nhu cầu có thể khiến quyết định phải được xem xét lại.

### 6.2. Mô hình so sánh công sức và chi phí giả định

Để đặt công sức cạnh chỉ số tài nguyên trong cùng bài tập, quy ước **1 giờ quy đổi = 5 điểm**. Đây chỉ là trọng số ra quyết định giả định. Không đại diện cho lương, giá nhân công hoặc phí dịch vụ trên thị trường.

```text
Tổng điểm trong N tháng
  = điểm tài nguyên/dịch vụ mỗi tháng × N
  + giờ vận hành định kỳ mỗi tháng × N × 5
  + giờ chuẩn bị một lần × 5
```

Mô hình đã gộp các thành phần được nêu trong hồ sơ; không tự cộng thêm một lần nữa. Nó chưa lượng hóa tác động của sự cố, công sức chuyển nền tảng về sau hoặc sự thay đổi quy mô. Nếu các yếu tố đó quan trọng, phải mở rộng hồ sơ và đánh giá lại, không coi tổng điểm hiện tại là toàn bộ chi phí sở hữu.

### 6.3. Tự đối chiếu: kết quả và giới hạn kết luận

<details>
<summary>Đối chiếu lập luận và phép tính cho tình huống Sổ việc</summary>

**Bước 1: loại theo điều kiện bắt buộc.** A vượt trần công sức 10 giờ/tháng và không đạt cả hai ngưỡng trong đợt tăng tải. Dù A đáp ứng mục tiêu tại tải ổn định và có điểm tài nguyên thấp nhất, hai ưu điểm đó không bù được điều kiện bị vi phạm. B và C phù hợp với các điều kiện đã có dữ kiện. Cả hai vẫn thiếu bằng chứng khôi phục và các xác nhận trước vận hành.

**Bước 2: tính nhất quán trong ba tháng.**

| Phương án | Tài nguyên/dịch vụ | Công sức định kỳ quy điểm | Chuẩn bị quy điểm | Tổng ba tháng |
|---|---:|---:|---:|---:|
| A | 80 × 3 = 240 | 18 × 3 × 5 = 270 | 24 × 5 = 120 | **630 điểm** |
| B | 120 × 3 = 360 | 6 × 3 × 5 = 90 | 12 × 5 = 60 | **510 điểm** |
| C | 110 × 3 = 330 | 9 × 3 × 5 = 135 | 32 × 5 = 160 | **625 điểm** |

A vẫn bị loại, không được đưa trở lại chỉ vì một phép tính tổng. Trong hai phương án còn lại, B thấp hơn C 115 điểm cho khoảng ba tháng theo trọng số giả định. Nếu bỏ trọng số công sức, kết quả về chi phí có thể đổi; đó là lý do phải công khai cách tính.

**Bước 3: đề xuất có điều kiện.** Với đúng dữ kiện này, chọn **B để tiếp tục thẩm định**. B giảm công sức vận hành và chuẩn bị so với C, nằm trong năng lực nhóm và đáp ứng các ngưỡng của tập dữ liệu giả lập. C có p95 thấp hơn ở hai mức tải nhưng lợi thế đó chưa phải nhu cầu bắt buộc; cả hai đều nằm dưới ngưỡng của đề bài.

Không kết luận “PaaS nhanh hơn máy chủ” hoặc “container đắt hơn PaaS”. Bảng chỉ mô tả ba thiết kế giả định cho một ứng dụng. Thay đổi cấu hình, năng lực nhóm, phụ thuộc hoặc phạm vi dịch vụ có thể đổi kết quả.

**Bước 4: nêu điều kiện chưa đóng.** Trước bất kỳ quyết định vận hành thật nào, nhóm còn cần xác nhận khả năng khôi phục theo RTO/RPO, khả năng chạy công việc nền với vòng đời đã nêu, hành vi khi thay bản chạy và đủ dữ liệu quan sát để phân biệt lỗi ứng dụng với lỗi hạ tầng. Không có dữ kiện thì ghi “chưa xác nhận”.

Hai trách nhiệm rõ ràng vẫn thuộc nhóm là tính đúng đắn của nghiệp vụ và dữ liệu; một trách nhiệm khác là kiểm soát phụ thuộc, cấu hình và kế hoạch phát hành. Có cơ chế quay lui hiện vật cũng chưa bảo đảm quay lui được thay đổi dữ liệu: phiên bản cũ có thể không còn tương thích với lược đồ mới.

Nếu sau này xuất hiện phụ thuộc hệ điều hành mà hợp đồng B không hỗ trợ, B phải được đánh giá lại ở bước điều kiện bắt buộc. Nếu tổ chức đã có nền tảng container được vận hành chung, công sức chuẩn bị và vận hành của C cũng có thể đổi. Không mang nguyên các con số của bài sang bối cảnh mới.

</details>

### 6.4. Sản phẩm đầu ra: bản quyết định có trách nhiệm và điều kiện tương thích

Bản ghi hoàn chỉnh dưới đây chốt đầu ra học tập từ dữ kiện mục 6.1 đến kết quả đối chiếu mục 6.3. Đây là tài liệu quyết định tĩnh của nhóm sở hữu Sổ việc, không phải mã ứng dụng hay cấu hình triển khai.

| Trường | Nội dung quyết định ADR-SV-01 |
|---|---|
| Trạng thái | Đề xuất B để tiếp tục thẩm định; chưa phê duyệt vận hành thật |
| Phạm vi | API, tiến trình nền xuất báo cáo 8 phút, hàng đợi và kho dữ liệu bền vững; chỉ dữ liệu tổng hợp |
| Cơ sở chọn | B có 6 giờ quy đổi/tháng, đạt hai ngưỡng giả lập ở cả hai mức tải và tổng ba tháng là 510 điểm |
| Phương án đối chiếu | A bị loại bởi công sức và đợt tăng tải; C còn hợp lệ theo dữ kiện đã có nhưng tổng ba tháng là 625 điểm |
| Chủ thể chịu trách nhiệm | Nhóm ứng dụng chịu trách nhiệm nghiệp vụ, gói Python, cấu hình và quyết định phát hành; nhóm phụ trách dữ liệu của Sổ việc xác nhận phạm vi sao lưu và khả năng khôi phục; nền tảng B chỉ nhận phần máy chạy và duy trì tiến trình theo hợp đồng giả lập |
| Điều kiện tương thích | Hồ sơ phải chỉ rõ phiên bản Python, thư viện nhị phân và vòng đời công việc mà B hỗ trợ; hiện chưa có bằng chứng chi tiết nên không ghi là đã đạt |
| Điều kiện quay lui | Chỉ coi quay lại hiện vật cũ là phương án hợp lệ khi phiên bản cũ còn đọc/ghi đúng lược đồ và dữ liệu sau thay đổi; chưa có bằng chứng này thì giữ trạng thái chưa xác nhận |
| Khoảng trống chặn phê duyệt | RTO 60 phút, RPO 15 phút, khởi động lại, sự cố hàng đợi và tương thích dữ liệu chưa được xác nhận |
| Ngoại lệ cần mở lại quyết định | Xuất hiện thư viện hệ thống ngoài hợp đồng B hoặc công việc vượt vòng đời được hỗ trợ: đánh giá lại điều kiện bắt buộc, không tự chuyển sang A hay C |

Ba lựa chọn thiết kế quan trọng của sản phẩm này là **lọc trước khi tính điểm** để không dùng chi phí bù cho điều kiện bắt buộc; **giữ trạng thái có điều kiện** để phân biệt dữ liệu dựng với bằng chứng thật; và **ghi chủ thể cùng điều kiện tương thích** để việc được quản lý ở lớp hạ tầng không che khuất trách nhiệm phát hành và dữ liệu. Nhánh ngoại lệ trong hàng cuối buộc quay lại hồ sơ yêu cầu, thay vì khẳng định B luôn phù hợp.

## 7. Lập hồ sơ bằng chứng thay vì quyết định bằng ấn tượng

Một hồ sơ lựa chọn ngắn có thể dùng cấu trúc sau. Đây là mẫu ghi chép ngoại tuyến, không phải cấu hình triển khai.

```text
QUYẾT ĐỊNH HẠ TẦNG: Sổ việc
Trạng thái: Đề xuất B để tiếp tục thẩm định, chưa phê duyệt vận hành
Phạm vi: Web Python + tiến trình nền + hàng đợi + dữ liệu bền vững

Điều kiện bắt buộc:
- Web và tiến trình nền có vòng đời độc lập
- Dữ liệu nằm ngoài vòng đời bản chạy
- Công sức định kỳ <= 10 giờ quy đổi/tháng
- Mục tiêu độ trễ và lỗi có tải đầu vào xác định

Cơ sở:
- Hồ sơ giả lập A/B/C của bài học
- Mô hình ba tháng với trọng số 5 điểm/giờ quy đổi
- Các quan sát hiệu năng là dữ liệu dựng, không phải phép đo thật

Đánh đổi chấp nhận:
- Ít quyền tùy biến lớp máy chạy hơn A
- Phụ thuộc vào hợp đồng ứng dụng của B

Còn thiếu:
- Bằng chứng khôi phục theo RTO/RPO
- Bằng chứng hành vi khi bản chạy bị thay hoặc khởi động lại
- Xác nhận giới hạn liên quan đến tiến trình nền và phụ thuộc hệ thống

Điều kiện xem xét lại:
- Nhu cầu vượt hợp đồng B
- Tải hoặc yêu cầu dữ liệu thay đổi đáng kể
- Năng lực vận hành hay mô hình chi phí thay đổi
```

Khi làm dự án thật về sau, mỗi bằng chứng cần gắn với một câu hỏi và có nguồn phù hợp:

| Câu hỏi cần trả lời | Loại bằng chứng thích hợp | Điều không được suy ra |
|---|---|---|
| Mô hình hỗ trợ loại tiến trình nào? | Tài liệu chính thức, phạm vi hợp đồng và giới hạn có ngày xác nhận | Một trang giới thiệu chung không bảo đảm tính năng cụ thể |
| Ứng dụng đạt mục tiêu hiệu năng chưa? | Kết quả quan sát có tải, cấu hình, hiện vật và phương pháp rõ ràng | Hạn mức tài nguyên không tự chứng minh độ trễ |
| Dữ liệu có phục hồi được không? | Kết quả xác nhận phục hồi với phạm vi dữ liệu và mốc thời gian rõ ràng | Có bản sao không tự chứng minh bản sao sử dụng được |
| Ai xử lý khi ứng dụng lỗi? | Bảng trách nhiệm, cơ chế cảnh báo và quy trình xử lý đã thống nhất | Có bảng điều khiển không đồng nghĩa có người trực |
| Chi phí dự kiến bao nhiêu? | Báo giá hoặc điều khoản chính thức gắn với đơn vị và khối lượng dùng | Một giá khởi điểm không đại diện toàn cấu hình ứng dụng |
| Có rời nền tảng được không? | Danh sách phụ thuộc riêng, định dạng dữ liệu và kế hoạch chuyển đã được đánh giá | Có ảnh container không đồng nghĩa toàn bộ hệ thống di chuyển nguyên trạng |

Bài học không cung cấp tuyên bố về tính năng hoặc giá hiện hành của bất kỳ nhà cung cấp nào. Không cần mở dịch vụ thật để hoàn thành bài tập này.

## Lỗi thường gặp và cách sửa

### Chỉ so giá của một tiến trình web

**Biểu hiện:** Phương án A tính đủ dữ liệu, hàng đợi và công sức; phương án B chỉ tính một bản chạy web thì không thể so trực tiếp. **Nguyên nhân/hệ quả:** Phạm vi khác nhau làm phương án thiếu thành phần có vẻ rẻ hơn và có thể không đáp ứng ứng dụng. **Cách sửa:** Chuẩn hóa phạm vi trước: thành phần nào cần có, dung lượng và tải giả định là gì, phần nào đã tính và phần nào còn thiếu.

### Cho rằng container thay thế mọi quản lý môi trường

Ảnh có thể cố định nhiều thành phần chạy, nhưng vẫn cần cập nhật khi phụ thuộc thay đổi và bảo đảm tương thích với môi trường thực thi. Ảnh không chứa sẵn dữ liệu nghiệp vụ bền vững, quyền truy cập đúng hay một người chịu trách nhiệm sự cố.

**Biểu hiện:** Bỏ ma trận trách nhiệm vì đã có ảnh container. **Nguyên nhân/hệ quả:** Nhầm đóng gói với dịch vụ vận hành làm bỏ sót chủ thể cập nhật, lưu dữ liệu và xử lý lỗi. **Cách sửa:** Gán chủ thể cho ảnh/runtime, nút chạy, dữ liệu và phục hồi trong hồ sơ trước khi duyệt phương án.

### Dùng lưu trữ cục bộ như dữ liệu bền vững mà chưa kiểm tra

Bản chạy có thể bị thay; nhiều bản chạy cũng có thể nhìn thấy các vùng ghi cục bộ khác nhau. Phải phân loại tệp tạm, bộ nhớ đệm, tệp kết quả và dữ liệu nguồn. Với tệp cần giữ, thiết kế rõ nơi lưu, quyền truy cập, sao lưu và khôi phục.

**Biểu hiện:** Ghi tệp báo cáo cần giữ vào vùng tạm của bản chạy. **Nguyên nhân/hệ quả:** Đồng nhất vòng đời tệp với vòng đời dịch vụ có thể làm mất kết quả khi bản chạy bị thay. **Cách sửa:** Trong sơ đồ, nối tệp kết quả cần giữ tới vai trò lưu trữ bền vững ngoài bản chạy và ghi yêu cầu khôi phục riêng.

### Coi tăng bản chạy là cách sửa mọi nút thắt

Nếu thời gian nằm ở truy vấn dữ liệu, dịch vụ phụ thuộc hoặc xử lý CPU, thêm bản web có thể không giải quyết được nguyên nhân. Nó còn có thể tăng áp lực lên các thành phần dùng chung. Chọn hạ tầng dựa trên một mô hình tải và bằng chứng, không chỉ dựa trên khả năng tăng số lượng.

**Biểu hiện:** Đề xuất thêm bản web chỉ vì p95 cao. **Nguyên nhân/hệ quả:** Chưa xác định lớp gây chậm nên tài nguyên mới có thể làm tăng kết nối mà không giảm thời gian chờ. **Cách sửa:** Hồ sơ phải tách bằng chứng độ trễ web, dữ liệu và công việc nền; nếu thiếu thì ghi chưa đủ cơ sở để chọn cách mở rộng.

### Đánh đồng quay lui ứng dụng và quay lui dữ liệu

Khôi phục hiện vật trước là một thao tác ở lớp ứng dụng. Một thay đổi lược đồ hoặc dữ liệu không tương thích có thể khiến phiên bản trước không hoạt động. Hồ sơ phát hành phải nêu yêu cầu tương thích và phương án dữ liệu riêng, dù ứng dụng chạy trên mô hình nào.

**Biểu hiện:** Ghi “quay lại ảnh cũ là phục hồi xong”. **Nguyên nhân/hệ quả:** Bỏ qua quan hệ phiên bản ứng dụng–lược đồ khiến bản cũ có thể đọc/ghi sai. **Cách sửa:** Thêm ma trận tương thích phiên bản và điều kiện chặn quay lui; không đánh dấu sẵn sàng khi ô tương thích cần thiết còn chưa biết.

### Ghi “nhà cung cấp chịu trách nhiệm bảo mật”

Mỗi lớp có chủ thể khác nhau. Nhà cung cấp quản lý máy chạy không tự sửa lỗi phân quyền nghiệp vụ hay gói ứng dụng lỗi thời. Phải ghi trách nhiệm ở mức công việc: cập nhật runtime, quản lý phụ thuộc, cấp quyền, bảo vệ dữ liệu, quan sát truy cập và xử lý sự cố.

**Biểu hiện:** Mọi công việc bảo vệ ứng dụng đều gán cho nền tảng. **Nguyên nhân/hệ quả:** Hiểu sai ranh giới quản lý để lại khoảng trống về phụ thuộc và phân quyền. **Cách sửa:** Ghi một chủ thể chịu trách nhiệm chính cho từng công việc trong ma trận và nêu rõ phần nào cần xác nhận theo hợp đồng.

## Bài thực hành

Các bài độc lập dưới đây chỉ tạo bảng và hồ sơ tĩnh từ dữ kiện giả lập. Không cài đặt, chạy thử, kết nối dịch vụ hay dùng dữ liệu thật.

1. **Cơ bản: gán trách nhiệm.** Có sáu thẻ công việc: vá hệ điều hành máy ảo A; cập nhật runtime trong ảnh C; cập nhật gói Python của ứng dụng B; xác nhận khôi phục dữ liệu B; sửa phân quyền nghiệp vụ C; duy trì tiến trình theo hợp đồng B. Dùng ranh giới A/B/C ở mục 1 và ma trận mục 3. Đầu ra: bảng sáu hàng gồm chủ thể chịu trách nhiệm chính và một câu giải thích cho mỗi thẻ.
2. **Xử lý thiếu dữ kiện và giới hạn.** Một ứng dụng thuộc nhóm học tập có công việc nền 8 phút; bắt buộc chạy nền độc lập và công sức không quá 10 giờ quy đổi/tháng. Hồ sơ X hỗ trợ nền độc lập nhưng tối đa 5 phút/công việc, tốn 4 giờ/tháng; Y hỗ trợ nền độc lập tối đa 12 phút, tốn 9 giờ/tháng; Z tốn 7 giờ/tháng nhưng chưa biết có hỗ trợ nền độc lập hay không và chưa biết giới hạn vòng đời. Đầu ra: phân loại mỗi hồ sơ thành loại, tiếp tục thẩm định hoặc chưa đủ dữ kiện; ghi hai câu hỏi còn mở cho Z. Không suy khả năng từ tên mô hình.
3. **Biên tương thích dữ liệu.** Hai hiện vật v1 và v2 đều tương thích môi trường Python giả định. Với lược đồ d1, cả v1/v2 đọc ghi đúng; với d2, chỉ v2 đọc ghi đúng, v1 không tương thích. Xét độc lập hai trạng thái hiện tại: v2/d1 và v2/d2. Đầu ra: bảng cho biết quay về riêng hiện vật v1 có đủ về mặt tương thích hay không ở mỗi trạng thái, kèm điều kiện chặn cho trạng thái không đạt. Chỉ phân tích dữ kiện, không đề xuất lệnh hay thực hiện thay đổi lược đồ.
4. **Tổng hợp: viết quyết định có điều kiện.** Ứng dụng giả định của nhóm học tập cần web và công việc nền 6 phút độc lập, dữ liệu bền vững, công sức không quá 8 giờ/tháng; ở tải tổng hợp 55 yêu cầu/giây cần p95 ≤ 500 ms và lỗi ≤ 1%. Hai hồ sơ M/N đều có dữ liệu ngoài bản chạy và hỗ trợ công việc nền tới 8 phút. M có 7 giờ/tháng, p95 470 ms, lỗi 0,6%; N có 5 giờ/tháng, p95 520 ms, lỗi 0,3%. Các số liệu là dữ liệu dựng với cùng điều kiện; chưa có bằng chứng phục hồi hay tương thích với hiện vật cũ. Đầu ra: bản ghi gồm lựa chọn hoặc lý do chưa chọn, đối chiếu điều kiện, phân công bốn trách nhiệm (phụ thuộc, dữ liệu/khôi phục, quan sát, phát hành), hai khoảng trống chặn phê duyệt và một điều kiện xem xét lại. Không được viết thành phê duyệt vận hành thật.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Sáu thẻ:** Nhóm ứng dụng quản lý hệ điều hành A vì A chỉ giao phần cứng/ảo hóa cho bên cung cấp; nhóm duy trì runtime trong ảnh C vì dịch vụ C chỉ nhận lớp nút; nhóm cập nhật gói Python B vì đó là phụ thuộc ứng dụng; nhóm xác nhận khôi phục B vì nền tảng không tự quyết định mức dữ liệu chấp nhận mất; nhóm sửa phân quyền C vì đó là logic nghiệp vụ; nền tảng B cung cấp cơ chế duy trì tiến trình theo hợp đồng, còn nhóm vẫn xác định tín hiệu khỏe/lỗi. Phân biệt chủ thể cung cấp cơ chế với chủ thể chịu trách nhiệm kết quả ứng dụng.
2. **X loại, Y tiếp tục thẩm định, Z chưa đủ dữ kiện.** X không chứa được công việc 8 phút trong giới hạn 5 phút, dù ít công sức; Y đạt các điều kiện đã nêu nhưng chưa phải phê duyệt chung. Với Z cần hỏi: “Có loại tiến trình nền độc lập với web không?” và “Vòng đời tối đa của một công việc nền là bao lâu?”. Công sức thấp không chứng minh hai điều còn thiếu.
3. **v2/d1 → v1/d1:** đủ về mặt tương thích trong dữ kiện, vì v1 đọc ghi đúng d1; chưa suy ra đã đủ mọi điều kiện phục hồi. **v2/d2 → v1/d2:** không đủ, vì v1 không tương thích d2. Điều kiện chặn là chưa có trạng thái dữ liệu được xác nhận tương thích với v1 và đáp ứng yêu cầu dữ liệu; không được giả định đổi hiện vật sẽ tự đổi lại dữ liệu.
4. **Đề xuất M tiếp tục thẩm định, chưa phê duyệt vận hành.** M đạt 7 ≤ 8 giờ, 470 ≤ 500 ms, 0,6% ≤ 1% và các vai trò bắt buộc; N bị loại ở độ trễ 520 > 500 ms, dù có ít giờ hơn. Có thể gán nhóm ứng dụng quản lý phụ thuộc, nhóm dữ liệu xác nhận khôi phục, người phụ trách quan sát tiếp nhận dấu hiệu lỗi, người duyệt phát hành chịu trách nhiệm quyết định phiên bản. Cả bốn vai trò thuộc nhóm sở hữu và phải được phân công rõ, không tự quy cho nền tảng. Hai khoảng trống là bằng chứng phục hồi theo yêu cầu dữ liệu cần thống nhất và tương thích giữa hiện vật cũ với dữ liệu sau thay đổi. Nếu công việc nền tăng lên quá 8 phút thì phải xem lại điều kiện bắt buộc vì cả hai hồ sơ đều vượt giới hạn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “PaaS” và “container” không phải hai nhãn loại trừ nhau?
2. WSGI/ASGI giải quyết quan hệ nào, và vì sao chọn ASGI chưa chọn xong nơi chạy?
3. p95 thấp hơn ngưỡng có bảo đảm mọi yêu cầu đều nhanh hơn ngưỡng không?
4. Có bản sao dữ liệu và mục tiêu RTO/RPO đã đủ để kết luận phục hồi được chưa?
5. Điều gì có thể xảy ra với kho dữ liệu nếu chỉ tăng số bản chạy web?
6. Một điều kiện bắt buộc chưa có bằng chứng nên được đánh dấu đạt hay chưa xác nhận? Vì sao không cộng điểm ưu tiên để bù?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. PaaS mô tả mô hình quản lý theo hợp đồng, còn container mô tả đóng gói và cô lập tiến trình. Một PaaS có thể nhận ảnh container nên phải ghi ranh giới quản lý cụ thể, không suy từ tên.
2. Đây là giao diện giữa ứng dụng Python và máy chủ ứng dụng. Vẫn phải chọn môi trường, tài nguyên, cách duy trì tiến trình, dữ liệu và chủ thể vận hành; giao diện không quyết định các lớp đó.
3. Không. p95 mô tả một phân vị của tập quan sát, không phải giá trị lớn nhất; vẫn có thể có yêu cầu vượt ngưỡng và không được mở rộng kết luận sang tải chưa xét.
4. Chưa. RTO/RPO là mục tiêu và bản sao mới là đầu vào cho khôi phục; cần bằng chứng dữ liệu khôi phục dùng được và đáp ứng mục tiêu trong phạm vi xác định.
5. Số kết nối hoặc truy vấn đồng thời có thể tăng, làm nặng thêm điểm nghẽn dùng chung. Cần bằng chứng ở từng lớp chứ không mặc định tăng web sẽ cải thiện toàn hệ thống.
6. Ghi chưa xác nhận và nêu bằng chứng cần bổ sung. Điều kiện bắt buộc là cổng hợp lệ, không phải ưu tiên có thể trao đổi; điểm cao ở tiêu chí khác không chứng minh điều còn thiếu.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ nêu rõ các vai trò CLI/web/nền, thời lượng công việc và dữ liệu cần giữ của đúng ứng dụng.
- [ ] Điều kiện bắt buộc được tách khỏi ưu tiên; mỗi điều kiện có trạng thái đạt, không đạt hoặc chưa xác nhận.
- [ ] Phương án vi phạm điều kiện bắt buộc đã bị loại trước khi tính điểm ưu tiên.
- [ ] So sánh A/B/C dùng cùng phạm vi thành phần, đơn vị, khoảng thời gian và trọng số công khai.
- [ ] Bằng chứng hiệu năng phân biệt tải ổn định, đợt tăng tải, ngưỡng p95 và ngưỡng tỷ lệ lỗi.
- [ ] Số liệu dựng được ghi rõ là giả lập, không trình bày như đo thật hay báo giá dịch vụ.
- [ ] Ma trận chỉ rõ chủ thể cho runtime, phụ thuộc, dữ liệu/khôi phục, quan sát và quyết định phát hành.
- [ ] Sơ đồ đặt dữ liệu và tệp cần giữ ngoài vòng đời bản chạy; không mặc định lưu cục bộ là bền vững.
- [ ] Hồ sơ ghi RTO/RPO cùng khoảng trống bằng chứng, không đồng nhất việc có bản sao với phục hồi đã đạt.
- [ ] Quyết định nêu điều kiện tương thích môi trường và ứng dụng–lược đồ khi quay lui hiện vật.
- [ ] Có trạng thái phê duyệt rõ cùng điều kiện xem xét lại; điều chưa biết không bị ghi thành cam kết của nền tảng.
- [ ] Sản phẩm học tập chỉ là hồ sơ tĩnh, không chứa thông tin bí mật, điểm truy cập dịch vụ hay yêu cầu thực thi.

## 8. Tóm tắt cách ra quyết định

Một quy trình lựa chọn thực dụng gồm các bước liên kết với nhau:

1. Mô tả ứng dụng Python và các vai trò thực sự cần chạy: CLI, web, tiến trình nền, dữ liệu và hàng đợi.
2. Tách điều kiện bắt buộc khỏi ưu tiên có thể đánh đổi; ghi cả những điều chưa biết.
3. Xác định mô hình cụ thể và ranh giới quản lý của máy chủ, PaaS hoặc container, không dùng tên nhãn thay cho hợp đồng.
4. Lọc phương án không phù hợp trước khi so điểm.
5. So sánh cùng phạm vi, cùng khoảng thời gian; tính công sức chuẩn bị và vận hành bên cạnh tài nguyên.
6. Đọc bằng chứng hiệu năng trong đúng điều kiện tạo ra nó; không biến mục tiêu hay số liệu giả lập thành lời bảo đảm.
7. Ghi quyết định có điều kiện, trách nhiệm còn lại và điều kiện phải xem xét lại.

Hạ tầng phù hợp là hạ tầng đáp ứng được tải công việc, dữ liệu và yêu cầu phục hồi trong khả năng vận hành của nhóm. Với ứng dụng Python, đóng gói tốt và chọn đúng mô hình chạy là hai phần bổ trợ nhau; không phần nào thay thế kiểm thử, quan sát và trách nhiệm phát hành.

## Tài liệu tham khảo

- [Docker Docs](https://docs.docker.com/): Tra phần khái niệm về ảnh và container để phân biệt đóng gói ứng dụng với trách nhiệm vận hành toàn hệ thống.
- [Kubernetes Documentation](https://kubernetes.io/docs/): Tra phần Concepts về workload và lưu trữ để đối chiếu vai trò ứng dụng với lớp điều phối, không suy rằng có container là đã có khả năng phục hồi.
- [Heroku Dev Center](https://devcenter.heroku.com/): Tra tài liệu về mô hình dyno và loại tiến trình để biết những mục cần đối chiếu trong hợp đồng PaaS; không coi ví dụ này là xác nhận khả năng hay giá hiện hành của dịch vụ.
- [PEP 3333: Python Web Server Gateway Interface](https://peps.python.org/pep-3333/): Tra phạm vi giao diện WSGI giữa ứng dụng và máy chủ ứng dụng, tách khỏi quyết định chọn hạ tầng.
- [ASGI Documentation](https://asgi.readthedocs.io/): Tra đặc tả ASGI để phân biệt giao diện ứng dụng bất đồng bộ với nền tảng và môi trường chạy.
