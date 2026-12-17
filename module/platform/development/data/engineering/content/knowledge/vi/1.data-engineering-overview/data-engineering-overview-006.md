# Mối liên hệ giữa Data Engineering, DataOps, Analytics Engineering và quản trị

Một nền tảng dữ liệu có thể thu thập đúng bản ghi nhưng vẫn tạo ra những báo cáo không thống nhất. Một bảng có thể đúng công thức nhưng không có người chịu trách nhiệm khi dữ liệu ngừng cập nhật. Một pipeline có thể chạy ổn định nhưng cung cấp thông tin nhạy cảm cho phạm vi người dùng quá rộng. Những vấn đề này cần nhiều năng lực phối hợp, không thể giải quyết chỉ bằng một công cụ xử lý dữ liệu.

**Data Engineering xây dựng và vận hành nền tảng cùng luồng dữ liệu; Analytics Engineering biến dữ liệu thành các mô hình phân tích có thể sử dụng; DataOps tổ chức cách phát triển, kiểm tra và vận hành các sản phẩm dữ liệu; quản trị dữ liệu xác lập quyền quyết định, trách nhiệm và các quy tắc sử dụng dữ liệu.** Ranh giới công việc có thể khác nhau giữa các tổ chức, nhưng bốn góc nhìn này cần kết nối trong cùng một vòng đời.

Trong chương tổng quan kỹ thuật dữ liệu, bài này giúp bạn:

- Phân biệt bốn khái niệm mà không đồng nhất chúng với tên phòng ban.
- Nhận diện các vùng trách nhiệm giao nhau và những việc cần có chủ sở hữu rõ ràng.
- Hiểu vị trí của dbt, Spark, điều phối, kiểm tra chất lượng và lineage trong hệ thống phối hợp.
- Áp dụng các nguyên tắc vào việc tạo chỉ số mới, thay đổi schema và xử lý sự cố.
- Đánh giá một sản phẩm dữ liệu bằng cả giá trị sử dụng lẫn khả năng vận hành và quản trị.

## 1. Bốn góc nhìn về cùng một sản phẩm dữ liệu

Hãy xem một bảng tổng hợp đơn hàng là một sản phẩm dữ liệu: nó có người dùng, định nghĩa, cách cập nhật, chất lượng kỳ vọng và người chịu trách nhiệm. Bốn góc nhìn đặt ra những câu hỏi khác nhau cho sản phẩm đó.

| Góc nhìn | Câu hỏi trung tâm | Kết quả thường thấy |
| --- | --- | --- |
| Data Engineering, viết tắt DE | Làm thế nào đưa dữ liệu từ nguồn đến đích một cách đáng tin và có thể mở rộng? | Hệ thống thu thập, lưu trữ, xử lý, điều phối, cơ chế phục hồi |
| Analytics Engineering, viết tắt AE | Làm thế nào biến dữ liệu thành mô hình phân tích có ý nghĩa và dễ sử dụng? | Mô hình dữ liệu, bảng nghiệp vụ, lớp chỉ số, kiểm thử, tài liệu |
| DataOps | Làm thế nào thay đổi và vận hành sản phẩm dữ liệu có kiểm soát, có phản hồi? | Quản lý phiên bản, kiểm tra tự động, triển khai, giám sát, xử lý sự cố |
| Quản trị dữ liệu | Ai có quyền quyết định, ai chịu trách nhiệm và quy tắc nào áp dụng? | Quyền sở hữu, định nghĩa được thống nhất, chính sách, phân quyền, quy trình ngoại lệ |

DataOps là một cách tổ chức công việc, không chỉ là một nhóm chuyên môn độc lập. Quản trị dữ liệu cũng không chỉ là một nhóm xét duyệt bên ngoài pipeline. Chúng cần được thực hiện trong công việc của DE, AE, chủ sở hữu nghiệp vụ và những bộ phận liên quan.

Ở một nhóm nhỏ, một kỹ sư có thể vừa xây luồng nạp, vừa viết mô hình dbt, vừa trực vận hành. Ở tổ chức lớn, các nhiệm vụ có thể được tách thành nhiều nhóm. Dù cách chia nhân sự nào được chọn, cần phân biệt rõ **năng lực phải có** và **người chịu trách nhiệm thực hiện năng lực đó**.

## 2. Data Engineering: xây đường đi và khả năng vận hành dữ liệu

Data Engineering tập trung vào việc thiết kế, xây dựng và vận hành các hệ thống phục vụ vòng đời dữ liệu. Trong phạm vi mô-đun này, công việc bao gồm kho dữ liệu, lakehouse, luồng thu thập và biến đổi theo lô hoặc liên tục, cùng những cơ chế bảo đảm dữ liệu đến được nơi cần dùng.

Những trách nhiệm DE thường đảm nhận gồm:

