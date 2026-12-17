# Thiết kế kiến trúc tập trung, theo miền và mô hình kết hợp

Khi số nguồn và người sử dụng tăng lên, một nền tảng dữ liệu cần quyết định nhiều hơn việc chọn kho dữ liệu hay lakehouse. Tổ chức phải xác định ai hiểu ngữ nghĩa, ai xây mô hình, ai vận hành, ai quyết định thay đổi và những năng lực nào nên dùng chung.

Ba hướng tổ chức thường được xem xét là **tập trung**, **theo miền** và **kết hợp**. Chúng khác nhau chủ yếu ở cách phân bổ trách nhiệm và quyền quyết định. Chúng không tự quyết định dữ liệu phải nằm trên một hay nhiều hệ thống vật lý. Nhiều miền có thể cùng dùng một kho dữ liệu; một nhóm tập trung cũng có thể vận hành nhiều nền lưu trữ.

Trong chương kiến trúc dữ liệu, bài này giúp bạn:

- Phân biệt tổ chức trách nhiệm với vị trí triển khai công nghệ.
- So sánh lợi ích, rủi ro và điều kiện phù hợp của ba hướng kiến trúc.
- Xác định ranh giới miền cùng hợp đồng sản phẩm dữ liệu.
- Thiết kế phối hợp, quyền và ngữ nghĩa cho dữ liệu liên miền.
- Chọn một mô hình có thể vận hành và chuyển đổi theo từng bước.

## 1. Có nhiều trục quyết định độc lập

Một câu như “phân tán dữ liệu cho các miền” có thể mang nhiều ý nghĩa. Cần hỏi đang phân tán điều gì.

| Trục thiết kế | Các câu hỏi cần làm rõ |
| --- | --- |
| Quyền sở hữu nghiệp vụ | Ai chịu trách nhiệm về định nghĩa, mục đích và mức chất lượng? |
| Trách nhiệm phát triển | Nhóm nào xây thu thập, mô hình và giao diện cung cấp? |
| Trách nhiệm vận hành | Ai theo dõi, xử lý sự cố, chạy lại và hỗ trợ người dùng? |
| Quyền quyết định | Ai được đổi schema, định nghĩa, chính sách quyền hoặc mức phục vụ? |
| Hạ tầng | Dùng một nền tảng chung, nhiều môi trường hay nhiều hệ thống? |
| Quản trị | Quy tắc nào chung toàn tổ chức, quy tắc nào do miền quyết định? |
| Cung cấp dữ liệu | Người dùng đọc giao diện được công bố hay truy cập bảng nội bộ? |

Các lựa chọn có thể được kết hợp. Ví dụ, các nhóm miền sở hữu mô hình và chất lượng của sản phẩm, nhưng cùng dùng nền tảng lưu trữ, điều phối, quan sát và phân quyền do một nhóm nền tảng vận hành.

Không nên suy ra rằng có nhiều tài khoản đám mây là đã có quyền sở hữu theo miền, hoặc có một kho dữ liệu chung thì mọi quyết định đều phải tập trung.

## 2. Kiến trúc tập trung

Trong mô hình tập trung, một nhóm hoặc một đầu mối kỹ thuật chính đảm nhận phần lớn công việc tích hợp, mô hình hóa và cung cấp dữ liệu. Các bộ phận nghiệp vụ vẫn cần tham gia xác định mục đích và chấp nhận định nghĩa; tập trung kỹ thuật không làm mất trách nhiệm nghiệp vụ.

```mermaid
flowchart LR
    A[Nguồn bán hàng] --> C[Nhóm dữ liệu tập trung]
    B[Nguồn vận chuyển] --> C
    D[Nguồn khách hàng] --> C
    C --> E[Nền tảng và mô hình dùng chung]
    E --> F[Sản phẩm dữ liệu cho các nhóm sử dụng]
```

### 2.1. Điểm mạnh

- Dễ thiết lập một cách làm chung về mô hình, kiểm tra, quyền và vận hành.
- Có thể tận dụng một đội ngũ kỹ thuật chuyên sâu cho nhiều bộ phận.
- Thuận tiện để xây định danh, mô hình và dữ liệu tham chiếu dùng chung.
- Giảm nhu cầu mỗi nhóm nghiệp vụ phải có ngay đầy đủ năng lực kỹ thuật dữ liệu.
- Có thể kiểm soát chi phí và môi trường bằng một cơ chế thống nhất trong phạm vi được thiết kế.

### 2.2. Rủi ro

Khi nhu cầu tăng, nhóm tập trung có thể trở thành điểm chờ chung. Nhiều thay đổi nhỏ từ các bộ phận phải đi qua cùng một hàng đợi, trong khi người xây mô hình ở xa bối cảnh nghiệp vụ.

