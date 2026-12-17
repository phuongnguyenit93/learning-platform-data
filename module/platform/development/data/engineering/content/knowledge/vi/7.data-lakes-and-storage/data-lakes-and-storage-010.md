# Kiểm soát quyền, danh mục và khả năng tìm kiếm dữ liệu trong lake

Một data lake không chỉ cần lưu được dữ liệu. Người dùng phải tìm được tập phù hợp, hiểu ý nghĩa, biết nó đã được cập nhật đến đâu và truy cập trong phạm vi được phép. Nếu thiếu những khả năng này, họ có thể tạo bản sao riêng, dùng sai bảng nguồn hoặc không biết hỏi ai khi số liệu có vấn đề.

Ba năng lực cần được thiết kế cùng nhau là **kiểm soát quyền, danh mục dữ liệu và tìm kiếm**. Quyền quyết định ai được làm gì; danh mục tổ chức thông tin để hiểu và quản lý dataset; tìm kiếm giúp người dùng đến được sản phẩm phù hợp trong phạm vi được phép thấy.

Trong chương data lake và lưu trữ của mô-đun kỹ thuật dữ liệu, bài này giúp bạn:

- Phân biệt quyền xem metadata, đọc dữ liệu, ghi và quản trị.
- Thiết kế các điểm thực thi quyền từ object storage đến SQL và bản xuất.
- Xây danh mục có định danh, chủ sở hữu, hợp đồng và trạng thái hữu ích.
- Tổ chức tìm kiếm theo ngữ nghĩa nghiệp vụ và điều kiện sử dụng.
- Kết nối danh mục với quy trình cấp, xem lại và thu hồi quyền.
- Kiểm tra cả đường sử dụng hợp lệ lẫn những đường có thể bỏ qua kiểm soát.

Các mô hình quyền và cấu hình trong bài là minh họa khái niệm, không phải lệnh áp dụng cho một tài khoản thực tế. Cơ chế cụ thể phải phù hợp dịch vụ lưu trữ, catalog và bộ máy đang dùng.

## 1. Ba câu hỏi gắn với cùng một dataset

Khi tìm một tập đơn hàng, người dùng cần trả lời:

| Góc nhìn | Câu hỏi |
| --- | --- |
| Tìm kiếm | Có dataset nào trả lời nhu cầu của tôi không? |
| Hiểu và đánh giá | Grain, định nghĩa, độ mới, lịch sử và giới hạn của dataset là gì? |
| Truy cập | Tôi được xem gì, sử dụng qua giao diện nào và với mục đích nào? |

Tìm thấy một tài sản không tự có nghĩa được đọc mọi cột. Có quyền đọc một prefix cũng không tự bảo đảm hiểu đúng dữ liệu bên trong. Một catalog có nhiều bảng không tự chứng minh bảng đó đang dùng được.

Cần thiết kế trải nghiệm xuyên suốt:

```mermaid
flowchart LR
    A[Tìm theo câu hỏi hoặc thuật ngữ] --> B[Xem metadata được phép]
    B --> C[Đánh giá sản phẩm và phạm vi]
    C --> D[Nhận hoặc yêu cầu quyền theo chính sách]
    D --> E[Truy cập qua giao diện được kiểm soát]
    E --> F[Quan sát, phản hồi, xem lại và thu hồi]
    G[Định danh, chủ sở hữu, hợp đồng, lineage, chính sách] -.-> B
    G -.-> D
    G -.-> E
    G -.-> F
```

## 2. Phân biệt các đối tượng danh mục

Trong nền tảng có thể cùng tồn tại:

| Thành phần | Vai trò chính |
| --- | --- |
| Catalog hoặc metastore phục vụ thực thi | Ánh xạ tên bảng, schema, vị trí và metadata cần cho bộ máy theo khả năng của nó |
| Catalog khám phá và quản trị | Giúp tìm, hiểu, gắn chủ sở hữu, thuật ngữ, chất lượng, quyền và lineage |
| Metadata của định dạng bảng | Quản lý phiên bản, tập tệp và cấu trúc bảng theo cơ chế tương ứng |
| Từ điển dữ liệu | Mô tả bảng, trường, grain, đơn vị và quy tắc |
| Business glossary | Thống nhất khái niệm và chỉ số trong ngữ cảnh nghiệp vụ |

Một sản phẩm phần mềm có thể thực hiện nhiều vai trò. Ngược lại, tổ chức có thể tích hợp nhiều hệ thống. Cần biết nơi nào có thẩm quyền cho từng loại metadata và cách tránh các định nghĩa mâu thuẫn.

