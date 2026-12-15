# Khóa tự nhiên và khóa thay thế: tiêu chí lựa chọn

Khi xây dựng cơ sở dữ liệu bán hàng, một sản phẩm có thể có mã hàng **SKU-101**, một khách hàng có địa chỉ email **an@example.test**, và một đơn hàng có mã hiển thị **DH-2026-0001**. Các giá trị này có thể giúp người dùng tìm đúng bản ghi. Vậy có nên dùng trực tiếp chúng làm **khóa chính (primary key)**, hay nên tạo thêm mã nội bộ như `product_id = 501`, `customer_id = 1001` hoặc `order_id = 9001`?

Đây là lựa chọn giữa hai cách định danh thường gặp trong **mô hình quan hệ**:

- **Khóa tự nhiên (natural key):** một hoặc nhiều thuộc tính có ý nghĩa trong nghiệp vụ và vốn dùng để nhận diện đối tượng, chẳng hạn mã ISO của quốc gia, mã sản phẩm do doanh nghiệp quản lý, hoặc cặp mã cơ sở và mã vị trí.
- **Khóa thay thế (surrogate key):** thuộc tính định danh được tạo cho mục đích quản lý bản ghi, không mang ý nghĩa nghiệp vụ trực tiếp, chẳng hạn `BIGINT` sinh tự động hoặc UUID.

Không có lựa chọn đúng cho mọi bảng. Muốn quyết định, cần kiểm tra **tính duy nhất, ổn định, phạm vi, độ dài, rủi ro thay đổi và cách liên kết dữ liệu**. Bài học thuộc chương **Khóa và định danh** của học phần **DATABASE_FUNDAMENTALS**; các nguyên tắc ở đây hỗ trợ thiết kế bảng, khóa ngoại, ràng buộc toàn vẹn, chuẩn hóa, SQL và vận hành dữ liệu trong hệ thống quan hệ hoặc khi tích hợp với hệ phi quan hệ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt khóa tự nhiên và khóa thay thế với **siêu khóa**, **khóa ứng viên**, **khóa chính**, **khóa thay thế ứng viên (alternate key)** và **khóa ngoại**.
2. Đánh giá một khóa tiềm năng theo các tiêu chí: **duy nhất, tối thiểu, không NULL, ổn định, phạm vi hiệu lực, kích thước và quản trị vòng đời**.
3. Giải thích lợi ích và hạn chế của khóa tự nhiên, khóa thay thế và khóa ghép.
4. Thiết kế lược đồ sử dụng khóa thay thế **đồng thời** giữ ràng buộc duy nhất cho mã nghiệp vụ.
5. Nhận diện các vấn đề thực tế: email đổi được, mã trùng theo tenant, tái sử dụng mã, ID tự tăng, UUID, nhập dữ liệu từ hệ thống ngoài và giữ lịch sử.
6. Giải thích cách lựa chọn khóa tác động tới JOIN, khóa ngoại, chỉ mục, di trú và tính toàn vẹn dữ liệu.

## 2. Ôn tập: khóa trong mô hình quan hệ

Giả sử có lược đồ:

~~~text
SAN_PHAM(
    ProductId,
    SKU,
    TenSanPham,
    GiaBan
)
~~~

Và dữ liệu:

| ProductId | SKU | TenSanPham | GiaBan |
|---:|---|---|---:|
| 501 | KB-001 | Bàn phím cơ | 850000 |
| 502 | MS-002 | Chuột không dây | 320000 |
| 503 | HD-003 | Ổ cứng SSD | 1500000 |

Giả sử cả `ProductId` và `SKU` đều **không NULL, duy nhất và được thực thi bằng ràng buộc**.

| Thuật ngữ | Ý nghĩa | Minh họa |
|---|---|---|
| **Siêu khóa (superkey)** | Tập thuộc tính xác định duy nhất một bộ; có thể chứa thuộc tính dư. | `{ProductId, TenSanPham}` là siêu khóa nếu `ProductId` đã duy nhất. |
| **Khóa ứng viên (candidate key)** | Siêu khóa **tối thiểu**: không thể bỏ một thuộc tính mà vẫn bảo đảm duy nhất. | `{ProductId}` hoặc `{SKU}`. |
| **Khóa chính (primary key)** | Khóa ứng viên được chọn làm định danh chính của bảng. | Chọn `ProductId` làm khóa chính. |
| **Khóa ứng viên khác (alternate key)** | Khóa ứng viên không được chọn làm khóa chính; vẫn cần bảo vệ tính duy nhất. | `SKU`, thường triển khai bằng `UNIQUE NOT NULL`. |
| **Khóa ngoại (foreign key)** | Thuộc tính hoặc nhóm thuộc tính của bảng tham chiếu tới một khóa được phép tham chiếu ở bảng khác. | `CHI_TIET_DON.ProductId` tham chiếu `SAN_PHAM.ProductId`. |
| **Khóa ghép (composite key)** | Khóa có từ hai thuộc tính trở lên. | `(MaDon, SoDong)` cho dòng chi tiết đơn hàng. |

**Tự nhiên/thay thế** nói về **nguồn gốc và ý nghĩa của giá trị định danh**. **Chính/ứng viên/ngoại** nói về **vai trò và ràng buộc** trong lược đồ. Hai cách phân loại này không loại trừ nhau: khóa tự nhiên có thể là khóa chính hoặc khóa ứng viên khác; khóa thay thế có thể là khóa chính và được nhiều khóa ngoại tham chiếu.

Trong mô hình quan hệ lý thuyết, khóa ứng viên phải xác định duy nhất các bộ và không chấp nhận giá trị thiếu. Trong SQL, chỉ khai báo `UNIQUE` trên cột có thể NULL **chưa chắc** đủ để thể hiện khóa ứng viên theo nghĩa chặt, vì nhiều DBMS cho phép nhiều NULL trong một ràng buộc UNIQUE. Cần đặt `NOT NULL` cho các thuộc tính bắt buộc tham gia khóa.

## 3. Khóa tự nhiên (natural key)

### 3.1. Định nghĩa và ví dụ

**Khóa tự nhiên** là một hay nhiều giá trị đã có ý nghĩa để nhận diện đối tượng trong miền nghiệp vụ, thay vì được tạo riêng chỉ để định danh một dòng trong cơ sở dữ liệu.

Một số ví dụ **có điều kiện**:

| Thực thể | Ứng viên khóa tự nhiên | Điều kiện để thực sự dùng làm khóa |
|---|---|---|
| Quốc gia trong danh mục áp dụng một chuẩn ISO xác định | Mã quốc gia hai ký tự | Mã duy nhất trong phiên bản bộ mã sử dụng và có quy trình xử lý thay đổi mã. |
| Kho hàng thuộc một doanh nghiệp | `warehouse_code` | Doanh nghiệp cấp mã duy nhất, không tái sử dụng sai quy tắc và quản lý thay đổi. |
| Sản phẩm trong một catalog | `sku` | SKU không trùng trong **phạm vi catalog**; quy tắc thay SKU được xác định. |
| Học phần trong một kỳ đào tạo | `(term_id, course_code, section_no)` | Bộ ba xác định đúng một lớp mở trong kỳ đó. |
| Nhân viên theo hệ mã nội bộ | `employee_code` | Mã được cấp theo chính sách ổn định và không tái sử dụng cho người khác. |

Không nên coi **email, số điện thoại, họ tên, địa chỉ, mã số thuế hoặc số giấy tờ** là khóa tự nhiên “chắc chắn đúng” chỉ vì chúng thường dùng để tìm người. Chúng có thể **đổi, thiếu, bị nhập sai, trùng trong một phạm vi, tái cấp hoặc chịu quy định về dữ liệu cá nhân**. Đặc biệt, họ tên không đủ phân biệt con người.

Một khóa tự nhiên có thể gồm **nhiều thuộc tính**. Ví dụ `(tenant_id, sku)` có thể duy nhất mặc dù `sku` đơn lẻ không duy nhất trên toàn hệ thống.

### 3.2. Ưu điểm

- **Dễ hiểu về nghiệp vụ:** các nhóm nghiệp vụ có thể đối chiếu bản ghi bằng chính mã họ sử dụng.
- **Giữ được quy tắc duy nhất vốn có:** một đơn vị chỉ có một mã sản phẩm được công nhận trong một phạm vi.
- **Hạn chế phụ thuộc ID kỹ thuật:** đối tác hoặc nguồn nhập liệu đã có mã chuẩn, không phải tra cứu ID nội bộ để nhận diện ban đầu.
- **Có thể giúp truy vấn đơn giản:** bảng danh mục nhỏ, mã ngắn và ổn định có thể dùng trực tiếp mã nghiệp vụ làm khóa chính.
- **Hỗ trợ đối soát và nhập liệu:** mã có ý nghĩa thuận lợi cho việc phát hiện dữ liệu trùng từ các nguồn bên ngoài.

Những lợi ích này chỉ tồn tại khi khóa thực sự có **quy tắc duy nhất và vòng đời rõ ràng**.

### 3.3. Hạn chế

**Khóa nghiệp vụ có thể thay đổi.** Ví dụ một đơn vị đổi hệ thống SKU; nếu SKU là khóa chính và các bảng chi tiết lưu SKU làm khóa ngoại, quá trình đổi mã có thể phải cập nhật rất nhiều dòng liên quan hoặc sử dụng `ON UPDATE CASCADE`. Trong cơ sở dữ liệu lớn, điều này gây công việc ghi, khóa và tích hợp phức tạp.

**Khóa có thể chỉ duy nhất trong một ngữ cảnh.** Mã `NV001` ở hai chi nhánh có thể thuộc hai nhân viên khác nhau. Một cột mã đơn lẻ không đủ làm khóa khi phạm vi khác nhau.

**Ý nghĩa nghiệp vụ có thể phát triển.** Mã định dạng cũ không còn được cấp, định danh bị thu hồi hoặc tái sử dụng, hoặc doanh nghiệp hợp nhất hai hệ thống có mã trùng nhau.

**Một số khóa dài, nhạy cảm hoặc khó chuẩn hóa.** Email cần quy tắc so sánh chữ hoa/thường theo yêu cầu hệ thống; mã giấy tờ có rủi ro bảo mật và không nên bị lộ qua nhiều quan hệ và API.

> **Lưu ý:** khóa tự nhiên có thể được chọn làm khóa chính khi ổn định, ngắn và duy nhất theo phạm vi. Nhưng **có giá trị nghiệp vụ** không đồng nghĩa với **bất biến** hoặc **đủ tin cậy để định danh vĩnh viễn**.

## 4. Khóa thay thế (surrogate key)

### 4.1. Định nghĩa và ví dụ

**Khóa thay thế** là giá trị định danh được tạo và quản lý vì mục đích nhận diện bản ghi. Nó không cần diễn đạt tên, giá, email hay trạng thái của đối tượng.

Ví dụ:

~~~text
SAN_PHAM(
    ProductId = 501,     -- ID kỹ thuật
    SKU       = KB-001,  -- Mã nghiệp vụ
    Ten       = Bàn phím cơ
)
~~~

Ở đây, `ProductId` là khóa thay thế, còn `SKU` là ứng viên khóa tự nhiên nếu thỏa yêu cầu duy nhất và không NULL. Lược đồ có thể chọn `ProductId` làm khóa chính và đặt `UNIQUE(SKU)` để ngăn tạo hai sản phẩm có cùng SKU.

Những cách sinh khóa thay thế thường gặp:

| Cơ chế | Minh họa | Điểm cần lưu ý |
|---|---|---|
| **Số nguyên sinh tự động** | `BIGINT GENERATED ... AS IDENTITY` (PostgreSQL), `AUTO_INCREMENT` (MySQL) | Gọn, dễ lập chỉ mục, nhưng cần quản lý bộ cấp số khi tích hợp dữ liệu từ nhiều hệ. |
| **UUID** | Giá trị định danh dài 128 bit | Có thể tạo ở nhiều thành phần với xác suất va chạm rất thấp; kích thước lớn hơn số nguyên và đặc điểm thứ tự phụ thuộc phiên bản UUID. |
| **ID phân tán có cấu trúc** | ID kết hợp thời gian, nút, bộ đếm theo thuật toán riêng | Cần quy tắc phát hành, đồng hồ, ID nút, chống va chạm và tương thích hệ thống. |
| **ID từ dịch vụ định danh trung tâm** | Dịch vụ cấp `customer_id` | Hỗ trợ phối hợp nhưng thêm phụ thuộc vận hành; phải xác định cơ chế xử lý khi dịch vụ không sẵn sàng. |

Việc sinh ra một ID **không tự chứng minh tính duy nhất**. Đảm bảo cuối cùng trong bảng quan hệ thường được thực thi bằng `PRIMARY KEY` hoặc `UNIQUE`; ở môi trường phân tán cần cơ chế tránh hoặc phát hiện va chạm giữa các nguồn.