Nhóm tập trung cũng có thể vô tình trở thành nơi tự quyết mọi định nghĩa. Nếu hai bộ phận dùng từ “khách hàng hoạt động” với mục đích khác nhau, chọn một công thức chung mà chưa làm rõ ngữ cảnh có thể tạo ra một mô hình khó sử dụng.

Sự tập trung còn tạo phạm vi ảnh hưởng lớn nếu quyền ghi, triển khai và tài nguyên không được giới hạn. Một thay đổi ở bảng dùng chung có thể tác động nhiều sản phẩm.

### 2.3. Khi nào đáng cân nhắc?

Mô hình có thể phù hợp khi tổ chức còn ít sản phẩm, nguồn lực kỹ thuật tập trung, các nhóm nghiệp vụ chưa thể tự vận hành sản phẩm hoặc cần chuẩn hóa nền tảng ban đầu.

Tính phù hợp cần được đánh giá bằng tải nhu cầu, thời gian hoàn thành, độ phức tạp nghiệp vụ và năng lực phối hợp. Không có một ngưỡng số người hoặc số terabyte áp dụng chung cho mọi tổ chức.

### 2.4. Thiết kế để giảm điểm nghẽn

Ngay cả khi phát triển tập trung, nên:

- Giao chủ sở hữu nghiệp vụ cho từng sản phẩm.
- Có đầu mối xác nhận định nghĩa và ưu tiên theo từng phạm vi.
- Tách giao diện công bố khỏi bảng trung gian.
- Tạo mẫu mô hình, kiểm tra và tài liệu để giảm việc làm lại.
- Theo dõi thời gian chờ theo loại yêu cầu, thay vì chỉ số tác vụ đã hoàn thành.
- Cho phép những thay đổi phù hợp được thực hiện qua quy trình tự phục vụ có giới hạn.

## 3. Kiến trúc theo miền

Một miền dữ liệu là một phạm vi nghiệp vụ có ngữ nghĩa và trách nhiệm tương đối rõ, chẳng hạn bán hàng, vận chuyển hoặc quản lý khách hàng. Nhóm gắn với miền chịu trách nhiệm về các sản phẩm dữ liệu của phạm vi đó trong mô hình được giao.

Ranh giới miền cần dựa trên ý nghĩa và quyền quyết định. Nó không bắt buộc trùng nguyên vẹn với phòng ban, tên ứng dụng hay bảng nguồn. Một ứng dụng có thể chứa dữ liệu của nhiều miền; một miền có thể tích hợp dữ liệu từ nhiều ứng dụng.

```mermaid
flowchart TB
    A[Miền bán hàng: sản phẩm đơn hàng] --> D[Người dùng và sản phẩm liên miền]
    B[Miền vận chuyển: sản phẩm lô hàng] --> D
    C[Miền khách hàng: sản phẩm hồ sơ và phân loại] --> D
    E[Năng lực chung: lưu trữ, điều phối, quan sát, quyền, catalog] -.-> A
    E -.-> B
    E -.-> C
    F[Quy tắc phối hợp và quản trị chung] -.-> A
    F -.-> B
    F -.-> C
    F -.-> D
```

### 3.1. Trách nhiệm sản phẩm cần đủ rõ

Nếu một miền chỉ được giao tên bảng nhưng không có người, thời gian hoặc quyền vận hành, việc phân quyền mới tồn tại trên sơ đồ.

Với mỗi sản phẩm, cần xác định:

- Người chịu trách nhiệm về mục đích và định nghĩa.
- Nhóm xây dựng, kiểm tra và triển khai.
- Nhóm vận hành, hỗ trợ và xử lý sự cố.
- Giao diện, grain, khóa, độ mới và phạm vi lịch sử.
- Quy tắc truy cập và các thay đổi mà miền được tự quyết.
- Những phụ thuộc vào nguồn, nền tảng và sản phẩm khác.
- Cách phân bổ chi phí và nhận phản hồi từ người sử dụng.

Một người có thể kiêm nhiều vai trò trong nhóm nhỏ, nhưng trách nhiệm cần được ghi rõ.

### 3.2. Điểm mạnh

Nhóm gần bối cảnh nghiệp vụ có thể diễn giải dữ liệu và xử lý yêu cầu phù hợp hơn. Khi có năng lực đầy đủ, nhiều nhóm có thể phát triển song song mà không chờ một nhóm trung tâm thực hiện mọi thay đổi.

Quyền sở hữu rõ cũng giúp người dùng biết hỏi ai khi định nghĩa hoặc chất lượng có vấn đề. Các quyết định nhỏ trong phạm vi miền có thể được thực hiện nhanh hơn nếu đã có tiêu chuẩn chung và giới hạn tự chủ phù hợp.

