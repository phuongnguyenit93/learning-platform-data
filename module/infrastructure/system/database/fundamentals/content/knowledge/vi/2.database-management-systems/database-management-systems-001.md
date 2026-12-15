# DBMS là gì và chịu trách nhiệm cho những công việc nào?

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích **hệ quản trị cơ sở dữ liệu** (Database Management System — **DBMS**) là gì và phân biệt DBMS với cơ sở dữ liệu, ứng dụng và máy chủ lưu trữ.
- Nhận diện các trách nhiệm cốt lõi của DBMS: định nghĩa và truy vấn dữ liệu, bảo vệ tính toàn vẹn, điều phối giao dịch và truy cập đồng thời, lưu trữ, phục hồi và bảo mật.
- Phân biệt việc **DBMS cung cấp cơ chế** với việc **người thiết kế, lập trình viên và người vận hành sử dụng, cấu hình các cơ chế đó**.
- Diễn giải được cách DBMS tham gia vào một yêu cầu thực tế, chẳng hạn tạo đơn hàng mà không bán vượt quá số lượng tồn kho.

## 1. Vì sao hệ thống cần DBMS?

Giả sử một cửa hàng trực tuyến có hàng nghìn sản phẩm, hàng triệu đơn hàng và nhiều người mua cùng lúc. Nếu ứng dụng tự ghi các tệp dữ liệu, đội phát triển phải tự xử lý hàng loạt câu hỏi:

- Làm sao tìm nhanh đơn hàng của một khách theo ngày?
- Điều gì xảy ra nếu hai người cùng mua món hàng còn đúng một sản phẩm?
- Làm sao bảo đảm đơn hàng không tham chiếu đến khách hàng không tồn tại?
- Nếu mất điện ngay giữa lúc ghi đơn hàng, làm sao nhận biết và phục hồi trạng thái hợp lệ?
- Nhân viên chăm sóc khách hàng được xem thông tin nào, và ai được phép xóa dữ liệu?

**DBMS** là phần mềm quản lý dữ liệu có cấu trúc hoặc bán cấu trúc, cung cấp giao diện để ứng dụng và con người định nghĩa, truy cập, thay đổi và quản trị dữ liệu. DBMS xử lý nhiều vấn đề chung về **tính đúng đắn, hiệu năng, đồng thời, độ bền và an toàn** để từng ứng dụng không phải xây dựng mọi cơ chế từ đầu.

Trong phạm vi nền tảng cơ sở dữ liệu, có ba khái niệm cần tách biệt:

| Khái niệm | Bản chất | Ví dụ |
| --- | --- | --- |
| **Cơ sở dữ liệu** (database) | Tập hợp dữ liệu được tổ chức để lưu trữ và khai thác. | Các bảng khách hàng, đơn hàng, sản phẩm cùng dữ liệu bên trong. |
| **DBMS** | Phần mềm quản lý cơ sở dữ liệu và thực thi các thao tác trên dữ liệu. | PostgreSQL, MySQL, MongoDB, Redis. |
| **Ứng dụng** | Phần mềm thực hiện quy trình nghiệp vụ, sử dụng DBMS qua giao diện truy cập. | Website bán hàng, dịch vụ đặt đơn, ứng dụng quản lý kho. |

**Máy chủ cơ sở dữ liệu** thường chỉ máy hoặc tiến trình chạy DBMS; còn **dịch vụ cơ sở dữ liệu được quản lý** là cách triển khai mà nhà cung cấp hỗ trợ những công việc vận hành nhất định. Các thuật ngữ này liên quan nhưng không đồng nghĩa với DBMS.

Một kiến trúc đơn giản:

```mermaid
flowchart LR
    U["Người dùng"] --> A["Ứng dụng / API"]
    A -->|"SQL, lệnh truy vấn hoặc driver"| D["DBMS"]
    D --> S[("Dữ liệu, chỉ mục, metadata")]
    D --> L[("Nhật ký giao dịch / phục hồi")]
    O["Người quản trị / công cụ vận hành"] --> D
```