### 4.2. Ưu điểm

- **Ít bị tác động khi thuộc tính nghiệp vụ thay đổi:** đổi email, tên, SKU hoặc mã đối tác không buộc phải đổi `customer_id` hay `product_id`.
- **Tham chiếu ổn định:** các bảng con có thể sử dụng một ID ngắn, đồng nhất.
- **Tách định danh nội bộ khỏi hợp đồng bên ngoài:** mã bên đối tác có thể đổi nhưng bản ghi nội bộ giữ nguyên ID.
- **Thuận lợi khi gộp và sửa dữ liệu:** có thể lưu nhiều mã nghiệp vụ, mã cũ hoặc mã từ các nhà cung cấp khác nhau cho cùng một thực thể.
- **Tránh đưa dữ liệu nhạy cảm vào khóa ngoại:** không cần sao chép mã định danh cá nhân vào nhiều bảng chỉ để nối dữ liệu.

### 4.3. Hạn chế

**Không có ý nghĩa nghiệp vụ.** Khi người dùng nhìn thấy `product_id = 501`, họ chưa biết sản phẩm thực tế là gì; muốn tra cứu bằng SKU hoặc mã khách hàng phải lưu và lập chỉ mục thêm cho các giá trị này.

**Không ngăn trùng bản ghi nghiệp vụ.** Nếu chỉ có khóa chính `customer_id`, hai dòng chứa cùng `customer_code` vẫn có thể tồn tại. Cần bổ sung `UNIQUE` hoặc quy tắc nhận diện trùng phù hợp.

**ID chỉ có phạm vi duy nhất đã thiết kế.** Hai cơ sở dữ liệu tách biệt có thể đều phát hành `customer_id = 101`. Khi nhập hoặc gộp dữ liệu, cần phân biệt ID theo nguồn và ánh xạ sang ID đích.

**Thời gian, dung lượng, phân phối khóa có thể ảnh hưởng hiệu năng.** UUID ngẫu nhiên có đặc điểm phân bố khác ID tăng dần; cần đánh giá theo hệ quản trị, kiểu chỉ mục, tải ghi và mô hình truy cập. Tránh kết luận một kiểu luôn nhanh hơn trong mọi tình huống.

> **Điểm quan trọng:** khóa thay thế giúp **định danh kỹ thuật ổn định**, nhưng **không thay thế** các quy tắc duy nhất, hợp lệ và toàn vẹn của mã nghiệp vụ.

## 5. Bảng so sánh và các tiêu chí lựa chọn

| Tiêu chí | Khóa tự nhiên | Khóa thay thế |
|---|---|---|
| **Nguồn gốc** | Đã có ý nghĩa trong miền nghiệp vụ. | Được tạo để định danh bản ghi. |
| **Tính duy nhất** | Phụ thuộc quy tắc nghiệp vụ, phạm vi và chất lượng nguồn. | Phụ thuộc cơ chế sinh và ràng buộc của hệ thống. |
| **Tính ổn định** | Có thể thay đổi khi chính sách hoặc thuộc tính nghiệp vụ đổi. | Có thể giữ nguyên qua thay đổi nghiệp vụ nếu quản trị đúng. |
| **Độ dài** | Có thể ngắn hoặc dài, một cột hoặc nhiều cột. | Thường cố định như `BIGINT` hoặc `UUID`. |
| **Giá trị với người dùng** | Dễ nhận diện hoặc đối soát. | Thường cần tra cứu thêm để hiểu ý nghĩa. |
| **Làm khóa ngoại** | Có thể kéo theo việc cập nhật tham chiếu khi đổi mã. | Tham chiếu có thể ổn định dù mã nghiệp vụ đổi. |
| **Tích hợp bên ngoài** | Thuận lợi khi các hệ chia sẻ cùng mã và hợp đồng. | Cần ánh xạ ID nội bộ ↔ mã nguồn ngoài. |
| **Chống trùng nghiệp vụ** | Tự nhiên hơn nếu đúng là khóa ứng viên và được bảo vệ. | Phải thêm `UNIQUE` hoặc quy tắc nhận diện trùng nghiệp vụ. |

### 5.1. Bộ câu hỏi trước khi chọn

**1. Giá trị có thực sự duy nhất không?** Kiểm tra trong toàn bộ **phạm vi** cần định danh: cả hệ thống, một tenant, một tổ chức, một giai đoạn hay một nguồn dữ liệu.

**2. Giá trị có luôn tồn tại không?** Nếu một khách có thể chưa có email hoặc giấy tờ, thuộc tính đó không phù hợp làm khóa chính bắt buộc cho mọi khách.

**3. Giá trị có ổn định qua vòng đời không?** Mã có thể được đổi tên, cấp lại, tái sử dụng hoặc sửa khi phát hiện nhập sai?

**4. Khóa có nhỏ gọn và dễ tham chiếu không?** Khóa dài hoặc gồm nhiều cột làm nhiều bảng con phải lưu lặp lại, tạo các chỉ mục và điều kiện JOIN phức tạp hơn.

**5. Có rủi ro bảo mật hoặc quyền riêng tư không?** Không nên dùng email, mã định danh cá nhân hay số điện thoại làm khóa chính trên nhiều bảng khi có lựa chọn phù hợp hơn.

**6. Có nhiều nguồn và yêu cầu di trú không?** ID nội bộ của các nguồn khác nhau có thể xung đột; khóa nghiệp vụ cũng có thể thiếu, trùng hoặc khác quy tắc chuẩn hóa.

**7. Có cần lịch sử nhận diện đối tượng qua nhiều mã không?** Nếu sản phẩm đổi SKU nhưng vẫn là cùng sản phẩm, giữ `product_id` ổn định và lưu lịch sử SKU có thể thuận lợi.

**8. Các yêu cầu về hiệu năng và vận hành là gì?** Đánh giá kích thước chỉ mục, số lượng khóa ngoại, tải ghi, cách sinh ID, xung đột và nhu cầu JOIN trên dữ liệu thực tế.

### 5.2. Sơ đồ lựa chọn thực hành

~~~mermaid
flowchart TD
    A["Cần định danh một thực thể"] --> B{"Có mã nghiệp vụ<br/>thực sự duy nhất, không NULL?"}
    B -->|Không| S["Ưu tiên khóa thay thế<br/>và thiết kế quy tắc chống trùng"]
    B -->|Có| C{"Mã ổn định qua vòng đời,<br/>phạm vi rõ, ít nhạy cảm?"}
    C -->|Không| S
    C -->|Có| D{"Mã gọn, ít cột,<br/>tham chiếu phù hợp?"}
    D -->|Có| N["Có thể dùng khóa tự nhiên<br/>làm PRIMARY KEY"]
    D -->|Không| S
    N --> U["Kiểm tra ràng buộc và<br/>tình huống đổi mã"]
    S --> V["Vẫn phải ràng buộc<br/>UNIQUE cho mã nghiệp vụ"]