### 3.3. Rủi ro

Phân quyền có thể dẫn đến các hệ thống rời rạc nếu mỗi miền tự chọn định danh, cách mô tả, bảo mật và giao diện không tương thích. Chi phí và nỗ lực vận hành có thể tăng khi nhiều nhóm cùng xây connector, cụm tính toán hoặc công cụ giống nhau.

Các nhóm có mức trưởng thành khác nhau cũng có thể cung cấp sản phẩm với chất lượng không đồng đều. Dữ liệu liên miền khó sử dụng nếu không có hợp đồng, quan hệ định danh, quy ước thời gian và đầu mối xử lý xung đột.

### 3.4. Theo miền không mặc nhiên là Data Mesh

Tổ chức dữ liệu theo miền là một quyết định về phạm vi trách nhiệm. Data Mesh là một cách tiếp cận rộng hơn thường gắn với sở hữu theo miền, dữ liệu như sản phẩm, nền tảng tự phục vụ và quản trị phối hợp giữa các bên.

Không cần dùng một nhãn kiến trúc để làm rõ trách nhiệm miền. Ngược lại, chỉ đổi tên thư mục hoặc chuyển công việc cho các bộ phận chưa đủ để có đầy đủ các năng lực của một cách tiếp cận như vậy.

## 4. Mô hình kết hợp

Mô hình kết hợp phân chia những năng lực dùng chung và những quyết định nên đặt gần nghiệp vụ. Đây có thể là cách giữ một nền tảng thống nhất trong khi trao quyền sở hữu sản phẩm cho các nhóm miền.

Một cách phân chia minh họa:

| Năng lực | Phần chung | Phần miền |
| --- | --- | --- |
| Lưu trữ và tính toán | Cung cấp môi trường, kết nối và cơ chế quản lý tài nguyên | Chọn cấu trúc sản phẩm trong phạm vi cho phép |
| Thu thập | Connector dùng lại, mẫu triển khai, quản lý thông tin xác thực | Xác nhận ngữ nghĩa nguồn, yêu cầu bao phủ và độ mới |
| Biến đổi | Công cụ, quy ước mã, quy trình triển khai | Grain, quy tắc chuẩn hóa và mô hình nghiệp vụ |
| Chất lượng | Thư viện kiểm tra, quan sát, cách cảnh báo | Quy tắc có ý nghĩa và xử lý ngoại lệ nghiệp vụ |
| Metadata và lineage | Catalog, cơ chế thu thập và tìm kiếm | Mô tả, chủ sở hữu, định nghĩa, giới hạn sử dụng |
| Quyền | Cơ chế thực thi và nguyên tắc chung | Xác định nhóm cần dùng và phạm vi được phép theo thẩm quyền |
| Chi phí | Theo dõi, phân bổ, giới hạn nền tảng | Quản lý lịch chạy và hiệu quả sử dụng của sản phẩm |

Đây là một phương án, không phải phân công bắt buộc. Một nguồn đặc biệt có thể do nhóm trung tâm thu thập; một miền có tải chuyên biệt có thể vận hành bộ máy tính toán riêng. Các ngoại lệ cần có mục đích và người chịu trách nhiệm.

### 4.1. Nền tảng chung phải có giao diện sử dụng

Nếu nhóm miền phải gửi yêu cầu thủ công cho mọi thay đổi, nền tảng chung vẫn có thể là điểm nghẽn. Năng lực tự phục vụ có thể gồm mẫu dự án, môi trường, cách cấp quyền, triển khai, kiểm tra và quan sát qua giao diện được xác định.

Tự phục vụ không có nghĩa là mọi người có quyền quản trị toàn hệ thống. Nó cần giới hạn, mặc định phù hợp và khả năng truy vết. Những thao tác thông thường có thể được thực hiện nhanh theo quy tắc, còn ngoại lệ có đường xử lý rõ ràng.

### 4.2. Tránh trách nhiệm bị bỏ trống

Một lỗi phổ biến là nhóm nền tảng cho rằng miền chịu trách nhiệm vận hành, còn miền cho rằng hệ thống được quản lý chung nên nền tảng phải xử lý mọi lỗi.

Cần phân biệt:

- Lỗi năng lực nền tảng, như môi trường không khả dụng.
- Lỗi pipeline hoặc cấu hình của sản phẩm.
- Lỗi dữ liệu nguồn.
- Mâu thuẫn định nghĩa hoặc mức chấp nhận nghiệp vụ.