- Kết nối cơ sở dữ liệu, API, tệp và luồng sự kiện.
- Thiết kế cách nạp ban đầu, nạp tăng dần hoặc thu nhận thay đổi.
- Tổ chức dữ liệu trên nền lưu trữ, kho dữ liệu hoặc lakehouse.
- Thiết kế xử lý trùng lặp, cập nhật, dữ liệu đến muộn và chạy lại.
- Quản lý năng lực tính toán, hiệu năng và chi phí của các luồng dữ liệu.
- Xây cơ chế quan sát, khôi phục và hỗ trợ vận hành.

Đầu ra DE không chỉ là “có dữ liệu trong bảng”. Một luồng dữ liệu hữu ích cần cho biết nó bao phủ phạm vi nào, được cập nhật đến đâu, có thể khôi phục ra sao và có giới hạn gì.

Ví dụ, một bảng CDC có thể chứa nhiều phiên bản của mỗi đơn hàng. DE cần giữ được khóa, thứ tự thay đổi và thông tin nguồn cần thiết. Nếu làm mất thứ tự phiên bản, lớp mô hình phía sau có thể không xác định được trạng thái hiện hành dù truy vấn SQL vẫn chạy thành công.

DE cũng có thể xây mô hình nghiệp vụ hoặc lớp cung cấp nếu cách phân công của tổ chức yêu cầu. Không có quy tắc phổ quát rằng DE chỉ được làm thu thập và lưu trữ.

## 3. Analytics Engineering: làm cho dữ liệu phân tích có nghĩa và dùng lại được

Analytics Engineering thường kết nối dữ liệu đã được đưa vào nền tảng với nhu cầu của nhà phân tích và người dùng nghiệp vụ. Trọng tâm là phát triển mô hình phân tích theo cách có cấu trúc, có kiểm thử và có tài liệu, thay vì để mỗi báo cáo tự diễn giải dữ liệu nguồn.

### 3.1. Những quyết định AE thường xử lý

AE cần làm rõ:

- Một dòng trong bảng đại diện cho điều gì, hay grain của bảng.
- Khóa nào dùng để nối và quan hệ giữa các bảng là một-một hay một-nhiều.
- Trạng thái hiện hành khác lịch sử thay đổi như thế nào.
- Quy tắc chọn bản ghi, xử lý giá trị thiếu và chuẩn hóa đơn vị.
- Chỉ số được tính theo thời điểm nào và những điều kiện nào được bao gồm.
- Cách trình bày dữ liệu để nhiều người dùng có thể sử dụng thống nhất.

Ví dụ, bảng `fct_orders` có thể có một dòng cho mỗi đơn hàng hiện hành, trong khi `fct_order_items` có một dòng cho mỗi dòng hàng. Nếu người dùng nối hai bảng rồi cộng tổng tiền đơn, một đơn có ba dòng hàng có thể bị cộng ba lần. Mô hình tốt phải làm rõ grain, quan hệ và cách tổng hợp đúng.

### 3.2. AE không tự quyết định mọi định nghĩa nghiệp vụ

AE thường hiện thực hóa và kiểm tra định nghĩa chỉ số, nhưng định nghĩa như “đơn hợp lệ” hay “khách hàng đang hoạt động” cần được thống nhất với người có thẩm quyền nghiệp vụ. Viết SQL đúng với một giả định chưa được thống nhất vẫn có thể tạo ra kết quả không đáp ứng mục đích sử dụng.

Một cách phối hợp hợp lý là:

1. Chủ sở hữu nghiệp vụ nêu mục đích, phạm vi và chấp nhận định nghĩa.
2. AE chuyển định nghĩa thành mô hình, ví dụ và kiểm thử cụ thể.
3. DE xác nhận dữ liệu nguồn và cơ chế cập nhật hỗ trợ được định nghĩa đó.
4. Người dùng kiểm tra những tình huống đại diện trước khi sử dụng rộng rãi.

Trong nhiều môi trường, dbt giúp tổ chức mô hình biến đổi, phụ thuộc, kiểm thử và tài liệu. Tuy nhiên, dùng dbt không tự bảo đảm mô hình đúng nghiệp vụ; công cụ cũng không thay thế quyền quyết định của chủ sở hữu dữ liệu.

## 4. DataOps: nối phát triển với vận hành và phản hồi

DataOps áp dụng cách làm có kiểm soát vào vòng đời sản phẩm dữ liệu: từ yêu cầu, viết mã, kiểm tra và triển khai đến quan sát kết quả trong vận hành. Nó kết nối con người, quy trình và công cụ để việc thay đổi dữ liệu có thể lặp lại, truy vết và sửa chữa.

Các thực hành thường gặp bao gồm:

- Quản lý phiên bản mã pipeline, mô hình, cấu hình và tài liệu liên quan.
- Kiểm tra thay đổi trước khi đưa vào môi trường dùng chung.
- Tách các môi trường phát triển, kiểm tra và phục vụ theo nhu cầu.
- Tự động hóa những bước triển khai có thể lặp lại.
- Theo dõi tình trạng tác vụ và chất lượng dữ liệu.
- Có hướng dẫn xử lý sự cố, chạy lại, backfill và phục hồi.
- Dùng thông tin vận hành để cải thiện thiết kế và quy trình.

### 4.1. Tác vụ thành công chưa đủ để kết luận dữ liệu tốt

Một tác vụ có thể trả về mã thành công nhưng tạo ra bảng rỗng vì nguồn không giao tệp. Một lần triển khai có thể đúng cú pháp nhưng thay đổi đơn vị từ VND sang nghìn VND. Vì vậy kiểm tra của DataOps cần bao phủ cả phần mềm lẫn ý nghĩa và trạng thái của dữ liệu.

| Loại kiểm tra | Ví dụ | Điều chưa thể tự kết luận |
| --- | --- | --- |
| Cấu trúc và biên dịch | Mô hình có cột cần thiết, biểu thức hợp lệ | Chỉ số đã đúng mục đích nghiệp vụ |
| Dữ liệu và hợp đồng | Khóa không rỗng, đầu ra không trùng khóa | Mọi bản ghi nguồn đều đã đến |
| Đối soát nghiệp vụ | Kết quả khớp bộ dữ liệu kiểm tra và quy tắc được chấp nhận | Mọi tình huống tương lai đã được bao phủ |
| Vận hành | Độ mới và thời gian chạy đạt mục tiêu | Người dùng đang hiểu đúng định nghĩa |

Kiểm tra tự động rất hữu ích nhưng không thay thế việc giải thích định nghĩa và ranh giới cam kết.

### 4.2. Thay đổi mã và thay đổi dữ liệu liên quan nhưng khác nhau

Nếu phát hiện mô hình đã cộng trùng đơn hàng trong bảy ngày, sửa mã chỉ ngăn lỗi tiếp diễn ở các lần chạy dùng mã mới. Những bảng đã công bố có thể vẫn sai. Quy trình cần xác định phạm vi ảnh hưởng, chạy lại dữ liệu bị tác động, kiểm tra kết quả và thông báo cho người dùng liên quan.

Tương tự, quay lại phiên bản mã cũ không tự khôi phục mọi thay đổi đã ghi vào bảng. Cần thiết kế riêng cách khôi phục dữ liệu, khả năng tái tạo từ dữ liệu gốc và sự tương thích giữa các phiên bản mã với cấu trúc bảng.

## 5. Quản trị dữ liệu: làm rõ quyền quyết định và trách nhiệm

Quản trị dữ liệu xác lập cách tổ chức đưa ra và thực thi các quyết định liên quan đến dữ liệu. Các quyết định đó có thể bao gồm định nghĩa, quyền truy cập, chất lượng kỳ vọng, thời hạn lưu, quyền sở hữu và cách giải quyết xung đột.

Một chính sách chỉ tồn tại trên tài liệu chưa đủ. Nó cần được chuyển thành cơ chế hoạt động: ai duyệt quyền, cột nào được che, tác vụ nào được phép ghi và điều kiện nào phải ngăn công bố dữ liệu.

### 5.1. Các vai trò thường gặp

Tên gọi và phạm vi vai trò thay đổi theo tổ chức. Những vai trò dưới đây là một cách phân biệt trách nhiệm:

- **Chủ sở hữu dữ liệu hoặc sản phẩm dữ liệu:** chịu trách nhiệm về mục đích, quyết định quan trọng và mức chấp nhận của sản phẩm trong phạm vi được giao.
- **Data steward:** hỗ trợ duy trì định nghĩa, metadata, quy tắc chất lượng và phối hợp xử lý vấn đề trong một miền dữ liệu.
- **Nhóm kỹ thuật:** hiện thực hóa và vận hành cơ chế thu thập, lưu trữ, xử lý, phân quyền và theo dõi.
- **Người dùng dữ liệu:** sử dụng theo phạm vi được phép, phản hồi bất thường và nêu rõ yêu cầu.
- **Các bộ phận chuyên trách liên quan:** đóng góp yêu cầu về bảo mật, quyền riêng tư hoặc kiểm soát nội bộ khi phạm vi dữ liệu cần đến.

Một người có thể mang nhiều vai trò. Điều cần tránh là một sản phẩm có nhiều người tham gia nhưng không ai được giao quyết định cuối cùng cho những vấn đề quan trọng.

### 5.2. Từ quy tắc đến cơ chế thực thi