DBMS đứng giữa bên sử dụng dữ liệu và tầng lưu trữ. Ứng dụng gửi yêu cầu ở mức logic (ví dụ: “lấy đơn hàng của khách A”), còn DBMS tìm cách thực thi yêu cầu trên dữ liệu vật lý. Khả năng chi tiết phụ thuộc loại DBMS và cấu hình triển khai.

## 2. Bản đồ các trách nhiệm chính

| Nhóm trách nhiệm | DBMS thực hiện điều gì? | Tình huống minh họa |
| --- | --- | --- |
| **Định nghĩa cấu trúc và metadata** | Lưu định nghĩa bảng/collection, kiểu dữ liệu, quan hệ, chỉ mục và thông tin hệ thống. | Biết cột `email` thuộc bảng `khach_hang` và phải duy nhất. |
| **Truy cập và thay đổi dữ liệu** | Cung cấp API/ngôn ngữ truy vấn để thêm, đọc, sửa, xóa; xử lý và trả kết quả. | Tìm các đơn hàng mới nhất của một khách. |
| **Thực thi truy vấn hiệu quả** | Chọn kế hoạch truy vấn, sử dụng chỉ mục và cơ chế đọc/ghi phù hợp. | Lọc hàng triệu đơn hàng theo mã khách và thời gian. |
| **Toàn vẹn dữ liệu** | Kiểm tra các kiểu dữ liệu, khóa và ràng buộc đã khai báo. | Từ chối đơn hàng tham chiếu khách không tồn tại. |
| **Giao dịch** | Gom thao tác thành đơn vị thành công hoặc thất bại theo bảo đảm của hệ thống. | Trừ tồn kho và ghi đơn hàng cùng một giao dịch. |
| **Điều khiển đồng thời** | Điều phối các phiên đọc/ghi cùng lúc theo mức cô lập đã chọn. | Hai người cùng đặt mua sản phẩm tồn kho ít. |
| **Lưu trữ và phục hồi** | Quản lý trang/tệp dữ liệu, bộ nhớ đệm, nhật ký và cơ chế phục hồi khi lỗi. | Khôi phục trạng thái nhất quán sau sự cố tiến trình. |
| **Bảo mật và kiểm soát truy cập** | Xác thực, cấp quyền, giới hạn thao tác và hỗ trợ ghi log/kiểm toán tùy hệ. | Tài khoản báo cáo chỉ được đọc. |
| **Kết nối và khả năng vận hành** | Quản lý phiên kết nối, cung cấp thông tin trạng thái và công cụ quản trị. | Giám sát kết nối, phát hiện truy vấn chậm. |
| **Sẵn sàng và mở rộng** | Nhiều DBMS hỗ trợ sao chép, phân vùng, chuyển đổi dự phòng hoặc tích hợp giải pháp tương ứng. | Có bản sao để giảm thời gian gián đoạn dịch vụ. |

Các hàng trong bảng mô tả **nhóm khả năng**, không có nghĩa mọi DBMS đều cung cấp tất cả ở cùng mức độ. Chẳng hạn, cơ chế giao dịch và ràng buộc quan hệ của một hệ quản trị SQL có thể khác đáng kể một kho key–value.

## 3. Định nghĩa dữ liệu và bảo vệ cấu trúc

Với **hệ quản trị cơ sở dữ liệu quan hệ** (RDBMS), dữ liệu thường được biểu diễn bằng bảng gồm hàng và cột. DBMS lưu **lược đồ** (schema) và các **metadata** mô tả kiểu cột, khóa, ràng buộc và chỉ mục.

Ví dụ dưới đây dùng cú pháp theo phong cách PostgreSQL:

```sql
CREATE TABLE khach_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    ho_ten VARCHAR(100) NOT NULL
);

CREATE TABLE don_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    khach_hang_id BIGINT NOT NULL REFERENCES khach_hang(id),
    tong_tien NUMERIC(12, 2) NOT NULL CHECK (tong_tien >= 0),
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'moi'
        CHECK (trang_thai IN ('moi', 'da_thanh_toan', 'da_huy')),
    ngay_tao TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Những ràng buộc này có ý nghĩa cụ thể:

- `PRIMARY KEY` xác định duy nhất một hàng trong bảng.
- `NOT NULL` không cho phép thiếu giá trị tại cột bắt buộc.
- `UNIQUE` ngăn trùng các giá trị thuộc phạm vi ràng buộc, ở đây là email.
- `REFERENCES` tạo **khóa ngoại** để ngăn đơn hàng tham chiếu đến khách hàng không tồn tại.
- `CHECK` kiểm tra điều kiện miền giá trị, ví dụ tổng tiền không âm và trạng thái chỉ thuộc tập cho phép.
- `DEFAULT` cung cấp giá trị mặc định khi câu lệnh không chỉ định cột.

DBMS kiểm tra các ràng buộc đã được khai báo khi dữ liệu thay đổi. Tuy nhiên, **DBMS không tự suy ra mọi quy tắc nghiệp vụ**: điều kiện “chỉ hoàn tiền trong 30 ngày” chẳng hạn phải được thiết kế và thực thi bằng cơ chế thích hợp ở ứng dụng và/hoặc cơ sở dữ liệu.

Lược đồ còn giúp các chương sau bàn về khóa, phụ thuộc dữ liệu, chuẩn hóa và cách tổ chức bảng để giảm trùng lặp. Việc **chọn mô hình dữ liệu và định nghĩa ràng buộc đúng** vẫn là trách nhiệm của người thiết kế; DBMS bảo vệ những gì đã được cấu hình.

## 4. Truy vấn và xử lý dữ liệu

DBMS cung cấp ngôn ngữ truy vấn hoặc API để thực hiện các thao tác thường gọi là **CRUD**: Create (tạo), Read (đọc), Update (cập nhật), Delete (xóa). Với RDBMS, SQL là giao diện phổ biến; với hệ phi quan hệ, thao tác có thể sử dụng truy vấn tài liệu, lệnh key–value hoặc ngôn ngữ truy vấn đồ thị.

Ví dụ, xem đơn hàng của một khách hàng:

```sql
SELECT kh.email, dh.id, dh.tong_tien, dh.ngay_tao
FROM don_hang AS dh
JOIN khach_hang AS kh ON kh.id = dh.khach_hang_id
WHERE kh.email = 'lan@example.com'
ORDER BY dh.ngay_tao DESC;
```

Về mặt khái niệm, DBMS phải phân tích câu lệnh, kiểm tra tên bảng/cột và quyền truy cập, chọn **kế hoạch thực thi**, đọc dữ liệu rồi trả về tập kết quả. **Bộ tối ưu truy vấn** (query optimizer) của nhiều RDBMS so sánh các phương án như quét bảng, dùng chỉ mục hay cách nối bảng dựa trên thống kê và chi phí ước tính.

Nếu truy vấn theo khách hàng và ngày tạo xuất hiện thường xuyên, ta có thể tạo chỉ mục:

```sql
CREATE INDEX idx_don_hang_khach_ngay
    ON don_hang (khach_hang_id, ngay_tao);