Mỗi loại cần đầu mối tiếp nhận và cơ chế chuyển cấp. Có thể phối hợp nhiều nhóm nhưng phải có người điều phối và điều kiện kết thúc rõ.

## 5. So sánh theo các tiêu chí thiết kế

| Tiêu chí | Tập trung | Theo miền | Kết hợp |
| --- | --- | --- | --- |
| Phát triển ban đầu | Có thể nhanh khi nhóm nhỏ và phạm vi rõ | Cần giao trách nhiệm cùng năng lực cho từng miền | Cần phân định năng lực chung và phần tự chủ |
| Hiểu ngữ nghĩa | Phụ thuộc phối hợp với nghiệp vụ | Gần bối cảnh nếu nhóm miền thực sự tham gia | Miền giữ ngữ nghĩa, nền tảng hỗ trợ cách hiện thực hóa |
| Chuẩn hóa | Thuận tiện trong phạm vi nhóm chung | Cần cơ chế phối hợp để tránh rời rạc | Dùng tiêu chuẩn chung cho các ranh giới quan trọng |
| Tăng số nhu cầu | Có nguy cơ tạo hàng đợi trung tâm | Có thể phát triển song song nếu đủ năng lực | Giảm công việc lặp qua nền tảng chung |
| Vận hành | Tập trung kỹ năng, phạm vi ảnh hưởng có thể lớn | Đòi độ phủ vận hành ở các miền | Chia trách nhiệm và cơ chế chuyển cấp |
| Chi phí | Có thể dùng chung hiệu quả nhưng khó phân bổ | Có thể tăng trùng lặp nếu thiếu dùng lại | Cần đo chi phí nền tảng và sản phẩm |
| Dữ liệu liên miền | Dễ tổ chức nếu mô hình chung đủ tốt | Cần hợp đồng và phối hợp rõ | Cần cả tiêu chuẩn chung lẫn chủ sở hữu sản phẩm liên miền |

Các nhận định là xu hướng có điều kiện, không phải kết quả bảo đảm của tên mô hình. Một hệ thống tập trung có tổ chức tốt có thể linh hoạt; một mô hình theo miền thiếu năng lực vẫn có thể tạo nhiều thời gian chờ.

## 6. Thiết kế ranh giới miền

Một ranh giới hữu ích thường có những đặc điểm:

- Có nhóm hiểu được ngữ nghĩa của dữ liệu.
- Có thẩm quyền hoặc đầu mối rõ để quyết định định nghĩa và thay đổi.
- Có các sản phẩm phục vụ một tập nhu cầu liên quan.
- Có thể nêu hợp đồng với các miền khác.
- Có khả năng chịu trách nhiệm về chất lượng và vận hành trong phạm vi được giao.

Không nên tạo một miền chỉ vì có một thư mục, một cơ sở dữ liệu hoặc một nhà cung cấp. Cũng không nên gom quá rộng đến mức mọi thay đổi lại phải qua một đầu mối duy nhất không hiểu hết ngữ cảnh.

### 6.1. Tránh vòng phụ thuộc khó vận hành

Nếu sản phẩm A cần B mới công bố, B lại cần A của cùng lần chạy, thiết kế có thể tạo vòng chờ. Cần xem lại ranh giới, tách dữ liệu nền hoặc dùng các mốc phiên bản rõ để xác định phụ thuộc hợp lệ.

Phụ thuộc kỹ thuật và phụ thuộc nghiệp vụ nên được ghi trong lineage và hợp đồng. Khi một miền ngừng cập nhật, cần biết sản phẩm nào còn dùng được, sản phẩm nào phải gắn trạng thái chưa hoàn tất và sản phẩm nào phải dừng công bố.

### 6.2. Phân biệt dữ liệu nội bộ với giao diện công bố

Miền cần tự do thay đổi các bảng trung gian không làm ảnh hưởng người dùng bên ngoài. Các bên khác nên dựa vào giao diện được công bố thay vì đọc trực tiếp bảng tạm vì thấy thuận tiện.

Một giao diện công bố cần có chủ sở hữu, định nghĩa, schema, điều kiện chất lượng, quyền, độ mới và cách thông báo thay đổi. Nếu một bảng nội bộ đã bị nhiều bên sử dụng, cần có kế hoạch chuyển sang giao diện ổn định thay vì tiếp tục coi các phụ thuộc đó là không tồn tại.

## 7. Quản trị chung và quyền tự chủ

Một mô hình theo miền hoặc kết hợp thường cần quy tắc chung ở những ranh giới giúp các bên làm việc với nhau. Những quyết định khác có thể để miền tự chủ trong phạm vi phù hợp.