| Quy tắc quản trị | Cách hiện thực hóa trong nền tảng | Bằng chứng có thể quan sát |
| --- | --- | --- |
| Chỉ một nhóm được xem dữ liệu liên hệ khách hàng | Phân quyền theo nhóm, view giới hạn cột, cơ chế che dữ liệu phù hợp | Cấu hình quyền, kiểm tra truy cập, nhật ký liên quan |
| Chỉ số phải có định nghĩa và chủ sở hữu | Metadata bắt buộc trong tài liệu hoặc catalog | Mô tả, người chịu trách nhiệm, lịch sử thay đổi |
| Bảng phục vụ phải đủ mới theo mục tiêu | Theo dõi thời điểm dữ liệu nguồn được phản ánh tại đích | Chỉ số độ mới, cảnh báo, lịch sử sự cố |
| Thay đổi làm mất tương thích phải có kế hoạch chuyển đổi | Phân tích phụ thuộc, tạo phiên bản mới, thông báo và ngừng phiên bản cũ theo lịch | Lineage, kế hoạch chuyển đổi, xác nhận của bên sử dụng |
| Dữ liệu chỉ được lưu theo thời hạn đã thống nhất | Chính sách vòng đời, tác vụ xóa hoặc lưu trữ theo thiết kế | Cấu hình lưu giữ, kết quả thực thi và kiểm tra |

Đây là các ví dụ quản trị nội bộ, không phải một bộ yêu cầu pháp lý áp dụng mặc định cho mọi tổ chức.

## 6. Vùng giao nhau: nơi cần phối hợp rõ nhất

Bốn góc nhìn không tạo thành bốn giai đoạn tách rời. Chúng giao nhau trên những hiện vật cụ thể như hợp đồng dữ liệu, mô hình, kiểm thử, lineage và quy trình xử lý sự cố.

```mermaid
flowchart TB
    A[Nhu cầu và quyết định nghiệp vụ] --> B[Định nghĩa và hợp đồng dữ liệu]
    B --> C[DE: nguồn, nền tảng, luồng dữ liệu]
    C --> D[AE: mô hình phân tích và chỉ số]
    D --> E[Người dùng và ứng dụng]
    E --> F[Phản hồi và vấn đề cần cải thiện]
    F --> A
    G[DataOps: phiên bản, kiểm tra, triển khai, quan sát, phục hồi] -.-> B
    G -.-> C
    G -.-> D
    G -.-> E
    H[Quản trị: chủ sở hữu, quyền quyết định, chính sách, trách nhiệm] -.-> B
    H -.-> C
    H -.-> D
    H -.-> E
```

### 6.1. Chất lượng dữ liệu là trách nhiệm có phân công

DE có thể kiểm tra cấu trúc đầu vào và độ đầy đủ của lần nạp. AE có thể kiểm tra grain, quan hệ và chỉ số. Chủ sở hữu nghiệp vụ xác nhận những điều kiện nào được chấp nhận. DataOps đưa các kiểm tra vào luồng phát triển và vận hành; quản trị xác định ai chịu trách nhiệm khi có ngoại lệ.

Nói “chất lượng là trách nhiệm của mọi người” chỉ hữu ích khi mỗi loại vấn đề có người xử lý và người quyết định rõ ràng. Nếu khóa nguồn bị thiếu, không nên yêu cầu người làm dashboard tự đoán cách khôi phục. Nếu định nghĩa chỉ số mâu thuẫn, tăng tài nguyên tính toán cũng không giải quyết được.

### 6.2. Lineage nối tác động kỹ thuật với trách nhiệm sử dụng

Lineage mô tả dữ liệu và mô hình phụ thuộc vào đâu. DE có thể cung cấp quan hệ nguồn-đích của các tác vụ; AE bổ sung phụ thuộc giữa mô hình và chỉ số; lớp BI có thể bổ sung quan hệ đến báo cáo nếu hệ thống hỗ trợ.

Khi một bảng nguồn đổi cấu trúc, lineage giúp tìm các sản phẩm có thể bị ảnh hưởng. Metadata về chủ sở hữu giúp biết cần phối hợp với ai. Hai loại thông tin bổ sung cho nhau: biết bảng nào bị ảnh hưởng chưa đủ nếu không biết ai quyết định cách chuyển đổi.

Lineage thu được từ công cụ có thể không bao phủ mọi tệp xuất thủ công hoặc bảng được sao chép ngoài quy trình. Cần hiểu phạm vi bao phủ trước khi dùng nó để kết luận rằng một thay đổi không ảnh hưởng đến người dùng nào.

### 6.3. Bảo mật cần được đưa vào thiết kế mô hình

Quyền của bảng nguồn không tự động trở thành quyền phù hợp cho mọi bảng dẫn xuất. Một mô hình tổng hợp có thể bỏ thông tin định danh; một bảng chi tiết có thể cần hạn chế thêm. Cả DE và AE cần hiểu phạm vi dữ liệu được phép giữ và cung cấp, còn cơ chế quản trị xác định quy tắc cùng thẩm quyền quyết định.