```

Chỉ mục là cấu trúc hỗ trợ truy xuất dữ liệu theo một số điều kiện nhanh hơn trong nhiều trường hợp. Đổi lại, chỉ mục dùng thêm dung lượng và làm phát sinh công việc khi thêm, sửa, xóa dữ liệu. **Có chỉ mục không bảo đảm DBMS luôn dùng nó hoặc mọi truy vấn đều nhanh**; phải dựa vào truy vấn thực tế, độ chọn lọc, kế hoạch thực thi và số liệu đo được.

## 5. Giao dịch, ACID và truy cập đồng thời

Một **giao dịch** (transaction) là nhóm thao tác được DBMS xử lý theo những bảo đảm nhất định. Với các RDBMS hỗ trợ giao dịch ACID, bốn tính chất thường được mô tả như sau:

| Tính chất | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Atomicity — Tính nguyên tử** | Các thay đổi trong giao dịch được chấp nhận như một đơn vị; khi giao dịch thất bại, các thay đổi chưa cam kết được hoàn tác. | Không lưu nửa chừng thao tác tạo đơn và cập nhật tồn kho. |
| **Consistency — Tính nhất quán** | Giao dịch hợp lệ chuyển cơ sở dữ liệu từ trạng thái thỏa ràng buộc được thiết lập sang trạng thái tiếp tục thỏa ràng buộc đó. | Không phá vỡ khóa ngoại hoặc `CHECK` đã khai báo. |
| **Isolation — Tính cô lập** | Các giao dịch đồng thời được nhìn thấy và ảnh hưởng lẫn nhau theo **mức cô lập** đã cấu hình. | Quy định một giao dịch nhìn thấy những cập nhật nào từ giao dịch khác. |
| **Durability — Tính bền vững** | Khi DBMS xác nhận `COMMIT` thành công, thay đổi được giữ bền vững theo bảo đảm và cấu hình lưu trữ của hệ thống. | Đơn đã cam kết vẫn tồn tại sau khi tiến trình khởi động lại. |

**Ví dụ chống bán vượt tồn kho.** Giả sử bảng `san_pham` có cột `ton_kho` kiểu số nguyên không âm. Khi khách mua một sản phẩm, ứng dụng có thể dùng thao tác cập nhật có điều kiện:

```sql
BEGIN;

UPDATE san_pham
SET ton_kho = ton_kho - 1
WHERE id = 101 AND ton_kho >= 1
RETURNING ton_kho;