| Nên thống nhất chung khi cần tính liên thông | Có thể giao cho miền trong giới hạn đã định |
| --- | --- |
| Định danh sản phẩm và cách tìm chủ sở hữu | Cấu trúc bảng trung gian |
| Cách biểu thị đơn vị, múi giờ, phiên bản | Cách tổ chức mã nội bộ |
| Thông tin hợp đồng bắt buộc | Quy tắc nghiệp vụ riêng do miền có thẩm quyền |
| Nguyên tắc truy cập và quản lý bí mật | Lịch chạy đáp ứng hợp đồng sản phẩm |
| Cách thông báo thay đổi không tương thích | Tối ưu mô hình và tài nguyên trong ngân sách |
| Cơ chế chuyển cấp và báo sự cố | Các kiểm tra bổ sung của miền |

Quản trị phối hợp không nhất thiết yêu cầu một cuộc họp cho mọi thay đổi. Có thể đưa nhiều quy tắc vào mẫu, kiểm tra tự động, cấu hình quyền và quy trình triển khai. Những quyết định cần thương lượng, như định nghĩa dùng chung hoặc ngoại lệ, vẫn cần thẩm quyền rõ.

### 7.1. Định danh chung không chỉ là cùng tên cột

Hai miền cùng có cột `customer_id` chưa chứng minh giá trị tham chiếu cùng một tập khách hàng. Cần biết phạm vi duy nhất, cách gộp hoặc tách định danh, quan hệ ánh xạ và lịch sử có hiệu lực.

Các mã cửa hàng, sản phẩm và đơn vị tiền cũng cần được xử lý tương tự. Nếu không có ánh xạ đáng tin cậy, phép nối có thể thiếu hoặc nhân bản kết quả dù kiểu dữ liệu hoàn toàn tương thích.

## 8. Ví dụ: chọn mô hình kết hợp cho doanh nghiệp bán lẻ

Tình huống sau là giả định học tập. Doanh nghiệp có ba phạm vi:

- **Bán hàng:** quản lý đơn hàng và trạng thái hủy.
- **Vận chuyển:** quản lý các lô hàng và trạng thái gửi.
- **Khách hàng:** quản lý hồ sơ cùng các thuộc tính được phép sử dụng.

Nhóm nền tảng có kinh nghiệm vận hành kho dữ liệu hoặc lakehouse, điều phối, quan sát và quyền. Các nhóm nghiệp vụ có người hiểu dữ liệu, nhưng năng lực kỹ thuật giữa các nhóm chưa đồng đều.

Một phương án kết hợp có thể là:

- Nhóm nền tảng cung cấp môi trường, kết nối, công cụ và mẫu DataOps dùng chung.
- Miền bán hàng sở hữu sản phẩm đơn hàng; miền vận chuyển sở hữu sản phẩm lô hàng.
- Miền khách hàng sở hữu giao diện khách hàng được phép công bố.
- Miền chưa đủ kỹ năng được hỗ trợ xây dựng, nhưng chủ sở hữu nghiệp vụ vẫn được xác định.
- Sản phẩm liên miền có chủ sở hữu riêng được giao, không được coi là việc không thuộc nhóm nào.

Các miền có thể cùng dùng một nền lưu trữ với schema, catalog hoặc quyền ghi được tách theo thiết kế. Không cần nhân bản toàn bộ công cụ chỉ để thể hiện quyền sở hữu riêng.

### 8.1. Sản phẩm liên miền: mức bao phủ gửi hàng

Người dùng muốn biết trong các đơn đủ điều kiện tại một thời điểm chốt, tỷ lệ bao nhiêu đơn đã có ít nhất một lô hàng được gửi hợp lệ.

Các bên thống nhất cho ví dụ:

- Một đơn được nhận diện bằng `order_id` thống nhất giữa hai miền.
- “Đủ điều kiện” nghĩa là trạng thái đơn được chọn tại thời điểm chốt thuộc tập đã được chủ sở hữu chấp nhận; đơn hủy không nằm trong mẫu số.
- Một đơn được tính vào tử số nếu có ít nhất một lô hàng đã gửi và còn hợp lệ tại cùng thời điểm chốt.
- Một đơn có nhiều lô hàng vẫn chỉ được tính một lần.
- Các sản phẩm đầu vào phải đủ cho phạm vi và thời điểm chốt đã công bố.

Tên chỉ số trong ví dụ là `dispatched_order_coverage`. Nó đo mức bao phủ gửi hàng theo quy tắc này, không đo tỷ lệ giao đủ hoặc tỷ lệ giao đúng hạn.

### 8.2. Dữ liệu nhỏ để kiểm tra grain