DataOps giúp kiểm tra và triển khai cấu hình quyền một cách có kiểm soát. Không nên chờ đến lúc phát hành dashboard mới phát hiện mô hình đã sao chép dữ liệu nhạy cảm vào nhiều bảng không có người quản lý.

## 7. Một ma trận phân công tham khảo

Bảng sau là ví dụ phân công cho một nhóm có DE, AE, chủ sở hữu nghiệp vụ và người phụ trách kiểm soát truy cập. Đây không phải tiêu chuẩn chức danh. Những thực hành DataOps được thực hiện xuyên suốt các hàng, thay vì chỉ thuộc một cột riêng.

| Hoạt động | Người thực hiện chính trong ví dụ | Người quyết định hoặc chấp nhận kết quả | Bên cần phối hợp |
| --- | --- | --- | --- |
| Xác định mục đích và công thức chỉ số | AE cùng người dùng nghiệp vụ | Chủ sở hữu nghiệp vụ | DE xác nhận khả năng của nguồn |
| Thiết kế và vận hành thu thập | DE | Chủ sở hữu kỹ thuật của luồng | Nhóm nguồn, AE |
| Xây mô hình nghiệp vụ | AE | Chủ sở hữu sản phẩm dữ liệu được giao | DE, người dùng |
| Xác định chính sách truy cập | Người phụ trách quản trị cùng chủ sở hữu | Vai trò có thẩm quyền theo chính sách nội bộ | Bảo mật, DE, AE |
| Hiện thực hóa và kiểm tra quyền | DE hoặc nhóm nền tảng | Chủ sở hữu kiểm soát được giao | Quản trị, AE |
| Triển khai thay đổi mô hình | AE và cơ chế triển khai của nhóm | Người chịu trách nhiệm phát hành được giao | DE, bên sử dụng bị ảnh hưởng |
| Xử lý gián đoạn đầu vào | DE và nhóm nguồn | Người điều phối sự cố được giao | AE, chủ sở hữu, người dùng |
| Xử lý tranh chấp định nghĩa chỉ số | AE tập hợp bằng chứng và phương án | Chủ sở hữu nghiệp vụ | Steward, DE, người dùng |

Nếu sử dụng RACI, cần thống nhất ý nghĩa từng ký hiệu trong nhóm. Một nguyên tắc hữu ích là mỗi quyết định có một đầu mối chịu trách nhiệm cuối cùng được chỉ định rõ, trong khi nhiều người có thể tham gia thực hiện và tư vấn. Không nên dùng ma trận để hợp thức hóa việc đẩy vấn đề qua lại giữa các nhóm.

## 8. Ví dụ xuyên suốt: xây chỉ số giá trị đơn hàng theo ngày

Ví dụ dưới đây dùng dữ liệu giả định, với đơn vị tiền là VND. Nhóm bán hàng muốn theo dõi tổng giá trị đơn đang có trạng thái `PAID`, quy về ngày tạo đơn tại múi giờ nghiệp vụ `Asia/Ho_Chi_Minh`.

Định nghĩa đề xuất gồm:

- Một đơn hàng được nhận diện bằng `order_id`.
- Chọn trạng thái có phiên bản nguồn mới nhất của mỗi đơn.
- Chỉ tính đơn hiện đang `PAID`; đơn đã chuyển sang `CANCELLED` bị loại.
- Số tiền dùng trường tổng tiền đơn mà nguồn đã thống nhất, đơn vị VND.
- Kết quả của các ngày cũ được cập nhật lại khi trạng thái mới đến.

Chỉ số này được đặt tên là `paid_order_value_vnd`. Nó mô tả giá trị đơn theo định nghĩa trên, không được tự xem là doanh thu kế toán.

### 8.1. Phân công từ yêu cầu đến công bố

**Quản trị và chủ sở hữu nghiệp vụ** thống nhất tên, định nghĩa, đơn vị, người chịu trách nhiệm và những nhóm được xem dữ liệu chi tiết. Nếu một nhóm muốn giữ nguyên kết quả đã chốt còn nhóm khác muốn phản ánh trạng thái hiện tại, phải làm rõ hai nhu cầu đó trước khi dùng chung một tên chỉ số.

**DE** xác nhận nguồn có khóa và phiên bản đáng tin cậy, xây luồng nạp thay đổi, giữ khả năng chạy lại và công bố trạng thái dữ liệu đã thu thập. Nếu nguồn không cung cấp đủ thông tin để xác định phiên bản mới nhất, cần nêu giới hạn thay vì yêu cầu AE suy đoán từ thời điểm nhận.