Một công cụ dò tệp có thể tìm được tên trường và kiểu dự đoán. Nó không tự biết “đơn PAID” được xác định tại mốc nào hoặc ai có quyền chấp nhận công thức.

### 2.1. Định danh tài sản ổn định

Nên có một định danh dataset hoặc sản phẩm ổn định để liên kết:

```text
Dataset logic
    -> mô tả và chủ sở hữu
    -> hợp đồng cùng phiên bản
    -> giao diện SQL hoặc bảng
    -> vị trí vật lý theo môi trường
    -> chính sách, kiểm tra và lineage
```

Không dùng riêng một chuỗi đường dẫn làm mọi loại định danh. Vị trí có thể đổi, một dataset có thể có nhiều môi trường và các bản sao cần được phân biệt với giao diện chính thức.

## 3. Xác thực, phân quyền và trách nhiệm

**Xác thực** trả lời chủ thể là ai hoặc tác vụ đang chạy dưới danh tính nào. **Phân quyền** quyết định danh tính đó được thực hiện hành động nào trên tài nguyên trong điều kiện cụ thể.

Cần phân biệt danh tính người dùng với danh tính thực thi của dịch vụ. Một truy vấn gửi bởi người dùng có thể chạy qua một dịch vụ; phải biết chính sách được đánh giá theo người dùng, vai trò thực thi hay cơ chế chuyển tiếp danh tính nào.

Nếu mọi người cùng dùng một tài khoản quá rộng, hệ thống khó giới hạn phạm vi và khó biết ai đã đọc hoặc thay đổi dữ liệu. Cần thiết kế danh tính, nhóm và tài khoản dịch vụ phù hợp mục đích.

### 3.1. Các hành động khác nhau

| Hành động | Ví dụ quyền cần xét |
| --- | --- |
| Khám phá | Tìm tên dataset hoặc thấy mô tả tóm tắt |
| Xem metadata | Đọc schema, vị trí, lineage hoặc thống kê được phép |
| Đọc dữ liệu | Truy vấn dòng, cột hoặc tải tệp |
| Ghi dữ liệu | Thêm, sửa, xóa hoặc công bố phiên bản |
| Quản lý metadata | Sửa mô tả, vị trí, schema hoặc nhãn |
| Quản trị chính sách | Cấp quyền, đổi vai trò, thay quy tắc |
| Quản lý hạ tầng | Tạo tài nguyên, cấu hình bảo vệ, khóa và tích hợp |

Không gộp tất cả vào một quyền “dùng lake”. Đặc biệt, quyền sửa nhãn có thể ảnh hưởng chính sách nếu quyền được cấp dựa trên nhãn; nó không chỉ là một thao tác tài liệu.

## 4. Thiết kế điểm thực thi quyền trên toàn đường đi

Dữ liệu có thể được tiếp cận qua nhiều đường:

```text
Object storage hoặc hệ thống tệp
Catalog và API metadata
Bộ máy SQL
Spark hoặc notebook
Dashboard và lớp ngữ nghĩa
Tệp xuất, bộ nhớ đệm, bản sao và môi trường phát triển
```

Chính sách cần được thực thi ở các điểm phù hợp, không chỉ trên màn hình tìm kiếm. Nếu một người bị chặn ở bảng SQL nhưng vẫn có thông tin truy cập object gốc, họ có thể đọc qua một đường khác tùy cấu hình.