| Đơn | Đủ điều kiện tại mốc chốt? | Số lô gửi hợp lệ tại mốc chốt |
| --- | --- | ---: |
| O101 | Có | 2 |
| O102 | Có | 0 |
| O103 | Không, vì đã hủy | 1 |
| O104 | Có | 1 |

Có ba đơn trong mẫu số: O101, O102 và O104. Có hai đơn trong tử số: O101 và O104.

```text
Mức bao phủ = 2 / 3 × 100% ≈ 66,67%
```

Nếu nối đơn với lô hàng rồi đếm mọi dòng gửi, O101 có thể bị tính hai lần. Nếu không áp dụng điều kiện đơn, O103 có thể bị tính dù đã hủy. Lỗi này nằm ở grain và định nghĩa liên miền, không được sửa chỉ bằng thống nhất tên cột.

### 8.3. Ai chịu trách nhiệm về kết quả?

| Thành phần | Trách nhiệm trong ví dụ |
| --- | --- |
| Miền bán hàng | Cung cấp đơn và điều kiện trạng thái đúng hợp đồng |
| Miền vận chuyển | Cung cấp lô gửi, quan hệ với đơn và trạng thái hợp lệ |
| Chủ sở hữu sản phẩm liên miền | Chấp nhận định nghĩa, phạm vi và mục tiêu của chỉ số |
| Nhóm xây sản phẩm liên miền | Áp dụng grain, mốc chốt, phép kết hợp và kiểm tra |
| Nhóm nền tảng | Cung cấp năng lực chạy, quyền và quan sát theo cam kết |
| Người sử dụng | Sử dụng theo định nghĩa và phản hồi bất thường |

Nếu số liệu sai do thiếu lô hàng, miền vận chuyển cần tham gia. Nếu dữ liệu đầu vào đúng nhưng phép nối đếm trùng, nhóm xây sản phẩm liên miền xử lý. Nếu hai bên tranh luận “đã gửi” có phải “đã giao đủ” không, cần quay lại định nghĩa và chủ sở hữu quyết định.

Không nên làm cho một miền chịu trách nhiệm về mọi lỗi ở phía sau chỉ vì dữ liệu của miền đó là đầu vào.

## 9. Thiết kế hợp đồng và cách thay đổi giữa các miền

Một sản phẩm công bố cần ít nhất:

1. Tên, mã và người sở hữu.
2. Grain, khóa và phạm vi định danh.
3. Trường dữ liệu, kiểu, đơn vị, ý nghĩa và giá trị có thể rỗng.
4. Quy ước thời gian, lịch sử và thay đổi trạng thái.
5. Phạm vi bao phủ, độ mới và điều kiện dữ liệu đầy đủ.
6. Quy tắc chất lượng và hành vi khi không đạt.
7. Quyền truy cập, cách tiêu thụ và giới hạn sử dụng.
8. Cách tạo phiên bản, thông báo và ngừng hỗ trợ giao diện cũ.
9. Đầu mối sự cố và thông tin cần để điều tra.

### 9.1. Thay đổi có thể ảnh hưởng cả ý nghĩa

Giả sử miền vận chuyển đổi từ “một dòng mỗi lô hàng hiện hành” sang “một dòng mỗi sự kiện của lô hàng”. Schema có thể vẫn có `shipment_id` và `order_id`, nhưng grain đã đổi. Một bên nhận đếm dòng sẽ có kết quả sai nếu chưa chuyển đổi.

Cần xem đây là thay đổi hợp đồng, phân tích phụ thuộc và có kế hoạch chuyển phiên bản. Tương tự, đổi đơn vị, múi giờ, phạm vi định danh hoặc cách biểu thị xóa có thể làm thay đổi ý nghĩa dù truy vấn không báo lỗi.

### 9.2. Quyền truy cập phải đi qua cả bản sao và sản phẩm dẫn xuất

Một bên được dùng dữ liệu tổng hợp không mặc nhiên được xem mọi trường chi tiết từ miền nguồn. Khi kết hợp và sao chép dữ liệu, cần bảo toàn các giới hạn sử dụng phù hợp.

Dữ liệu đã sao chép sang sản phẩm liên miền cũng cần chủ sở hữu, thời hạn lưu và cơ chế quyền. Quyền ở bảng nguồn không tự động bảo vệ mọi tệp xuất hoặc bảng dẫn xuất nếu nền tảng không có cơ chế thực thi tương ứng.

## 10. Vị trí của dbt, Spark và DataOps

Các công cụ hỗ trợ cách làm, nhưng không tự tạo quyền sở hữu hoặc định nghĩa miền.