~~~

Sơ đồ trên là **gợi ý quyết định**, không phải thuật toán bắt buộc. Nhiều bảng sẽ chọn **khóa thay thế làm PRIMARY KEY** và **khóa nghiệp vụ làm UNIQUE**. Với bảng danh mục nhỏ hoặc bảng liên kết có khóa ghép ổn định, khóa tự nhiên/khóa ghép cũng là lựa chọn hợp lý.

## 6. Ví dụ 1: dùng khóa tự nhiên cho danh mục có mã ổn định

Một hệ thống kho quy định mỗi kho có mã ngắn, duy nhất trên toàn doanh nghiệp, chẳng hạn `HCM-01` hay `HN-02`. Nếu mã này được quản trị nghiêm và hiếm thay đổi, có thể dùng nó làm khóa chính:

~~~sql
CREATE TABLE warehouses (
    warehouse_code VARCHAR(12) PRIMARY KEY,
    warehouse_name TEXT NOT NULL,
    CONSTRAINT warehouse_code_not_blank
        CHECK (BTRIM(warehouse_code) <> '')
);

INSERT INTO warehouses (warehouse_code, warehouse_name)
VALUES ('HCM-01', 'Kho TP.HCM'),
       ('HN-02', 'Kho Hà Nội');
~~~

**Ưu điểm:** mã kho dễ đọc và dùng trực tiếp trong truy vấn. `PRIMARY KEY` bảo đảm không NULL, duy nhất; `CHECK` chặn chuỗi rỗng/toàn khoảng trắng thông thường.

**Rủi ro:** khi đổi mã kho `HCM-01` thành `HCM-MAIN`, tất cả các bảng tham chiếu cần xử lý tương thích. Nếu đối tượng được nhập từ nhiều công ty, còn phải bảo đảm các hệ dùng chung phạm vi cấp mã; `HCM-01` ở hai công ty khác nhau không nhất thiết chỉ cùng một kho.

Với danh mục mã chuẩn quốc tế, cần quy định rõ **phiên bản chuẩn, phạm vi và chính sách thay mã**. Một mã trông có vẻ chuẩn hóa vẫn có thể đổi hoặc ngừng hiệu lực trong lịch sử.

## 7. Ví dụ 2: dùng khóa thay thế và bảo vệ khóa nghiệp vụ

SKU thường được dùng để tìm sản phẩm, nhưng doanh nghiệp có thể đổi quy tắc SKU khi thay đổi catalog. Khi đó, dùng `product_id` làm khóa chính và giữ `sku` duy nhất có thể phù hợp hơn.

### 7.1. Định nghĩa bảng

Các ví dụ SQL trong bài sử dụng **PostgreSQL**. Kiểu `IDENTITY`, cách sinh ID, `ON UPDATE` và cú pháp kiểm tra có thể khác ở các DBMS khác.

~~~sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku        VARCHAR(40) NOT NULL UNIQUE,
    name       TEXT NOT NULL,
    price      NUMERIC(14, 2) NOT NULL CHECK (price >= 0),
    CONSTRAINT sku_not_blank CHECK (BTRIM(sku) <> '')
);

CREATE TABLE stock_levels (
    warehouse_code VARCHAR(12) NOT NULL
        REFERENCES warehouses(warehouse_code) ON UPDATE CASCADE,
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity   INTEGER NOT NULL CHECK (quantity >= 0),
    PRIMARY KEY (warehouse_code, product_id)
);
~~~

Trong thiết kế này:

- `products.product_id` là **khóa thay thế** và là `PRIMARY KEY`.
- `products.sku` là **khóa nghiệp vụ có ràng buộc UNIQUE và NOT NULL**; xét theo các quy tắc đã nêu, nó có thể là khóa ứng viên khác.
- `stock_levels.product_id` là **khóa ngoại** đến ID ổn định của sản phẩm.
- `stock_levels(warehouse_code, product_id)` là **khóa ghép**: cùng một sản phẩm chỉ có một dòng tồn kho cho mỗi kho.
- `warehouse_code` trong bảng con tham chiếu khóa tự nhiên của bảng kho. `ON UPDATE CASCADE` cho phép DBMS cập nhật giá trị tham chiếu nếu mã kho đổi; điều này cần được cân nhắc về chi phí ghi và tác động tích hợp.

Sơ đồ liên kết:

~~~mermaid
erDiagram
    WAREHOUSES ||--o{ STOCK_LEVELS : "quan ly ton kho"
    PRODUCTS ||--o{ STOCK_LEVELS : "co tai kho"
    WAREHOUSES {
        varchar warehouse_code PK
        text warehouse_name
    }
    PRODUCTS {
        bigint product_id PK
        varchar sku UK
        text name
        numeric price
    }
    STOCK_LEVELS {
        varchar warehouse_code PK, FK
        bigint product_id PK, FK
        integer quantity
    }
~~~

Ký hiệu `UK` trong sơ đồ chỉ thuộc tính được ràng buộc **UNIQUE**. Nó không có nghĩa `sku` là khóa chính.

### 7.2. Chèn và truy vấn

Giả sử bảng `warehouses` đã có kho `HCM-01` theo mục 6:

~~~sql
INSERT INTO products (sku, name, price)
VALUES ('KB-001', 'Bàn phím cơ', 850000.00)
RETURNING product_id, sku;

-- Thêm tồn kho theo SKU, nhưng lưu FK bằng product_id.
INSERT INTO stock_levels (warehouse_code, product_id, quantity)
SELECT 'HCM-01', product_id, 10
FROM products
WHERE sku = 'KB-001';

SELECT w.warehouse_name, p.sku, p.name, s.quantity
FROM stock_levels AS s
JOIN warehouses AS w
    ON w.warehouse_code = s.warehouse_code
JOIN products AS p
    ON p.product_id = s.product_id
WHERE p.sku = 'KB-001';
~~~

Ứng dụng vẫn tìm sản phẩm bằng SKU mà người dùng quen thuộc; các bảng con lưu ID để giữ liên kết ổn định.

### 7.3. Thay SKU nhưng không thay ID và liên kết

~~~sql
UPDATE products
SET sku = 'KEYBOARD-001'
WHERE sku = 'KB-001'
RETURNING product_id, sku;

SELECT p.product_id, p.sku, s.quantity
FROM products AS p
JOIN stock_levels AS s ON s.product_id = p.product_id
WHERE p.sku = 'KEYBOARD-001';
~~~

`product_id` của sản phẩm không đổi nên các dòng `stock_levels` vẫn liên kết với đúng bản ghi. Trong hệ thống thật, vẫn cần đồng bộ thay đổi SKU tới báo cáo, cache, tìm kiếm, tài liệu và đối tác nếu họ dùng SKU.

### 7.4. Khóa thay thế không thay thế ràng buộc duy nhất

Nếu bỏ `UNIQUE(sku)` khỏi bảng `products`, DBMS có thể chấp nhận hai dòng cùng `sku = 'KB-001'` nhưng có hai `product_id` khác nhau. Khi đó bảng vẫn có các **khóa chính hợp lệ về mặt kỹ thuật** nhưng chứa bản ghi trùng theo nghiệp vụ.

Đây là lý do thiết kế phổ biến là:

~~~text
PRIMARY KEY (id_ky_thuat)
UNIQUE (ma_nghiep_vu)
FOREIGN KEY (id_ky_thuat) REFERENCES ...
~~~

Quy tắc duy nhất phải được đặt theo **phạm vi thực tế**. Ví dụ cùng SKU được sử dụng ở hai cửa hàng độc lập thì `UNIQUE(sku)` toàn hệ thống có thể quá chặt; cần `UNIQUE(store_id, sku)`.

## 8. Phạm vi duy nhất và khóa ghép trong hệ thống nhiều tenant

Trong hệ thống phục vụ nhiều doanh nghiệp (*multi-tenant*), hai khách hàng có thể cùng mã nội bộ `CUS-001` nhưng thuộc các tenant khác nhau. Khóa `customer_code` không duy nhất toàn hệ thống; khóa nghiệp vụ thực sự có thể là cặp `(tenant_id, customer_code)`.

Ví dụ PostgreSQL:

~~~sql
CREATE TABLE tenants (
    tenant_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_code TEXT NOT NULL UNIQUE
);

CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL REFERENCES tenants(tenant_id),
    customer_code TEXT NOT NULL,
    full_name TEXT NOT NULL,
    CONSTRAINT uq_customer_code_in_tenant
        UNIQUE (tenant_id, customer_code),
    CONSTRAINT uq_customer_id_in_tenant
        UNIQUE (tenant_id, customer_id)
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL REFERENCES tenants(tenant_id),
    customer_id BIGINT NOT NULL,
    external_order_code TEXT NOT NULL,
    CONSTRAINT uq_order_code_in_tenant
        UNIQUE (tenant_id, external_order_code),
    CONSTRAINT fk_order_customer_in_tenant
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers(tenant_id, customer_id)
);
~~~

Các ràng buộc thực hiện hai công việc riêng:

1. **`UNIQUE(tenant_id, customer_code)`** ngăn hai khách trùng mã **trong cùng tenant**, nhưng cho phép hai tenant cùng dùng `CUS-001`.
2. **Khóa ngoại ghép `(tenant_id, customer_id)`** buộc đơn hàng tham chiếu khách thuộc **đúng tenant**, thay vì chỉ kiểm tra `customer_id` tồn tại ở một tenant bất kỳ.

`UNIQUE(tenant_id, customer_id)` là ràng buộc thừa về mặt tính duy nhất nếu `customer_id` đã là khóa chính, nhưng trong PostgreSQL nó tạo mục tiêu khóa nhiều cột có thể tham chiếu theo đúng cặp. Việc lặp ràng buộc này cần được cân nhắc theo yêu cầu mô hình tenant và chi phí chỉ mục.

> **Bài học:** chỉ nói “mã khách hàng duy nhất” là chưa đủ; phải nói **duy nhất trong phạm vi nào**. Một ID thay thế toàn cục cũng không tự bảo đảm các dòng liên kết cùng tenant nếu khóa ngoại không thể hiện quy tắc đó.

## 9. Các cách tạo khóa thay thế và hệ quả kỹ thuật

### 9.1. Số nguyên IDENTITY / sequence

Trong PostgreSQL, một cách tạo ID là:

~~~sql
CREATE TABLE payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_payment_ref TEXT UNIQUE,
    amount NUMERIC(14, 2) NOT NULL CHECK (amount >= 0)
);

INSERT INTO payments (external_payment_ref, amount)
VALUES ('PSP-0001', 100000.00)
RETURNING payment_id;
~~~

**Đặc điểm:** ID số nguyên dễ lưu, so sánh và tham chiếu. Nhưng bộ phát số không nhất thiết tạo dãy liên tiếp ở các dòng còn tồn tại: thao tác thất bại, rollback, xóa dòng hoặc cấp số trước có thể để lại **khoảng trống**.

Vì vậy:

- **Không dùng số thứ tự khóa chính làm số thứ tự chứng từ bắt buộc liền mạch** nếu quy tắc pháp lý/nghiệp vụ yêu cầu không có khoảng trống.
- **Không suy ra số lượng đơn hoặc số tiền từ chênh lệch ID**. Dùng `COUNT(*)` và dữ liệu nghiệp vụ phù hợp.
- **Không giả định ID tăng dần hoàn toàn phản ánh thời gian phát sinh nghiệp vụ** khi có nhiều giao dịch và thao tác đồng thời.
- **Không coi ID khó đoán là cơ chế phân quyền**: mọi truy cập vẫn phải kiểm tra quyền đối với đối tượng.

### 9.2. UUID và ID phân tán

UUID có thể được tạo mà không cần một bộ đếm số nguyên duy nhất của cơ sở dữ liệu. Ví dụ PostgreSQL với môi trường hỗ trợ `gen_random_uuid()`:

~~~sql
CREATE TABLE documents (
    document_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO documents (document_name)
VALUES ('Biên bản giao nhận')
RETURNING document_id;
~~~

UUID giúp giảm nhu cầu phối hợp khi nhiều hệ thống cùng phát ID, nhưng **không bảo đảm tuyệt đối không thể va chạm**; ràng buộc khóa chính vẫn phải kiểm tra. UUID ngẫu nhiên có thể gây mẫu ghi chỉ mục khác ID tăng dần. Các biến thể UUID có thành phần thời gian (chẳng hạn UUIDv7) có đặc điểm sắp xếp khác UUIDv4, nhưng cần kiểm tra phiên bản DBMS và cách sinh cụ thể.

Khi lựa chọn, nên so sánh **kích thước khóa, đặc điểm chỉ mục, tải ghi, khả năng sinh phân tán, độ dễ quan sát log, khả năng đồng bộ và chi phí đổi khóa về sau**. Không nên đưa UUID ra API chỉ với giả định nó sẽ thay thế xác thực hoặc kiểm tra quyền.

### 9.3. Định danh toàn cục khác mã nghiệp vụ toàn cục

`payment_id`, `external_payment_ref` và `transaction_id` của nhà cung cấp có thể mang các ý nghĩa khác nhau:

- ID nội bộ nhận diện **dòng thanh toán trong hệ thống của mình**.
- Mã tham chiếu ngoài nhận diện giao dịch theo **hợp đồng và phạm vi của nhà cung cấp**.
- Một giao dịch nghiệp vụ có thể sinh **nhiều lần thử thanh toán**, hoàn tiền hoặc giao dịch đối soát.

Không nên chọn một mã bất kỳ làm khóa chính trước khi làm rõ **một dòng trong bảng đại diện cho đơn vị nghiệp vụ nào**.

## 10. Nhập, hợp nhất và giữ lịch sử định danh

### 10.1. Khi một đối tượng có nhiều mã từ các nguồn

Một khách hàng có thể có ID ở hệ CRM cũ, ID tại hệ thanh toán và ID mới của nền tảng. Nếu dùng trực tiếp ID từ nguồn làm khóa chính của bảng trung tâm, rất dễ gặp trùng số hoặc xung đột quy tắc.

Một cách mô hình hóa là lưu **ID nội bộ** và bảng ánh xạ:

~~~sql
CREATE TABLE customer_external_ids (
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    source_system TEXT NOT NULL,
    external_id TEXT NOT NULL,
    PRIMARY KEY (source_system, external_id)
);
~~~

Ví dụ mang tính khái niệm: mỗi cặp `(source_system, external_id)` ánh xạ tới đúng một `customer_id`. Nếu `customers` được phân vùng theo tenant như mục 8, cần thiết kế thêm trường tenant hoặc ràng buộc tương thích để không gắn sai tenant; đoạn mã trên chỉ minh họa **nguyên tắc ánh xạ nguồn**.

Khi nhập dữ liệu, nên chuẩn hóa tên nguồn, định dạng mã, kiểm tra xung đột và dùng quy trình đối soát/deduplication. **Khóa thay thế tự nó không phát hiện hai bản ghi đến từ hai nguồn thực chất là một khách hàng**; đây là bài toán nhận diện thực thể (*entity resolution*) đòi hỏi quy tắc nghiệp vụ.

### 10.2. Khi khóa nghiệp vụ đổi theo thời gian

Nếu SKU hoặc mã khách hàng có thể đổi, một hệ thống cần trả lời: **“Bản ghi hôm nay có phải cùng đối tượng của năm ngoái?”** Với ID thay thế bất biến, ta có thể giữ lịch sử mã:

~~~text
PRODUCTS
    product_id = 501
    current_sku = KEYBOARD-001

PRODUCT_SKU_HISTORY
    product_id = 501
    sku = KB-001
    valid_from = 2024-01-01
    valid_to = 2026-11-30

PRODUCT_SKU_HISTORY
    product_id = 501
    sku = KEYBOARD-001
    valid_from = 2026-12-01
    valid_to = NULL
~~~

Đây chỉ là minh họa dữ liệu; khi triển khai thật cần quy định mốc đầu/cuối **bao gồm hay không bao gồm**, bảo đảm không có khoảng thời gian hiệu lực chồng nhau trái quy tắc, định nghĩa liệu một SKU có thể được tái sử dụng cho đối tượng khác và xác định cách diễn giải dữ liệu lịch sử.

Một dòng đơn hàng cũ có thể cần lưu **mã/tên/đơn giá tại thời điểm bán** như dữ liệu chứng từ ngay cả khi sản phẩm tham chiếu `product_id` vẫn là một. Khóa ổn định bảo vệ liên kết; **không tự thay thế lịch sử nghiệp vụ**.

### 10.3. Khóa trong kho dữ liệu

Trong kho dữ liệu, bảng chiều (*dimension*) thường sử dụng khóa thay thế cho mỗi **phiên bản dòng chiều**. Ví dụ trong kỹ thuật Slowly Changing Dimension Type 2, cùng một khách hàng nghiệp vụ có thể có nhiều phiên bản dòng chiều với `customer_sk` khác nhau, trong khi giữ một `customer_business_id` chung.

| customer_sk | customer_business_id | tier | valid_from | valid_to |
|---:|---|---|---|---|
| 7001 | CUS-101 | SILVER | 2025-01-01 | 2026-06-30 |
| 7128 | CUS-101 | GOLD | 2026-07-01 | NULL |

Trong ví dụ, `customer_sk` nhận diện **phiên bản dòng chiều**, còn `customer_business_id` nhận diện **khách hàng nghiệp vụ**. Không được áp dụng máy móc mô hình “một khách chỉ một khóa thay thế” của hệ OLTP cho mọi bảng lịch sử.

## 11. Một số trường hợp lựa chọn điển hình

| Tình huống | Lựa chọn có thể phù hợp | Lý do |
|---|---|---|
| Danh mục mã quốc gia theo chuẩn đã chọn, ngắn, phạm vi rõ | Mã quốc gia làm khóa tự nhiên | Dễ hiểu, gọn và có quy tắc quản lý mã; vẫn phải xử lý thay đổi chuẩn. |
| Sản phẩm có SKU có thể đổi | `product_id` thay thế làm PK, `UNIQUE(sku)` theo phạm vi | Giữ liên kết ổn định và ngăn trùng mã hiện hành. |
| Khách hàng dùng email đăng nhập | `customer_id` thay thế; email có quy tắc UNIQUE riêng nếu phù hợp | Email có thể đổi, thiếu hoặc cần chuẩn hóa và xác minh. |
| Dòng chi tiết đơn hàng có số dòng trong từng đơn | PK `(order_id, line_no)` hoặc ID riêng và UNIQUE cặp trên | Cặp có ý nghĩa khi số dòng ổn định; ID riêng có ích khi dòng có vòng đời độc lập. |
| Bảng nối `student_courses` giữa hai thực thể | PK `(student_id, course_id)` nếu chỉ một đăng ký cho mỗi cặp | Ngăn cùng quan hệ xuất hiện hai lần; thêm thời điểm/kỳ nếu nghiệp vụ cho phép nhiều lần đăng ký. |
| Multi-tenant có mã khách trùng giữa tenant | PK thay thế cùng `UNIQUE(tenant_id, customer_code)` | Bảo vệ phạm vi duy nhất thực tế và liên kết tenant. |
| Dữ liệu nhập từ nhiều đối tác | ID nội bộ và bảng ánh xạ `(source, external_id)` | Tránh xung đột định danh và hỗ trợ đối soát nguồn. |
| Kho dữ liệu giữ nhiều phiên bản khách hàng | Khóa thay thế riêng cho dòng chiều và mã nghiệp vụ chung | Phân biệt phiên bản lịch sử với thực thể nghiệp vụ. |

**Khóa ghép** không phải một phương án “kém hơn” khóa thay thế. Nếu bản chất bảng là một quan hệ kết hợp giữa hai thực thể và mỗi cặp chỉ được xuất hiện một lần, khóa ghép có thể biểu đạt quy tắc tự nhiên và rất rõ. Nhưng nếu một dòng quan hệ có vòng đời riêng, thường xuyên được tham chiếu hoặc phải tồn tại nhiều lần với cùng cặp, có thể thêm ID thay thế và đặt `UNIQUE` theo bộ thuộc tính phù hợp.

## 12. Những sai lầm thiết kế thường gặp

### 12.1. Chỉ đặt ID mà quên UNIQUE cho dữ liệu nghiệp vụ

~~~sql
-- Có PK kỹ thuật nhưng không chặn hai SKU giống nhau:
CREATE TABLE products_bad (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL
);
~~~

Hệ thống có thể có hai dòng cùng `sku`. Nếu mỗi SKU chỉ được cấp cho một sản phẩm, cần đặt `UNIQUE(sku)` hoặc `UNIQUE(catalog_id, sku)` theo đúng phạm vi.

### 12.2. Chọn email làm PK vì trông có vẻ duy nhất

Email có thể đổi, chưa được xác minh, được dùng chung trong một số nghiệp vụ hoặc có quy tắc chuẩn hóa phức tạp. Đưa email vào các khóa ngoại có thể khiến thay đổi email trở thành thay đổi định danh. Thường thuận lợi hơn khi giữ `customer_id` ổn định và quản lý email với ràng buộc riêng theo chính sách đăng nhập.

### 12.3. Dùng khóa tự nhiên không xác định phạm vi

Ví dụ `UNIQUE(sku)` toàn hệ thống khi SKU thực ra chỉ duy nhất **trong mỗi công ty**. Ràng buộc này quá chặt và sẽ từ chối dữ liệu hợp lệ. Ngược lại, bỏ phạm vi khỏi khóa sẽ làm gộp nhầm các thực thể khác nhau.

### 12.4. Dùng mã nghiệp vụ có thể tái sử dụng mà không lưu lịch sử

Một mã nhân viên có thể được cấp lại cho người mới nếu chính sách nhân sự cho phép. Nếu mã đó là khóa chính được dùng trong chứng từ cũ, việc tái sử dụng sẽ khiến đối chiếu lịch sử sai. Cần xác định chính sách **không tái sử dụng mã** hoặc dùng định danh bất biến cùng thông tin hiệu lực theo thời gian.

### 12.5. Hiểu nhầm ID tự tăng là thứ tự nghiệp vụ

Hai giao dịch đồng thời có thể được cấp ID theo thứ tự khác với thứ tự commit; ID bị bỏ qua không có nghĩa dữ liệu bị mất. Để phân tích thời gian, dùng các trường thời gian đúng ngữ nghĩa và quy tắc sắp xếp cụ thể. Với số chứng từ mang yêu cầu đặc biệt, xây dựng quy trình cấp số nghiệp vụ riêng.

### 12.6. Xem UUID như bảo mật mặc định

UUID có thể khó đoán hơn số tăng dần trong một số trường hợp, nhưng **không thay thế xác thực và phân quyền**. Một người có UUID của tài liệu vẫn phải được kiểm tra quyền trước khi đọc, sửa hoặc xóa tài liệu.

### 12.7. Cho rằng khóa chính thay thế tự động tối ưu mọi JOIN

Hiệu năng phụ thuộc kích thước kiểu dữ liệu, chỉ mục, phân bố giá trị, khối lượng bảng, phép lọc và kế hoạch thực thi. Dùng ID ngắn có thể giảm độ rộng khóa ngoại, nhưng nếu truy vấn luôn lọc theo mã nghiệp vụ vẫn cần chỉ mục phù hợp trên mã đó.

### 12.8. Thay khóa trong hệ đã có dữ liệu mà không kiểm tra tham chiếu

Khi chuyển từ khóa tự nhiên sang khóa thay thế, cần **ánh xạ đầy đủ** bản ghi gốc, bổ sung ID, tạo khóa ngoại mới, kiểm tra dữ liệu mồ côi và cập nhật các đường truy cập trong ứng dụng trước khi ngừng dùng cột tham chiếu cũ. Đây là một thay đổi lược đồ và dữ liệu có thể ảnh hưởng nhiều dịch vụ, không chỉ là thêm một cột.

## 13. Quy trình lựa chọn khóa cho một bảng mới

Có thể dùng các bước sau trong một phiên thiết kế:

1. **Xác định thực thể:** một dòng biểu diễn *một cái gì*? Một khách hàng, một phiên bản khách, một lần thanh toán, hay một lần thử thanh toán?
2. **Liệt kê khóa nghiệp vụ tiềm năng:** mã khách, SKU, mã đối tác, cặp tenant/mã, v.v.
3. **Kiểm chứng dữ liệu và hợp đồng:** duy nhất ở phạm vi nào, có NULL không, có đổi hoặc tái sử dụng không, nguồn nào cấp?
4. **Chọn khóa chính:** cân nhắc khóa tự nhiên nếu phù hợp; chọn ID thay thế khi cần định danh bất biến và liên kết ổn định.
5. **Bảo vệ các khóa nghiệp vụ:** đặt `NOT NULL`, `UNIQUE`, `CHECK` hoặc ràng buộc ghép khi cần; không bỏ qua chỉ vì đã có ID.
6. **Thiết kế khóa ngoại:** bảo đảm tham chiếu đúng thực thể **và phạm vi tenant/nguồn**; quyết định chính sách cập nhật và xóa.
7. **Thử các kịch bản vòng đời:** đổi email, đổi SKU, nhập dữ liệu trùng, gộp công ty, xóa/tái tạo, chuyển tenant, lịch sử mã và đồng bộ đối tác.
8. **Đánh giá triển khai:** kiểu `BIGINT` hay UUID, phát ID, chỉ mục, khả năng di trú, API, audit và chi phí truy vấn thực tế.

Nếu không thể trả lời chắc chắn các câu hỏi ở bước 3, **đừng biến một giả định về tính duy nhất thành khóa chính vĩnh viễn**. Có thể dùng khóa thay thế để giữ liên kết ổn định trong lúc xác định hợp đồng định danh nghiệp vụ, đồng thời không bỏ qua việc phát hiện trùng dữ liệu.

## 14. Tự kiểm tra

### Câu 1. Khóa tự nhiên hay khóa thay thế?

Một ứng dụng cho phép người dùng đổi email nhiều lần. Hai bảng `customers` và `orders` cần liên kết ổn định. Nên chọn email hay `customer_id` làm khóa chính của `customers`? Cần làm gì với email?

**Gợi ý đáp án:** `customer_id` thay thế thường thích hợp hơn làm khóa chính; email được lưu riêng và đặt các ràng buộc duy nhất/xác minh theo quy tắc đăng nhập. Đổi email không làm đổi khóa ngoại của các đơn hàng.

### Câu 2. Có ID là đủ chưa?

Bảng `products(product_id PRIMARY KEY, sku TEXT NOT NULL, name)` đang có hai dòng cùng `sku = 'A-10'`. Lược đồ có vi phạm ràng buộc khóa chính không? Nếu nghiệp vụ yêu cầu mỗi SKU là duy nhất trong một catalog, cần sửa gì?

**Đáp án:** không nhất thiết vi phạm khóa chính nếu mỗi `product_id` khác nhau. Cần xác định phạm vi catalog và thêm `UNIQUE(catalog_id, sku)` (hoặc `UNIQUE(sku)` nếu phạm vi toàn bảng), sau khi xử lý dữ liệu trùng.

### Câu 3. Chọn khóa ghép

Một bảng đăng ký lớp có `student_id`, `course_id`, `semester_id`. Mỗi sinh viên chỉ được có một dòng đăng ký cho cùng học phần **trong một học kỳ**, nhưng có thể học lại ở kỳ sau. Bộ thuộc tính nào phù hợp làm khóa nghiệp vụ?

**Đáp án:** `(student_id, course_id, semester_id)`. `(student_id, course_id)` quá chặt vì không cho phép học lại ở học kỳ khác.

### Câu 4. Định danh trong nhiều tenant

Hai tenant đều có khách mang mã `C001`. Vì sao `UNIQUE(customer_code)` là sai nếu mỗi tenant được phép tự đặt mã? Ràng buộc nào phù hợp?

**Đáp án:** cùng mã có thể hợp lệ ở hai tenant. Dùng `UNIQUE(tenant_id, customer_code)` và kiểm tra khóa ngoại không tham chiếu sai tenant.

### Câu 5. ID tự tăng và tính liên tục

Một giao dịch đã được cấp ID 105 nhưng bị rollback. Sau đó hệ thống tạo bản ghi có ID 106. Thiếu ID 105 có nghĩa là mất dữ liệu không?

**Đáp án:** không. Bộ cấp ID có thể tạo khoảng trống khi rollback hoặc thao tác thất bại. ID kỹ thuật không phải bộ đếm bản ghi đã commit hay số chứng từ liền mạch.

### Câu 6. Thay mã sản phẩm

Nếu `SKU` là khóa chính và được nhiều bảng tham chiếu, thay SKU có thể ảnh hưởng gì? Dùng `product_id` thay thế giúp gì?

**Gợi ý đáp án:** thay khóa chính có thể đòi hỏi xử lý các khóa ngoại và hệ thống bên ngoài; cập nhật dây chuyền nếu có cascade. Giữ `product_id` ổn định cho phép thay SKU mà vẫn giữ tham chiếu nội bộ.

### Câu 7. Nhập dữ liệu hai hệ thống

Hai hệ CRM đều có `customer_id = 100` nhưng là hai người khác nhau. Vì sao không thể gộp trực tiếp theo con số này? Hãy đề xuất cách nhận diện.

**Đáp án:** ID có phạm vi từng hệ thống, không duy nhất khi gộp. Lưu cặp `(source_system, source_customer_id)` và ánh xạ tới ID đích; áp dụng quy tắc nhận diện/đối soát để phát hiện khách thực sự trùng giữa các nguồn.

### Câu 8. Lịch sử khách hàng trong kho dữ liệu

Khách `CUS-101` chuyển từ SILVER sang GOLD; kho dữ liệu giữ hai phiên bản dòng chiều. Nên dùng một `customer_sk` hay hai giá trị khác nhau?

**Đáp án:** nếu mô hình chiều dùng SCD Type 2, mỗi phiên bản dòng chiều cần **một surrogate key riêng**; cùng mã khách nghiệp vụ `CUS-101` liên kết các phiên bản.

## 15. Ghi nhớ

1. **Khóa tự nhiên** có ý nghĩa nghiệp vụ; **khóa thay thế** là ID kỹ thuật. Một trong hai đều có thể là khóa chính nếu thỏa ràng buộc phù hợp.
2. **PRIMARY KEY** nhận diện duy nhất một dòng; **UNIQUE** giữ các quy tắc duy nhất khác; **FOREIGN KEY** bảo vệ liên kết giữa bảng. Chọn ID thay thế **không miễn** kiểm tra mã nghiệp vụ.
3. Muốn chọn khóa, cần làm rõ **tính duy nhất, tính ổn định, khả năng thiếu giá trị, phạm vi, khả năng tái sử dụng và độ nhạy cảm**.
4. **Khóa ghép** rất hữu ích khi tính duy nhất phụ thuộc nhiều thuộc tính; trong hệ multi-tenant, khóa hoặc ràng buộc tham chiếu phải thể hiện đúng phạm vi tenant.
5. **BIGINT/IDENTITY, UUID và mã phân tán** là các cơ chế tạo ID, mỗi cơ chế có đánh đổi về cấp phát, kích thước và chỉ mục; không dùng ID thay cho kiểm tra phân quyền hoặc quy tắc đối soát.
6. Khi dữ liệu thay đổi hoặc gộp nguồn, hãy bảo vệ **định danh ổn định và lịch sử mã**, đồng thời xác định rõ mỗi dòng biểu diễn **thực thể**, **sự kiện** hay **phiên bản lịch sử**.