**AE** xây bảng đơn hiện hành và bảng tổng hợp ngày, kiểm tra khóa cùng quy tắc tính, tài liệu hóa grain và minh họa các tình huống. Phép chọn phiên bản phải diễn ra trước khi lọc trạng thái `PAID`, nếu không một trạng thái đã thanh toán cũ có thể được giữ lại sau khi đơn bị hủy.

**DataOps** đưa mã, hợp đồng và tài liệu vào quy trình thay đổi; chạy kiểm tra trước triển khai; theo dõi độ mới và kết quả vận hành; chuẩn bị cách chạy lại phần dữ liệu bị tác động.

### 8.2. Bộ dữ liệu nhỏ để thống nhất ý nghĩa

| order_id | source_version | Ngày tạo | Trạng thái | Giá trị VND | Ngày nhận thay đổi |
| --- | --- | --- | --- | --- | --- |
| A01 | 1 | 2026-06-10 | PAID | 800.000 | 2026-06-10 |
| A02 | 1 | 2026-06-10 | PAID | 500.000 | 2026-06-10 |
| A02 | 2 | 2026-06-10 | CANCELLED | 500.000 | 2026-06-11 |
| A03 | 1 | 2026-06-10 | PAID | 300.000 | 2026-06-11 |

Sau khi nhận đủ dữ liệu:

- A01 được tính 800.000 VND.
- A02 bị loại vì phiên bản mới nhất là `CANCELLED`.
- A03 được tính 300.000 VND dù đến vào ngày hôm sau.
- Tổng của ngày 10/06 là `800.000 + 300.000 = 1.100.000 VND`.

Bộ dữ liệu này có thể trở thành một ví dụ kiểm tra nghiệp vụ. Tuy vậy, một ví dụ đúng chưa chứng minh toàn bộ pipeline đúng; cần bổ sung các trường hợp phù hợp với nguồn như trùng lặp, thiếu khóa, cùng phiên bản nhưng mâu thuẫn và lỗi kết nối.

### 8.3. Hợp đồng dữ liệu giúp các bên phối hợp

Đoạn YAML dưới đây chỉ là mẫu mô tả khái niệm, không phải cấu hình chuẩn của dbt hoặc một bộ kiểm tra có thể chạy ngay:

```yaml
name: daily_paid_orders
owner_role: sales_data_product_owner
grain: one_row_per_order_business_date
business_timezone: Asia/Ho_Chi_Minh
columns:
  - name: order_business_date
    meaning: ngay_tao_don_theo_mui_gio_nghiep_vu
  - name: paid_order_value_vnd
    unit: VND
    definition: tong_gia_tri_cac_don_co_phien_ban_moi_nhat_la_PAID
quality_rules:
  - unique_order_business_date
  - not_null_order_business_date
  - reconcile_with_accepted_business_examples
late_changes:
  behavior: recompute_affected_business_dates
access:
  audience: authorized_sales_analytics_users
```

Hợp đồng giúp biến thỏa thuận thành nội dung có thể xem xét và chuyển thành kiểm tra. Nó không tự thực thi: nhóm vẫn phải ánh xạ từng quy tắc vào mã, cấu hình quyền, giám sát hoặc quy trình phù hợp.

## 9. Khi thay đổi schema: bốn góc nhìn cùng tham gia

Giả sử nguồn dự định thay `amount_vnd` bằng `amount_minor_units` và bổ sung `currency`. Nếu chỉ đổi tên cột trong truy vấn mà không xem lại đơn vị, nền tảng có thể cung cấp chỉ số sai dù không còn lỗi cú pháp.

Một quy trình phối hợp có thể gồm:

1. **Nhận thông tin và phân tích phạm vi.** DE kiểm tra hợp đồng nguồn, thời điểm chuyển và dữ liệu lịch sử. Lineage cùng catalog hỗ trợ tìm mô hình và báo cáo phụ thuộc.
2. **Làm rõ ngữ nghĩa.** AE cùng chủ sở hữu xác định đơn vị của trường mới, cách xử lý nhiều loại tiền và cách thể hiện chỉ số. Không cộng trực tiếp những giá trị có đơn vị không tương thích.
3. **Chọn cách chuyển đổi.** Có thể giữ giao diện cũ trong giai đoạn chuyển tiếp hoặc tạo phiên bản đầu ra mới. Nếu thêm quy đổi tiền tệ, phải định nghĩa tỷ giá, thời điểm áp dụng và dữ liệu tham chiếu thay vì tự suy đoán.
4. **Kiểm tra và triển khai.** DataOps hỗ trợ kiểm tra dữ liệu đại diện, so sánh kết quả, triển khai theo kế hoạch và chuẩn bị khôi phục.
5. **Cập nhật trách nhiệm và thông tin sử dụng.** Chủ sở hữu chấp nhận định nghĩa mới, tài liệu và thông báo được cập nhật, các bên sử dụng chuyển đổi theo lịch đã thống nhất.
6. **Theo dõi sau chuyển đổi.** Kiểm tra dữ liệu mới, dữ liệu lịch sử, người dùng còn phụ thuộc phiên bản cũ và những bất thường xuất hiện trong vận hành.