- **dbt** có thể tổ chức các mô hình, kiểm thử và tài liệu theo sản phẩm hoặc phạm vi miền trong môi trường được hỗ trợ. Việc tách dự án, kho mã hoặc mô hình cần xét phụ thuộc và cách phát hành; không mặc định mỗi miền phải có một cách triển khai riêng biệt.
- **Spark** có thể đảm nhận các biến đổi phân tán phù hợp tải. Miền dùng chung hay dùng tài nguyên riêng cần dựa trên mức cô lập, ưu tiên, chi phí và khả năng vận hành.
- **Điều phối** cần hiểu phụ thuộc giữa sản phẩm, không chỉ lịch chạy của từng nhóm. Một sản phẩm liên miền có thể phải chờ các đầu vào đạt cùng phạm vi công bố.
- **DataOps** cung cấp quản lý phiên bản, kiểm tra, triển khai, quan sát và chạy lại. Các mẫu chung giảm công việc lặp, còn kiểm tra ngữ nghĩa cần do người hiểu miền xây dựng.
- **Catalog và lineage** giúp tìm sản phẩm, chủ sở hữu và ảnh hưởng của thay đổi. Phạm vi thu thập cần được hiểu rõ, đặc biệt với các bước ngoài công cụ chung.

Một nền tảng lakehouse hoặc kho dữ liệu dùng chung có thể hỗ trợ nhiều cách tổ chức. Quyết định công nghệ cần xem xét quyền, tài nguyên, thay đổi và trách nhiệm ở cùng mức chi tiết với sơ đồ miền.

## 11. Chọn mô hình bằng bằng chứng

Có thể tổ chức đánh giá theo các câu hỏi:

| Yếu tố | Câu hỏi đánh giá |
| --- | --- |
| Nhu cầu | Hàng đợi trung tâm có thật sự gây chậm và chậm ở bước nào? |
| Ngữ nghĩa | Có những phạm vi nghiệp vụ cần quyết định độc lập không? |
| Năng lực | Các miền có người, kỹ năng và thời gian để chịu trách nhiệm không? |
| Nền tảng | Những năng lực dùng lại nào đã có hoặc cần xây? |
| Liên thông | Định danh, thời gian, hợp đồng và dữ liệu tham chiếu đã đủ rõ chưa? |
| Vận hành | Ai xử lý sự cố và hỗ trợ ngoài giờ theo nhu cầu? |
| Quản trị | Quyền quyết định chung và quyền miền đã được phân biệt chưa? |
| Chi phí | Chi phí trùng lặp, vận hành và phối hợp được tính thế nào? |

Không nên chuyển đổi chỉ vì một mô hình đang được quan tâm. Cần xác định vấn đề cần giải quyết, kết quả mong đợi và điều kiện để chứng minh phương án mới tốt hơn trong phạm vi đã chọn.

Độ lớn dữ liệu không tự quyết định mô hình tổ chức. Một tập dữ liệu rất lớn có thể được một nhóm tập trung quản lý tốt; một tổ chức có dữ liệu nhỏ nhưng nhiều miền chuyên biệt vẫn có thể cần phân quyền rõ.

## 12. Lộ trình chuyển đổi từng bước

Một lộ trình từ tập trung sang kết hợp có thể gồm:

1. **Làm rõ hiện trạng.** Liệt kê sản phẩm, người dùng, phụ thuộc, chủ sở hữu đang có và những điểm chờ thực tế.
2. **Chọn phạm vi thí điểm.** Chọn miền có nhu cầu rõ, đầu mối nghiệp vụ và năng lực tham gia; tránh chuyển toàn bộ cùng lúc.
3. **Xác lập quyền quyết định.** Ghi ai sở hữu định nghĩa, ai triển khai, ai vận hành và phần nào do nền tảng cung cấp.
4. **Công bố một sản phẩm có hợp đồng.** Tách giao diện ổn định khỏi bảng nội bộ, bổ sung tài liệu và kiểm tra.
5. **Cung cấp năng lực chung.** Mẫu phát triển, triển khai, quyền, catalog, quan sát và hỗ trợ cần đủ dùng cho phạm vi thí điểm.
6. **Kiểm tra tình huống thực tế.** Thử đổi schema, dữ liệu đến muộn, lỗi kiểm tra, chạy lại và phối hợp liên miền.
7. **Đánh giá kết quả.** So sánh thời gian đưa thay đổi vào dùng, chất lượng, tải hỗ trợ và chi phí với mục tiêu.
8. **Mở rộng có điều kiện.** Bổ sung miền hoặc sản phẩm khi khoảng trống đã được xử lý và năng lực vận hành đủ.

Không nên bắt đầu bằng việc sao chép toàn bộ dữ liệu vào hệ thống riêng cho mỗi nhóm. Có thể thay đổi trách nhiệm, hợp đồng và quy trình trước khi cần thay đổi vị trí lưu trữ.