Ví dụ, tài liệu AWS Lake Formation phân biệt kiểm soát qua dịch vụ tích hợp và quyền trực tiếp tới vị trí S3; quyền IAM hoặc chính sách S3 có thể tạo đường đọc trực tiếp cần được quản lý. Xem [Underlying data access control](https://docs.aws.amazon.com/lake-formation/latest/dg/access-control-underlying-data.html).

Đây là minh họa cho một nguyên tắc rộng: phải kiểm tra từng đường đọc trong kiến trúc thực tế. Không suy rằng một catalog quản lý quyền thì mọi công cụ ngoài tích hợp đó tự động chịu cùng chính sách.

### 4.1. Mã hóa không thay thế phân quyền

Mã hóa bảo vệ dữ liệu theo cơ chế được thiết kế, nhưng người có cả quyền đọc và quyền giải mã phù hợp vẫn có thể thấy nội dung. Cần phối hợp danh tính, quyền lưu trữ, quyền bộ máy và quản lý khóa nếu hệ thống dùng cơ chế đó.

Tương tự, prefix tên `restricted/` chỉ là tên. Nó không tạo ranh giới truy cập nếu không có chính sách thực thi tương ứng.

### 4.2. Ghi và đổi vị trí cũng cần kiểm soát

Một chủ thể có quyền sửa vị trí bảng hoặc metadata có thể ảnh hưởng dữ liệu mà người đọc nhận được. Người có quyền ghi vào vùng công bố có thể làm thay đổi sản phẩm mà không đi qua quy trình biến đổi.

Cần xác định ai được tạo bảng trỏ tới vị trí nào, ai được ghi và ai được công bố. Trong các nền tảng có nhiều lớp quyền, thao tác có thể phải qua nhiều kiểm tra; không giải quyết một lỗi quyền bằng cách cấp mọi quyền rộng hơn mà chưa hiểu lớp đang từ chối.

## 5. Quyền theo vai trò và theo thuộc tính

### 5.1. Theo vai trò

Role-based access control, hay RBAC, tổ chức quyền theo những vai trò phù hợp công việc. Ví dụ:

- Tác vụ thu thập đơn.
- Tác vụ xây bảng phục vụ.
- Nhà phân tích bán hàng.
- Quản lý vùng.
- Người quản lý catalog.

Vai trò không nên chỉ là bản sao của một chức danh nếu chức danh đó có những nhu cầu dữ liệu rất khác nhau. Cũng cần tránh tạo quá nhiều vai trò gần giống mà không quản lý được vòng đời.

### 5.2. Theo thuộc tính

Attribute-based access control, hay ABAC, đánh giá thuộc tính của chủ thể, tài nguyên, thao tác và có thể cả điều kiện môi trường theo chính sách. Đây là cách định nghĩa được nêu trong [NIST SP 800-162](https://csrc.nist.gov/pubs/sp/800/162/upd2/final).

Ví dụ khái niệm:

```text
Chủ thể: nhóm phân tích bán hàng, phạm vi vùng được quản lý
Tài nguyên: sản phẩm đã công bố, miền bán hàng, mức phân loại nội bộ
Hành động: SELECT
Điều kiện: giao diện được hỗ trợ và phạm vi sử dụng đã được cấp
```

RBAC và ABAC có thể kết hợp: vai trò xác định loại thao tác, thuộc tính giới hạn dataset hoặc phạm vi.

### 5.3. Thuộc tính phải đáng tin cậy

Một chính sách dựa trên `allowed_regions` chỉ có ý nghĩa nếu thuộc tính đó được cấp và quản lý bởi nguồn có thẩm quyền. Không lấy giá trị vùng do người dùng tự gửi trong tham số giao diện rồi coi là bằng chứng quyền.

Nhãn phân loại dataset, nhóm người dùng và thuộc tính môi trường cũng cần quyền chỉnh sửa, nguồn gốc và lịch sử phù hợp. Thay nhãn có thể làm thay đổi quyền thực tế nên cần được kiểm soát như một thay đổi chính sách.

## 6. Quyền dòng, cột và mức dữ liệu

Tùy nền tảng, có thể có:

| Mức kiểm soát | Ví dụ |
| --- | --- |
| Dataset hoặc bảng | Người dùng được đọc bảng tổng hợp, không đọc raw |
| Cột | Không cung cấp trường thông tin liên hệ trong giao diện phân tích |
| Dòng | Quản lý chỉ xem dữ liệu thuộc phạm vi vùng được cấp |
| Giá trị hiển thị | Che hoặc chuyển biểu diễn một trường theo quy tắc |
| Giao diện tổng hợp | Chỉ cung cấp kết quả ở grain phù hợp thay vì mọi chi tiết |

Những cách này không tự thay thế nhau. Một phép che trên dashboard không ngăn truy vấn trực tiếp cột gốc nếu người dùng có quyền ở dưới. Một view giới hạn cột cũng cần mô hình quyền bảo vệ bảng nền và những đường truy cập khác.

### 6.1. Grain và chính sách phải nhất quán

Nếu quản lý vùng được xem tổng theo cửa hàng, phải xác định cửa hàng thuộc vùng hiện tại hay vùng có hiệu lực trong kỳ. Quyền theo tổ chức hiện tại và phân loại lịch sử là hai quyết định khác nhau.

Một sản phẩm kết hợp nhiều nguồn cần giữ giới hạn sử dụng của dữ liệu liên quan. Không nên mặc định tổng hợp hoặc nối làm mọi hạn chế mất đi. Cần đánh giá nội dung đầu ra, phạm vi và những cách người dùng có thể truy tìm chi tiết.

### 6.2. Không chỉ kiểm tra giao diện nhìn thấy

Ẩn một bộ lọc, nút tải hoặc tên cột không chứng minh quyền đã được thực thi. Cần kiểm tra phản hồi từ lớp truy vấn hoặc lưu trữ khi chủ thể gửi yêu cầu tương ứng qua các đường được hỗ trợ.

## 7. Metadata tối thiểu để tìm và sử dụng đúng

| Nhóm metadata | Nội dung cần có |
| --- | --- |
| Nhận diện | Tên logic, tên hiển thị, miền, mã tài sản, phiên bản |
| Mục đích | Người dùng, câu hỏi được hỗ trợ, giới hạn |
| Ngữ nghĩa | Grain, khóa, đơn vị, thuật ngữ và định nghĩa |
| Thời gian | Ngày nghiệp vụ, múi giờ, mốc chốt, lịch sử, điều chỉnh |
| Chất lượng | Kiểm tra chính, lần đo gần nhất, phạm vi đạt và vấn đề đã biết |
| Độ mới | Cách đo cùng trạng thái cập nhật hiện tại |
| Trách nhiệm | Chủ sở hữu nghiệp vụ, đầu mối kỹ thuật, hỗ trợ |
| Quyền | Ai có thể yêu cầu, loại giao diện, giới hạn sử dụng |
| Nguồn gốc | Nguồn, mô hình phụ thuộc và phạm vi lineage |
| Vòng đời | Đang thử nghiệm, đã công bố, bị thay thế hoặc ngừng dùng |

Không cần hiển thị mọi metadata cho mọi người. Tên, mô tả, vị trí vật lý, thống kê, mẫu dữ liệu và lineage có thể có mức nhạy cảm khác nhau.

### 7.1. Metadata cũng có thể cần quyền

Tùy chính sách, một người có thể được thấy rằng có dataset phù hợp và biết đầu mối yêu cầu, nhưng chưa được xem schema chi tiết hoặc giá trị mẫu. Với một số tài sản, ngay tên hoặc sự tồn tại cũng có thể phải giới hạn.

Cần lựa chọn rõ:

- Tài sản được ẩn hoàn toàn với ai.
- Tài sản được thấy tóm tắt để yêu cầu quyền.
- Metadata nào chỉ hiện sau khi có quyền phù hợp.
- Mẫu hoặc thống kê nào được phép tạo và hiển thị.

Cơ chế cụ thể phụ thuộc catalog. Ví dụ, [AWS Lake Formation phân biệt quyền metadata và quyền dữ liệu bên dưới](https://docs.aws.amazon.com/lake-formation/latest/dg/lf-permissions-overview.html). Không nên áp dụng tên quyền của một dịch vụ như một chuẩn chung cho mọi lake.

### 7.2. Trạng thái tin cậy phải có phạm vi

Một nhãn “đã kiểm tra” cần cho biết ai chịu trách nhiệm, những điều kiện nào được kiểm tra và vào lần dữ liệu nào. Nó không bảo đảm mọi lần chạy tương lai đều đúng.

Nên liên kết tới kết quả chất lượng, độ mới và vấn đề hiện tại. Một dataset đã được chấp nhận trước đây nhưng ngừng cập nhật cần thể hiện trạng thái thực tế thay vì giữ một huy hiệu khiến người dùng hiểu sai.

## 8. Thiết kế khả năng tìm kiếm theo ngữ nghĩa

Người dùng có thể tìm bằng “đơn đã thanh toán”, trong khi tên kỹ thuật là `daily_paid_orders`. Cần liên kết:

- Tên kỹ thuật và tên hiển thị.
- Thuật ngữ tiếng Việt, tiếng Anh và từ đồng nghĩa được quản lý.
- Miền, sản phẩm, chỉ số và câu hỏi sử dụng.
- Grain, lịch sử, độ mới và giao diện.
- Chủ sở hữu, phiên bản và trạng thái công bố.

Có thể cung cấp bộ lọc theo miền, mức chi tiết, phạm vi thời gian, sản phẩm đã công bố hoặc người sở hữu. Kết quả nên giúp người dùng phân biệt bảng nguồn thô với sản phẩm được khuyến nghị cho một mục đích.

### 8.1. Một kết quả tìm kiếm hữu ích

```text
Đơn PAID theo ngày và cửa hàng
Tên logic: sales.daily_paid_orders
Mục đích: theo dõi số đơn và giá trị đơn theo ngày tạo
Grain: một ngày nghiệp vụ - một cửa hàng
Thời gian: Asia/Ho_Chi_Minh; mốc chốt theo hợp đồng
Trạng thái: đã công bố; xem độ mới và kiểm tra gần nhất
Chủ sở hữu: vai trò phụ trách sản phẩm dữ liệu bán hàng
Giao diện: bảng hoặc view được kiểm soát
Truy cập: theo nhóm và phạm vi đã được cấp
```

Một người chưa được phép không nhất thiết nhìn thấy toàn bộ các dòng trên; giao diện phải theo chính sách metadata. Không đưa mẫu chứa thông tin liên hệ thực vào mô tả để minh họa.

### 8.2. Tìm kiếm phải giữ nguyên chính sách

Cần kiểm tra quyền ở kết quả, đoạn trích, gợi ý tên, thống kê và API tìm kiếm. Không chỉ ẩn trang chi tiết nhưng vẫn để tên cột hoặc giá trị mẫu xuất hiện trong chỉ mục trả cho người chưa được phép.

Khi quyền thay đổi, cần xác định cách cập nhật chỉ mục và cache cùng độ trễ áp dụng được chấp nhận. Một chỉ mục cũ không nên tiếp tục cung cấp metadata ngoài phạm vi trong khi hệ thống chính đã thu hồi quyền.

Cách tìm ngữ nghĩa nâng cao có thể hỗ trợ xếp hạng, nhưng không tự thay thế định nghĩa có thẩm quyền hoặc bộ máy phân quyền.

## 9. Luồng tìm, cấp và sử dụng quyền

Một quy trình tham khảo:

1. Người dùng tìm thấy tài sản hoặc mô tả được phép.
2. Xem mục đích, grain, độ mới, giới hạn và quyền hiện có.
3. Nếu cần, gửi yêu cầu nêu mục đích, phạm vi, giao diện và thời hạn.
4. Quyết định theo chính sách đã được giao thẩm quyền, có thể tự động với trường hợp đã được định nghĩa trước.
5. Áp dụng quyền vào những điểm thực thi cần thiết.
6. Kiểm tra truy cập đúng phạm vi và ghi bằng chứng.
7. Xem lại khi vai trò, mục đích hoặc tài sản đổi; thu hồi khi hết nhu cầu.

Không cần biến mọi truy cập thông thường thành một chuỗi xét duyệt thủ công. Có thể cấp theo nhóm và những quy tắc được chấp nhận trước, trong khi ngoại lệ cần đầu mối cùng thời hạn rõ.

### 9.1. Quyền cho tác vụ khác quyền cho người

Tác vụ thu thập có thể cần đọc nguồn và ghi raw nhưng không cần quản lý mọi bảng phục vụ. Tác vụ xây mô hình có thể cần đọc dữ liệu chuẩn hóa và ghi một sản phẩm, không cần thay chính sách toàn lake.

Thông tin xác thực nên được cung cấp qua cơ chế môi trường dành cho bí mật. Không đặt token trong mô tả catalog, truy vấn mẫu hoặc đường dẫn.

### 9.2. Thu hồi và bản sao

Thu hồi quyền trên một bảng không tự xóa tệp đã được xuất hoặc bản sao đã tạo ở nơi khác. Cần có chính sách cho chia sẻ, tệp xuất, cache, môi trường phát triển và dữ liệu dẫn xuất tương ứng.

Đối với phiên đang chạy hoặc thông tin truy cập còn hiệu lực, cần hiểu thời điểm thu hồi được áp dụng theo cơ chế cụ thể. Thiết kế phải nêu phạm vi cam kết, không chỉ ghi “đã revoke” ở một lớp rồi coi mọi đường đọc đã dừng tức thì.

## 10. Ví dụ: quản lý vùng tìm dữ liệu đơn hàng

Tình huống sau là giả định học tập:

- Nhóm quản lý vùng Bắc cần xem số đơn cùng giá trị tổng theo ngày-cửa hàng.
- Bảng nguồn chi tiết có cả thông tin liên hệ khách mà nhóm này không cần.
- Nhà phân tích toàn quốc có một quyền riêng để đọc sản phẩm tổng hợp trên toàn bộ vùng.
- Tác vụ mô hình hóa được cấp quyền kỹ thuật để tạo đầu ra.

Một ma trận khái niệm:

| Chủ thể | Thấy metadata sản phẩm tổng hợp | Đọc sản phẩm tổng hợp | Đọc thông tin liên hệ raw | Ghi sản phẩm |
| --- | --- | --- | --- | --- |
| Quản lý vùng Bắc | Phần được chính sách cho phép | Phạm vi Bắc qua giao diện kiểm soát | Không theo quyền ví dụ | Không |
| Nhà phân tích toàn quốc | Phần được phép | Toàn phạm vi đã cấp | Không tự có chỉ vì đọc tổng hợp | Không |
| Tác vụ mô hình hóa | Metadata cần cho công việc | Đầu vào đã cấp | Chỉ trường cần thiết nếu được giao | Sản phẩm được giao |
| Người quản trị metadata | Theo nhiệm vụ quản trị | Không tự có quyền đọc mọi dữ liệu | Không tự có | Không tự có |

Ma trận là quyết định minh họa. Quyền thực tế có thể khác theo tổ chức; điều cần tránh là mặc định quyền quản lý catalog bằng quyền đọc mọi dữ liệu.

### 10.1. Chính sách phải được dịch thành cơ chế

Có thể dùng một giao diện đã loại trường liên hệ và áp dụng phạm vi vùng bằng danh tính đáng tin cậy. Bảng nền, object và những giao diện khác cần được bảo vệ tương ứng.

Quy tắc khái niệm có thể biểu diễn:

```yaml
resource: sales.daily_paid_orders
action: select
principal_group: regional_sales_readers
row_scope:
  region_membership: trusted_principal_allowed_regions
columns:
  allowed:
    - order_business_date
    - store_key
    - paid_order_count
    - paid_order_value_vnd
    - source_cutoff_at_utc
metadata_visibility: policy_defined_summary
```

Đây không phải cú pháp cấu hình của một dịch vụ cụ thể. `trusted_principal_allowed_regions` phải được ánh xạ tới cơ chế danh tính và thực thi thực tế, không phải một tham số người dùng có thể đổi để xem vùng khác.

### 10.2. Trải nghiệm tìm kiếm

Khi quản lý tìm “đơn đã thanh toán”, catalog dẫn tới sản phẩm tổng hợp có định nghĩa phù hợp thay vì tự hướng họ vào raw. Trang tài sản cho biết ngày dùng để phân nhóm, mốc chốt, độ mới và giới hạn.

Nếu người dùng muốn truy tới đơn chi tiết, đó là một nhu cầu cùng phạm vi quyền riêng cần xác định. Không tự cấp raw chỉ vì họ có thể mở dashboard tổng hợp.

### 10.3. Kiểm tra đường truy cập

Cần kiểm tra ít nhất:

- Quản lý Bắc đọc được các dòng Bắc qua giao diện đã cấp.
- Không nhận dòng vùng khác qua truy vấn trực tiếp tương ứng.
- Không nhận các cột đã loại qua giao diện khác có cùng dữ liệu nền.
- Không dùng thông tin lưu trữ sẵn có để đọc object raw ngoài quyền.
- Kết quả tìm kiếm và preview không lộ metadata hoặc giá trị ngoài phạm vi.
- Khi nhóm quyền đổi, chính sách cùng cache liên quan được cập nhật theo cam kết.

## 11. Lineage, chất lượng và khả năng tìm kiếm

Lineage giúp người dùng và người vận hành biết dataset đến từ đâu, mô hình nào tạo ra nó và sản phẩm nào phụ thuộc. Cần liên kết theo định danh ổn định thay vì chỉ dựa tên gần giống.

Nhưng lineage cũng có thể chứa thông tin về tài sản không được phép thấy. Giao diện cần biết khi nào hiển thị đầy đủ, tóm tắt hoặc ẩn những phần quan hệ theo chính sách.

Một kết quả tìm kiếm tốt nên hỗ trợ đánh giá:

- Đây là sản phẩm đang được công bố hay đã bị thay thế?
- Phạm vi dữ liệu gần nhất đã đạt những kiểm tra nào?
- Có phần thiếu, chậm hoặc vấn đề đã biết không?
- Nguồn nào có thẩm quyền và mốc thời gian có ý nghĩa gì?
- Ai có thể giải thích hoặc xử lý sự cố?

Độ mới kỹ thuật của catalog không tự là độ mới dữ liệu. Catalog vừa được đồng bộ có thể đang mô tả một bảng ngừng nạp từ tuần trước. Cần phân biệt thời điểm quét metadata, thời điểm xử lý và thời điểm nguồn được phản ánh.

## 12. Quản lý nguồn metadata và thay đổi

Một số metadata có thể lấy tự động từ:

- Schema và catalog thực thi.
- Mã mô hình cùng tài liệu đi kèm.
- Lần chạy, kiểm tra và cơ chế quan sát.
- Hệ thống danh tính hoặc nhóm quyền.
- Thông tin nguồn và lineage được công cụ hỗ trợ.

Những nội dung như mục đích, chủ sở hữu, định nghĩa nghiệp vụ và mức sử dụng được phép vẫn cần thẩm quyền rõ.

### 12.1. Không để đồng bộ tự động ghi đè tri thức đã xác nhận

Cần quy định nguồn có thẩm quyền cho từng trường metadata. Một lần quét kiểu cột không nên thay mô tả nghiệp vụ bằng tên cột được tách chữ tự động.

Nếu nhiều công cụ cùng giữ chủ sở hữu hoặc phân loại, phải có cách đồng bộ hay giải quyết xung đột. Tag được sinh tự động có thể là gợi ý cần kiểm tra, không tự là quyết định chính sách cuối cùng trong mọi hệ thống.

### 12.2. Đổi schema hoặc vị trí

Thay đổi có thể ảnh hưởng quyền cột, view, chỉ mục tìm kiếm, lineage, đường đọc và thông tin hướng dẫn. Tạo cột mới không được mặc định mở cho mọi người chỉ vì cột cũ đã được cấp.

Chuyển vị trí cũng cần kiểm tra cả quyền ở vị trí mới và quyền còn tồn tại ở nơi cũ. Catalog trỏ đúng đường dẫn không chứng minh mọi chính sách liên quan đã được chuyển.

## 13. Ghi bằng chứng và quan sát

Tùy nhu cầu, nhật ký có thể cần:

| Thông tin | Mục đích |
| --- | --- |
| Danh tính yêu cầu và danh tính thực thi | Biết ai hoặc tác vụ nào hành động |
| Tài nguyên và giao diện | Xác định dataset, phiên bản, bảng hoặc vị trí liên quan |
| Hành động | Xem metadata, đọc, ghi, đổi chính sách hoặc xuất dữ liệu |
| Thời gian và mã theo dõi | Nối yêu cầu với truy vấn hoặc lần chạy |
| Quyết định và phiên bản chính sách | Giải thích cho phép hoặc từ chối trong phạm vi được ghi |
| Kết quả thực thi | Phân biệt bị từ chối, lỗi kỹ thuật và thao tác đã thành công |

Không nhất thiết ghi toàn bộ payload hoặc giá trị nhạy cảm để có bằng chứng. Câu truy vấn, tham số, preview và lỗi cũng có thể chứa dữ liệu cần bảo vệ; thiết kế log cần giới hạn nội dung và quyền phù hợp.

### 13.1. Những tín hiệu cần theo dõi

- Tài sản không có chủ sở hữu hoặc metadata thiết yếu.
- Tài sản đã ngừng cập nhật nhưng còn được tìm như lựa chọn mặc định.
- Chính sách chưa đồng bộ giữa các giao diện.
- Quyền rộng hoặc tồn tại sau khi hết nhu cầu theo tiêu chí nội bộ.
- Lỗi kiểm tra dòng, cột và đường object trực tiếp.
- Metadata tìm kiếm còn hiển thị ngoài phạm vi sau thay đổi.
- Bản sao hoặc tệp xuất chưa có vòng đời rõ.

Cần có người nhận và hành động phù hợp với từng tín hiệu. Một dashboard quyền không tự xử lý được trách nhiệm còn bỏ trống.

## 14. Tổ chức triển khai bằng dbt, Spark và DataOps

Trong dbt, mô tả mô hình, cột, kiểm tra và phụ thuộc có thể cung cấp một phần metadata cho catalog theo khả năng tích hợp. Quyền thực tế còn phụ thuộc bộ máy, danh tính thực thi và cấu hình triển khai.

Với Spark, phải biết tác vụ đọc qua catalog nào, dùng thông tin truy cập nào và có đi qua cơ chế kiểm soát được hỗ trợ không. Dùng tên bảng không tự chứng minh cùng quyền được áp dụng nếu cách tích hợp hoặc danh tính khác.

DataOps giúp quản lý phiên bản mô hình, chính sách và cấu hình; kiểm tra trước triển khai; quan sát sau thay đổi; giữ bằng chứng và đường khôi phục phù hợp.

Một lộ trình có thể gồm:

1. Kiểm kê tài sản và những đường đọc, ghi đang có.
2. Chọn một sản phẩm có người dùng cùng chủ sở hữu rõ.
3. Thiết lập metadata, định danh và quyền theo phạm vi thực tế.
4. Kết nối catalog tìm kiếm với giao diện được kiểm soát.
5. Kiểm tra hành vi cho phép và từ chối trên những đường liên quan.
6. Đưa thay đổi, thu hồi, chất lượng và vòng đời vào vận hành.
7. Mở rộng khi mẫu đã được chứng minh và có nguồn lực hỗ trợ.

Không cần chờ mọi tệp trong lake đều có tài liệu hoàn hảo mới công bố một sản phẩm hữu ích. Tuy nhiên, sản phẩm đầu tiên vẫn cần ngữ nghĩa, quyền và trách nhiệm đủ cho phạm vi đã cam kết.

## 15. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu phù hợp hơn |
| --- | --- |
| Có catalog là mọi dữ liệu đã được quản trị | Cần quyền, chủ sở hữu, ngữ nghĩa và quy trình thực tế |
| Thấy tên bảng là được đọc dữ liệu | Quyền khám phá, metadata và dữ liệu có thể khác nhau |
| Không thấy bảng nghĩa là không thể đọc object | Phải kiểm tra đường lưu trữ và thông tin truy cập khác |
| Có mã hóa là đã có phân quyền đúng | Còn cần danh tính, quyền và phạm vi sử dụng |
| Che cột trên BI bảo vệ mọi bản sao | Phải xét bảng nền, API, tệp và các đường đọc khác |
| ABAC tự đơn giản hơn trong mọi trường hợp | Cần quản lý thuộc tính đáng tin cậy và chính sách có thể hiểu |
| Tag chỉ là thông tin mô tả | Nếu dùng cấp quyền, sửa tag có thể đổi quyền thực tế |
| Catalog quét mới nghĩa là dữ liệu mới | Thời điểm quét metadata khác thời điểm dữ liệu nguồn được phản ánh |
| Thu hồi ở một lớp xóa mọi bản sao đã xuất | Cần vòng đời và chính sách riêng cho những bản sao liên quan |
| Người quản trị catalog tự được xem mọi dữ liệu | Đây phải là một quyết định quyền được xác định, không là mặc định ngữ nghĩa |

## 16. Bài tập tự đánh giá

Một lake có bảng tổng hợp đơn hàng đã loại thông tin liên hệ. Người dùng chỉ thấy bảng này trong catalog và được lọc theo vùng trên dashboard. Tuy nhiên, notebook của họ dùng một tài khoản chung có quyền đọc toàn bộ raw. Catalog còn hiển thị mẫu giá trị từ một bảng khách hàng và gợi ý tên dataset mà một số người chưa được phép biết. Khi chuyển nhóm, quyền dashboard được thu hồi nhưng chỉ mục tìm kiếm và tệp xuất chưa được xử lý.

Hãy thực hiện:

1. Vẽ các đường truy cập và chỉ ra nơi chính sách chưa được thực thi đủ.
2. Phân biệt quyền metadata, dữ liệu, ghi và quản trị trong tình huống.
3. Đề xuất giao diện sử dụng cùng danh tính phù hợp cho notebook.
4. Nêu metadata thiết yếu giúp người dùng chọn đúng sản phẩm.
5. Viết hai kiểm tra cho phép và hai kiểm tra từ chối.
6. Nêu những việc cần thực hiện khi người dùng chuyển nhóm.

**Gợi ý tự đối chiếu:** lọc dashboard không bảo vệ raw nếu tài khoản notebook còn quyền rộng. Cần định danh và mô hình thực thi phù hợp, quản lý quyền object, bảng nền và giao diện được cấp. Mẫu dữ liệu, gợi ý tìm kiếm và sự tồn tại của tài sản phải theo chính sách metadata. Tài liệu cần grain, định nghĩa, thời gian, chất lượng, chủ sở hữu và cách truy cập. Kiểm tra phải bao gồm dòng đúng vùng, cột được phép, không đọc ngoài vùng và không đọc raw qua đường khác. Khi chuyển nhóm cần cập nhật danh tính, quyền tại các điểm thực thi, phiên hoặc cache theo cơ chế liên quan, chỉ mục metadata và vòng đời bản xuất trong phạm vi đã cam kết; không chỉ sửa một thiết lập trên dashboard.