Nếu một thay đổi ảnh hưởng cả cấu trúc lẫn ý nghĩa, việc kiểm tra có tồn tại cột hay không chỉ bao phủ phần nhỏ của rủi ro.

## 10. Khi xảy ra sự cố: phân biệt khôi phục kỹ thuật với sửa kết quả

Giả sử dashboard buổi sáng giảm mạnh vì luồng nạp chỉ nhận được một phần dữ liệu. Cách xử lý cần dựa vào bằng chứng, không mặc định rằng số liệu thấp là lỗi công thức.

Một trình tự có thể áp dụng:

1. **Xác nhận phạm vi và trạng thái công bố.** Bảng nào thiếu, khoảng thời gian nào bị ảnh hưởng, kết quả đã đến người dùng chưa? Nếu cần, gắn trạng thái chưa hoàn tất hoặc tạm dừng công bố theo quy tắc đã thống nhất.
2. **Tìm nguyên nhân và khôi phục luồng.** DE phối hợp với nguồn để kiểm tra dữ liệu được giao, checkpoint, lỗi kết nối và lần ghi cuối đã hoàn tất.
3. **Đánh giá ảnh hưởng đến mô hình.** AE xác định các bảng và chỉ số phụ thuộc, bảo đảm chạy lại không tạo trùng hoặc giữ lại kết quả thiếu.
4. **Chạy lại và đối soát.** DataOps hỗ trợ thực hiện theo quy trình, kiểm tra đầu vào lẫn đầu ra, lưu thông tin lần chạy và xác nhận trạng thái công bố.
5. **Thông báo và quyết định ngoại lệ.** Chủ sở hữu cùng đầu mối sự cố xác định thông tin cần cung cấp cho người dùng, mức chấp nhận tạm thời và điều kiện kết thúc sự cố.
6. **Cải thiện sau sự cố.** Bổ sung kiểm tra độ đầy đủ hoặc cảnh báo nếu đó là khoảng trống, thay vì chỉ ghi nhận rằng tác vụ đã chạy lại thành công.

Khôi phục kết nối chỉ giải quyết nguyên nhân kỹ thuật. Sự cố dữ liệu chỉ được coi là đã xử lý trong phạm vi cam kết khi kết quả bị ảnh hưởng đã được sửa hoặc giới hạn còn lại đã được làm rõ cho người chịu trách nhiệm và người dùng liên quan.

## 11. Vị trí của công cụ trong mô hình phối hợp

| Nhóm công cụ hoặc năng lực | Đóng góp thường gặp | Điều vẫn cần con người và quy trình quyết định |
| --- | --- | --- |
| Bộ máy tính toán như Spark | Biến đổi và tính toán trên dữ liệu theo các chế độ được hỗ trợ | Quy tắc nghiệp vụ, chính sách sử dụng, phạm vi chạy lại |
| Công cụ mô hình hóa như dbt | Tổ chức mô hình, phụ thuộc, kiểm thử và tài liệu | Định nghĩa chỉ số, trách nhiệm và mức chấp nhận |
| Công cụ điều phối | Quản lý lịch, phụ thuộc, lần chạy và thử lại | Điều kiện dữ liệu đủ, thứ tự công bố, cách xử lý ngoại lệ |
| Kho dữ liệu và nền tảng lakehouse | Lưu trữ, xử lý và cung cấp theo khả năng của nền tảng | Kiến trúc, tổ chức dữ liệu, mô hình quyền và mục tiêu sử dụng |
| Catalog và công cụ lineage | Tìm kiếm metadata, theo dõi quan hệ dữ liệu | Chất lượng metadata, chủ sở hữu và quyết định xử lý tác động |
| Hệ thống CI/CD và giám sát | Tự động hóa kiểm tra, triển khai và quan sát | Kiểm tra nào có ý nghĩa, khi nào ngăn phát hành, ai phản ứng |

Một công cụ có thể phục vụ nhiều góc nhìn. Ví dụ, tài liệu mô hình hỗ trợ AE và quản trị; kiểm thử hỗ trợ AE và DataOps; metadata của tác vụ hỗ trợ DE, lineage và điều tra sự cố. Việc mua hoặc cài công cụ chưa có nghĩa là năng lực tổ chức tương ứng đã được hình thành.

## 12. Đánh giá mức phối hợp bằng kết quả quan sát được

Có thể dùng các câu hỏi sau để xem một sản phẩm dữ liệu đã được phối hợp đủ rõ chưa:

- Người dùng có tìm được định nghĩa, grain, đơn vị và chủ sở hữu không?
- Nhóm có biết dữ liệu đã mới đến đâu và khi nào bị coi là chậm không?
- Khi đổi một cột, có tìm được những mô hình và người dùng bị ảnh hưởng không?
- Một lần chạy lại có tạo trùng dữ liệu hoặc làm thay đổi ngoài phạm vi dự kiến không?
- Quyền truy cập thực tế có phản ánh chính sách đã được thống nhất không?
- Khi phát hiện kết quả sai, có phân biệt được lỗi nguồn, lỗi mô hình và tranh chấp định nghĩa không?
- Sau sửa mã, có cách tìm và sửa dữ liệu đã công bố sai không?

Các chỉ số vận hành như độ mới, thời gian phục hồi và tỷ lệ phát hành gây sự cố có thể hỗ trợ đánh giá. Chúng cần được định nghĩa với phạm vi đo rõ ràng và kết hợp với phản hồi người dùng; số lượng pipeline hay số lượng kiểm thử đơn thuần không chứng minh sản phẩm có giá trị.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu phù hợp hơn |
| --- | --- |
| DE chỉ chuyển dữ liệu, AE mới chịu trách nhiệm dữ liệu đúng | DE và AE kiểm soát những lớp khác nhau; chất lượng cần trách nhiệm cụ thể ở từng ranh giới |
| DataOps là tên khác của công cụ điều phối | Điều phối là một năng lực; DataOps bao gồm cả cách thay đổi, kiểm tra, quan sát và phản hồi |
| Có dbt là đã có Analytics Engineering | Công cụ hỗ trợ, còn mô hình, định nghĩa, kiểm thử và phối hợp vẫn cần được thiết kế |
| Quản trị chỉ cần khi tổ chức rất lớn | Ngay một nhóm nhỏ cũng cần biết ai sở hữu, ai được truy cập và ai quyết định định nghĩa |
| Quản trị là yêu cầu mọi thay đổi phải qua một cuộc họp | Có thể tự động hóa và ủy quyền các thay đổi thông thường theo quy tắc rõ ràng |
| AE có thể tự chốt chỉ số vì là người viết SQL | Thẩm quyền nghiệp vụ cần được phân công; người hiện thực hóa không tự có quyền quyết định mọi định nghĩa |
| Pipeline chạy xanh nghĩa là người dùng có thể tin dữ liệu | Cần biết độ đầy đủ, độ mới, ý nghĩa, phạm vi và tình trạng công bố |

## 14. Bài tập tự đánh giá

Một nhóm có một DE và một AE xây báo cáo đơn hàng. Không có phòng quản trị riêng. Một dashboard dùng ngày tạo đơn, dashboard khác dùng ngày thanh toán nhưng cả hai đều đặt tên “giá trị đơn hằng ngày”. Nguồn chuẩn bị đổi schema và nhóm chưa có cách biết những báo cáo nào phụ thuộc vào bảng bị đổi.

Hãy trả lời:

1. Những vấn đề nào thuộc định nghĩa và quyền quyết định? Những vấn đề nào cần giải pháp kỹ thuật?
2. Nhóm nhỏ này cần giao những trách nhiệm quản trị tối thiểu nào?
3. DE và AE nên tạo những hiện vật nào trước khi đổi schema?
4. Những thực hành DataOps nào giúp giảm khả năng phát hành thay đổi gây lỗi?
5. Nếu báo cáo đã sai ba ngày, vì sao sửa truy vấn chưa đủ?

**Gợi ý tự đối chiếu:**

- Tên chỉ số trùng nhưng khác ý nghĩa cần được chủ sở hữu nghiệp vụ cùng AE làm rõ, có thể tách thành hai chỉ số với tên và định nghĩa riêng. Vấn đề này không được giải quyết chỉ bằng tăng tần suất nạp.
- Cần giao chủ sở hữu sản phẩm, đầu mối định nghĩa và chất lượng, người quyết định quyền truy cập, cùng người phản ứng khi có sự cố. Các trách nhiệm có thể do những người hiện có kiêm nhiệm trong phạm vi phù hợp.
- Trước thay đổi nên có hợp đồng nguồn và đầu ra, danh sách phụ thuộc với phạm vi bao phủ đã biết, quy tắc chuyển đổi, bộ dữ liệu kiểm tra cùng kế hoạch triển khai và chạy lại.
- Quản lý phiên bản, kiểm tra trước triển khai, triển khai có khả năng khôi phục, giám sát độ mới và đối soát sau phát hành là các thực hành DataOps liên quan.
- Sửa truy vấn không tự sửa ba ngày dữ liệu đã được vật chất hóa hoặc xuất cho người dùng. Cần xác định phạm vi, tái tính, đối soát và xử lý những đầu ra đã công bố theo trách nhiệm được giao.