-- Ứng dụng kiểm tra số hàng được cập nhật:
-- 0 hàng: ROLLBACK và báo hết hàng.
-- 1 hàng: tiếp tục INSERT đơn hàng/chi tiết đơn, rồi COMMIT.
```

Câu lệnh cập nhật có điều kiện giúp việc **kiểm tra và trừ tồn kho xảy ra trong cùng một thao tác ghi**, tránh kiểu sai phổ biến “đọc thấy còn hàng, sau đó mới trừ” ở hai lệnh độc lập. Để **toàn bộ quy trình** đúng đắn, ứng dụng vẫn phải kiểm tra số hàng tác động, ghi đủ các bảng liên quan và quyết định `COMMIT` hoặc `ROLLBACK`. Trong thực tế còn phải tính tới xử lý lỗi, thử lại giao dịch và việc tránh tạo đơn trùng khi yêu cầu được gửi lại.

Khi nhiều kết nối truy cập cùng dữ liệu, DBMS dùng các cơ chế như **khóa** (locking), **kiểm soát phiên bản đa phiên bản** (MVCC) hoặc cơ chế đồng thời khác. Mức cô lập thường gặp gồm Read Committed, Repeatable Read và Serializable, nhưng ngữ nghĩa chi tiết thay đổi theo sản phẩm. **ACID không có nghĩa mọi phiên truy cập luôn hành xử như chạy tuần tự**: mức cô lập mặc định có thể cho phép một số bất thường, vì vậy cần chọn mức phù hợp với yêu cầu nghiệp vụ.

## 6. Lưu trữ, nhật ký và khôi phục

DBMS tổ chức dữ liệu trên bộ nhớ và thiết bị lưu trữ: bố trí tệp/trang dữ liệu, quản lý bộ nhớ đệm (buffer/cache), duy trì chỉ mục, cập nhật metadata và ghi các thông tin cần thiết để phục hồi. Lập trình viên thường thao tác với hàng, tài liệu hoặc khóa logic thay vì tự quyết định mỗi bản ghi nằm ở vị trí vật lý nào.

Nhiều RDBMS dùng **write-ahead log (WAL)** hoặc nhật ký tương đương: ghi thông tin cần thiết về thay đổi vào log theo quy tắc thích hợp trước khi các trang dữ liệu tương ứng được ghi hoàn tất. Khi gặp sự cố, DBMS có thể dùng log và các cơ chế phục hồi của mình để khôi phục trạng thái nhất quán, tùy theo những giao dịch đã cam kết.

Cần phân biệt rõ ba việc:

| Cơ chế | Mục đích chính | Không thay thế cho |
| --- | --- | --- |
| **Crash recovery** | Đưa cơ sở dữ liệu về trạng thái nhất quán sau khi tiến trình/máy gặp lỗi. | Bản sao lưu khi dữ liệu bị xóa nhầm hoặc hỏng nghiêm trọng. |
| **Backup và restore** | Tạo bản sao có thể phục hồi tại thời điểm hoặc khoảng thời gian xác định; có thể kết hợp log để khôi phục theo mốc thời gian. | Thiết kế sẵn sàng cao và xử lý tức thời mọi sự cố. |
| **Replication** | Duy trì bản sao dữ liệu ở một hay nhiều nơi để phục vụ sẵn sàng, đọc phân tán hoặc các mục tiêu khác. | Backup độc lập; lỗi/xóa nhầm có thể được sao chép sang bản sao. |

DBMS **cung cấp khả năng và công cụ**, nhưng người vận hành phải quyết định lịch sao lưu, nơi lưu bản sao, quyền truy cập, thời gian giữ dữ liệu và thử nghiệm khôi phục. Hai chỉ số thường dùng là **RPO** (lượng dữ liệu tối đa chấp nhận mất tính theo thời gian) và **RTO** (thời gian khôi phục dịch vụ mục tiêu). Chọn cấu hình ghi log, sao lưu và sao chép phải căn cứ vào các mục tiêu này.

## 7. Bảo mật, kết nối và quản trị vận hành

DBMS là một điểm kiểm soát quan trọng vì nhiều ứng dụng và người dùng có thể cùng truy cập một kho dữ liệu. Các khả năng thường gặp gồm:

- **Xác thực**: xác định tài khoản hoặc danh tính kết nối.
- **Phân quyền**: cấp quyền đọc, ghi, thay đổi cấu trúc hay quản trị ở phạm vi được hỗ trợ (cơ sở dữ liệu, bảng, cột, hàng, ...).
- **Bảo vệ dữ liệu**: hỗ trợ kết nối mã hóa, tích hợp mã hóa lưu trữ hoặc các cơ chế liên quan; phạm vi triển khai tùy DBMS và hạ tầng.
- **Ghi log và kiểm toán**: cung cấp nhật ký hoạt động, truy vấn, sự kiện hoặc tích hợp hệ thống giám sát khi được cấu hình.
- **Quản lý kết nối và phiên**: cho phép nhiều client truy cập qua giao thức/driver, kiểm soát giới hạn kết nối và tài nguyên.
- **Công cụ bảo trì và chẩn đoán**: hỗ trợ thống kê, kiểm tra kế hoạch truy vấn, theo dõi truy vấn chậm, khóa, tài nguyên và tình trạng lưu trữ.

Ví dụ phân quyền tối thiểu trong PostgreSQL (tài khoản `bao_cao` được tạo riêng từ trước):

```sql
GRANT CONNECT ON DATABASE cua_hang TO bao_cao;
GRANT USAGE ON SCHEMA public TO bao_cao;
GRANT SELECT ON TABLE khach_hang, don_hang TO bao_cao;
```

Các lệnh trên chỉ minh họa **cấp một số quyền đọc**, không tự chứng minh tài khoản hoàn toàn chỉ đọc: quyền đã có trước đó, quyền kế thừa, quyền trên đối tượng khác và chính sách bảo mật đều cần được rà soát. Ứng dụng cũng phải xử lý bí mật kết nối an toàn, chống SQL injection bằng truy vấn tham số hóa và kiểm tra quyền nghiệp vụ của người dùng cuối. DBMS không thể tự biết nhân viên nào được phép xem đơn của khách nào nếu quy tắc ấy chưa được thiết kế.

Trong vận hành, DBMS có thể hỗ trợ sao chép dữ liệu, chuyển đổi dự phòng và phân vùng, nhưng **khả năng sẵn sàng thực tế thuộc cả kiến trúc**: mạng, lưu trữ, ứng dụng, quy trình chuyển đổi dự phòng và việc kiểm thử đều ảnh hưởng kết quả.

## 8. DBMS quan hệ và phi quan hệ có cùng vai trò không?

Mục tiêu chung là **quản lý dữ liệu đáng tin cậy và cung cấp cách truy cập phù hợp**, nhưng mô hình và bảo đảm có thể khác nhau:

| Nhóm hệ quản trị | Mô hình điển hình | Điểm cần lưu ý |
| --- | --- | --- |
| **Quan hệ (RDBMS)** | Bảng, hàng, cột, khóa, quan hệ; thường dùng SQL. | Mạnh về JOIN, ràng buộc quan hệ và giao dịch nhiều bảng; ví dụ PostgreSQL, MySQL. |
| **Tài liệu (document)** | Tài liệu JSON/BSON hoặc cấu trúc tương tự. | Lược đồ linh hoạt hơn, thường phù hợp dữ liệu dạng tài liệu; giao dịch và kiểm tra schema tùy sản phẩm/cấu hình, ví dụ MongoDB. |
| **Key–value** | Khóa ánh xạ tới giá trị. | Truy cập theo khóa rất trực tiếp; chức năng truy vấn, độ bền và giao dịch tùy hệ, ví dụ Redis. |
| **Đồ thị (graph)** | Đỉnh, cạnh và các thuộc tính/quan hệ. | Tối ưu cách biểu diễn và truy vấn quan hệ liên kết nhiều bước; ví dụ Neo4j. |

Không nên suy ra rằng **phi quan hệ thì không có giao dịch**, hoặc **quan hệ thì luôn chậm**: đặc tính phải kiểm tra trên từng sản phẩm, phiên bản, cấu hình và tải thực tế. Chọn DBMS dựa vào cấu trúc dữ liệu, kiểu truy vấn, yêu cầu nhất quán, quy mô, độ sẵn sàng và năng lực vận hành của nhóm.

## 9. Ranh giới trách nhiệm: DBMS, ứng dụng và người vận hành

Một nhầm lẫn thường gặp là xem DBMS như hệ thống “tự giải quyết mọi vấn đề liên quan đến dữ liệu”. Thực tế, trách nhiệm được phân chia:

| Tình huống | DBMS hỗ trợ/đảm bảo | Phần việc còn lại |
| --- | --- | --- |
| Không cho đơn hàng tham chiếu khách không tồn tại | Thực thi `FOREIGN KEY` khi được định nghĩa. | Người thiết kế tạo quan hệ và xác định cách xử lý xóa khách. |
| Không cho bán sản phẩm hết hàng | Giao dịch, thao tác ghi có điều kiện, khóa và ràng buộc. | Ứng dụng xây dựng quy trình đặt hàng, xử lý hết hàng, retry/idempotency. |
| Truy vấn danh sách đơn hàng nhanh | Chỉ mục, bộ tối ưu, bộ nhớ đệm và công cụ phân tích. | Nhóm kỹ thuật thiết kế truy vấn, chỉ mục và đo hiệu năng. |
| Giữ dữ liệu sau sự cố | Nhật ký, cơ chế phục hồi và các bảo đảm bền vững được cấu hình. | Nhóm vận hành tổ chức backup, giám sát, thử restore, lập phương án dự phòng. |
| Chỉ người được phép mới xem dữ liệu | Tài khoản, vai trò, GRANT/REVOKE và các cơ chế bảo mật được cấu hình. | Ứng dụng xác thực người dùng cuối, ánh xạ quyền nghiệp vụ, bảo vệ thông tin kết nối. |

### Tình huống tổng hợp: hai khách mua món hàng cuối cùng

1. Hai yêu cầu đặt hàng đi vào **dịch vụ bán hàng**, nơi kiểm tra tài khoản, quy tắc mua hàng và dữ liệu đầu vào.
2. Mỗi yêu cầu mở một **giao dịch** tới DBMS; ứng dụng phát lệnh cập nhật tồn kho có điều kiện.
3. DBMS điều phối hai thao tác ghi đồng thời theo cơ chế của hệ, bảo đảm cập nhật không vượt qua điều kiện và ràng buộc áp dụng.
4. Yêu cầu cập nhật thành công tạo các bản ghi đơn hàng có khóa ngoại hợp lệ rồi `COMMIT`. Yêu cầu không cập nhật được hàng nào thì `ROLLBACK` và trả về thông báo hết hàng.
5. DBMS quản lý dữ liệu bền vững sau commit theo cấu hình; hệ thống giám sát và sao lưu do nhóm vận hành tổ chức giúp đáp ứng mục tiêu phục hồi.

Điểm mấu chốt là **cơ chế DBMS kết hợp với cách ứng dụng sử dụng cơ chế đó** mới tạo ra hành vi nghiệp vụ đúng. Chỉ tạo một bảng sản phẩm có cột tồn kho chưa đủ để ngăn bán vượt.

## 10. Những ngộ nhận cần tránh

- **“DBMS chỉ là nơi lưu file.”** Ngoài lưu trữ, DBMS còn xử lý truy vấn, ràng buộc, giao dịch, đồng thời và bảo mật.
- **“Dùng DBMS rồi thì dữ liệu tự đúng.”** DBMS chỉ thực thi các quy tắc đã được thiết kế và các bảo đảm mà sản phẩm cung cấp; dữ liệu sai về mặt nghiệp vụ vẫn có thể thỏa mọi `CHECK`.
- **“Có giao dịch thì không còn lỗi đồng thời.”** Phải thiết kế đúng các thao tác, chọn mức cô lập phù hợp và xử lý xung đột/thử lại khi cần.
- **“Có bản sao (replica) là đã có backup.”** Replica có thể nhận cả thay đổi ngoài ý muốn; cần bản sao lưu và thử khôi phục độc lập.
- **“Cứ tạo nhiều chỉ mục thì ứng dụng nhanh hơn.”** Chỉ mục tiêu tốn lưu trữ, chi phí ghi và có thể không được trình tối ưu lựa chọn.

## Tổng kết

DBMS là phần mềm trung tâm trong kiến trúc dữ liệu, giúp ứng dụng **định nghĩa, lưu, truy vấn và thay đổi dữ liệu theo các bảo đảm có thể kiểm soát**. Với nền tảng cơ sở dữ liệu, những trụ cột cần ghi nhớ là **mô hình và ràng buộc dữ liệu; truy vấn và chỉ mục; giao dịch và điều khiển đồng thời; nhật ký, phục hồi; bảo mật và vận hành**.

Các nội dung về thiết kế bảng, khóa, chuẩn hóa, SQL, ACID, mức cô lập, chỉ mục và lựa chọn giữa hệ quan hệ/phi quan hệ ở các bài tiếp theo đều phát triển từ các trách nhiệm này. Khi đánh giá bất kỳ DBMS nào, hãy hỏi: **hệ quản trị cung cấp những bảo đảm nào, cần cấu hình gì, và ứng dụng phải làm phần việc nào để đáp ứng nghiệp vụ?**