## 13. Kiểm tra chất lượng của thiết kế tổ chức

Các dấu hiệu cần theo dõi gồm:

- Người dùng có tìm được sản phẩm và người chịu trách nhiệm không?
- Thay đổi thông thường có phải chờ nhiều nhóm không cần thiết không?
- Sản phẩm có đạt độ mới và chất lượng đã thống nhất không?
- Khi có sự cố, thời gian bị mất ở bước xử lý hay tìm người chịu trách nhiệm?
- Có nhiều bản sao cùng nghĩa nhưng không biết bản nào được công bố chính thức không?
- Các miền có dùng lại nền tảng hay tự xây lại những năng lực tương tự?
- Sản phẩm liên miền có định nghĩa, quyền và chủ sở hữu rõ không?
- Chi phí có thể gắn với mục đích sử dụng trong phạm vi đủ để ra quyết định không?

Không nên dùng số miền hoặc số sản phẩm làm bằng chứng duy nhất về thành công. Chia thành nhiều nhóm hơn chưa chắc làm người dùng nhận kết quả tốt hơn. Cần quan sát cả khả năng sử dụng, chất lượng, thời gian thay đổi và mức vận hành.

## 14. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu phù hợp hơn |
| --- | --- |
| Tập trung nghĩa là chỉ có một hệ thống vật lý | Đây còn là cách phân bổ trách nhiệm; có thể có nhiều nền tảng |
| Theo miền nghĩa là mỗi phòng ban có kho dữ liệu riêng | Ranh giới miền dựa trên ngữ nghĩa và quyền sở hữu; hạ tầng có thể dùng chung |
| Trao bảng cho miền là đã trao quyền sở hữu | Cần người, công suất, quyền và trách nhiệm vận hành |
| Mô hình kết hợp sẽ tự cân bằng mọi thứ | Cần thiết kế ranh giới để tránh chồng chéo và khoảng trống |
| Mỗi miền tự quyết tất cả sẽ linh hoạt hơn | Thiếu hợp đồng và quy tắc chung có thể làm dữ liệu không kết hợp được |
| Dùng cùng tên cột là có thể nối | Cần cùng phạm vi định danh, thời gian và grain phù hợp |
| Sản phẩm liên miền thuộc trách nhiệm chung nên không cần chủ sở hữu | Cần đầu mối quyết định và chịu trách nhiệm cụ thể |
| Chọn dbt hoặc lakehouse quyết định mô hình tổ chức | Công cụ có thể phục vụ nhiều cách phân quyền và vận hành |

## 15. Bài tập vận dụng

Một doanh nghiệp có nhóm dữ liệu trung tâm sáu người. Bốn bộ phận gửi mọi yêu cầu qua nhóm này và thường chờ lâu để thay đổi chỉ số. Hai bộ phận có người hiểu nghiệp vụ và viết được mô hình SQL; hai bộ phận còn lại chưa có năng lực vận hành. Tất cả đang dùng một kho dữ liệu chung. Các bảng chi tiết đã bị nhiều nhóm truy cập trực tiếp mà không có hợp đồng.

Hãy đề xuất phương án cho giai đoạn tiếp theo:

1. Những trách nhiệm nào nên tiếp tục dùng chung?
2. Những trách nhiệm nào có thể giao cho hai bộ phận đã sẵn sàng?
3. Cần làm gì với hai bộ phận chưa có khả năng vận hành?
4. Làm thế nào thay giao diện công bố mà không bỏ quên các bên đang đọc bảng nội bộ?
5. Một chỉ số dùng dữ liệu từ hai miền cần những thỏa thuận nào?
6. Dùng bằng chứng nào để quyết định có mở rộng mô hình không?

**Gợi ý tự đối chiếu:** một phương án có thể giữ nền tảng, quyền, quan sát và mẫu DataOps dùng chung; giao ngữ nghĩa, mô hình và chất lượng sản phẩm cho các miền đã được hỗ trợ đủ. Miền chưa sẵn sàng vẫn cần chủ sở hữu nghiệp vụ và kế hoạch tăng năng lực, thay vì nhận trách nhiệm kỹ thuật mà không có nguồn lực. Phải kiểm kê phụ thuộc, công bố hợp đồng, chuyển người dùng sang giao diện ổn định và có kế hoạch ngừng cách truy cập cũ. Chỉ số liên miền cần định danh, grain, thời gian chốt, mức đầy đủ, quyền, định nghĩa và chủ sở hữu. Quyết định mở rộng nên dựa trên thời gian thay đổi, chất lượng, khả năng xử lý sự cố, mức dùng lại và chi phí trong thực tế.
