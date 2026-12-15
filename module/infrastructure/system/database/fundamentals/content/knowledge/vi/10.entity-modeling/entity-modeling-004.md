# Thuộc tính đơn, thuộc tính phức hợp, đa trị và dẫn xuất

Khi bắt đầu thiết kế cơ sở dữ liệu, ta thường nhận được những mô tả nghiệp vụ như: “Mỗi học viên có mã định danh, họ tên, địa chỉ, nhiều số điện thoại và tuổi; mỗi đơn hàng có tổng tiền”. Nếu coi mọi mục trong câu đó là **một cột** của **một bảng**, thiết kế có thể nhanh chóng gặp vấn đề: địa chỉ cần tìm theo thành phố, số điện thoại có thể nhiều hơn một, còn tuổi và tổng tiền thay đổi theo dữ liệu nguồn.

Trong **mô hình thực thể–liên kết (Entity–Relationship, ER)**, thuộc tính mô tả một đặc điểm của thực thể hoặc của một mối liên kết. Phân loại thuộc tính giúp trả lời những câu hỏi trước khi triển khai SQL:

- Thuộc tính có thể chia thành các thành phần có ý nghĩa riêng hay không?
- Mỗi thực thể có **một** hay **nhiều** giá trị của thuộc tính?
- Giá trị được cung cấp/lưu độc lập hay **tính từ dữ liệu khác**?
- Nếu cần bảo vệ tính đúng đắn và truy vấn hiệu quả, dữ liệu sẽ chuyển thành cột, bảng hoặc phép tính như thế nào?

Bài thuộc chương **Mô hình thực thể** của **DATABASE_FUNDAMENTALS**. Nội dung đặt việc nhận diện thuộc tính trong bối cảnh rộng hơn của DBMS, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục và nguyên tắc vận hành dữ liệu. Ví dụ thực hành dùng **PostgreSQL**, nhưng **khái niệm ER** không phụ thuộc riêng PostgreSQL.

## 1. Thực thể và thuộc tính: phân biệt trước khi chia loại

Một **thực thể (entity)** là một đối tượng hoặc sự việc có thể được nhận diện trong phạm vi nghiệp vụ: học viên, khóa học, đơn hàng, dòng đơn hàng. Một **loại thực thể (entity type)** mô tả tập những thực thể cùng loại; mỗi thực thể cụ thể có các giá trị thuộc tính riêng.

Ví dụ loại thực thể **Học viên**:

| Thuộc tính nghiệp vụ | Giá trị minh họa |
| --- | --- |
| Mã học viên | `1001` |
| Tên hiển thị | `"An"` |
| Ngày sinh | `2003-10-20` |
| Địa chỉ liên hệ | Số 12, phường X, Hà Nội, mã bưu chính… |
| Số điện thoại liên hệ | `+84901234567` và `+84987654321` |
| Tuổi tại ngày được hỏi | Được tính theo ngày sinh và mốc thời gian |

Sáu dòng trông như sáu “thuộc tính”, nhưng cấu trúc khác nhau. `learner_id` là một giá trị đơn; địa chỉ có nhiều thành phần; số điện thoại có thể có nhiều giá trị; tuổi phụ thuộc thời điểm tính.

Trong mô hình ER, **thuộc tính** không đồng nghĩa tuyệt đối với **cột SQL**:

- Một thuộc tính khái niệm có thể ánh xạ thành **nhiều cột**.
- Một thuộc tính có nhiều giá trị có thể ánh xạ thành **một bảng liên quan**.
- Một thuộc tính dẫn xuất có thể **không cần cột lưu trữ**.
- Một thuộc tính được lưu thành một cột JSON/array trong một DBMS cụ thể **không làm thay đổi** câu hỏi khái niệm rằng nó là đơn, phức hợp hay đa trị.

### Bốn loại cần học

| Loại | Câu hỏi nhận diện | Ví dụ |
| --- | --- | --- |
| **Thuộc tính đơn / đơn giản (simple attribute)** | Với nhu cầu của mô hình hiện tại, có cần phân rã thành phần nhỏ hơn có ý nghĩa không? | `learner_id`, `date_of_birth` |
| **Thuộc tính phức hợp (composite attribute)** | Có những thành phần con mang ý nghĩa nghiệp vụ riêng không? | `address = (street, ward, city, postal_code)` |
| **Thuộc tính đa trị (multivalued attribute)** | Một thực thể có thể có **nhiều giá trị** cho thuộc tính này không? | Nhiều số điện thoại, nhiều kỹ năng |
| **Thuộc tính dẫn xuất (derived attribute)** | Có thể tính giá trị từ một hoặc nhiều thuộc tính/quan hệ khác không? | Tuổi từ ngày sinh và ngày hiện tại, tổng tiền từ dòng đơn |

**Các trục phân loại không hoàn toàn loại trừ nhau.** Một thuộc tính có thể vừa phức hợp vừa đa trị: “những địa chỉ giao hàng” là một **tập nhiều địa chỉ**, và mỗi địa chỉ lại gồm số nhà, đường, thành phố. Một giá trị dẫn xuất cũng có thể trả về cấu trúc hoặc tập giá trị nếu nghiệp vụ định nghĩa như vậy. Đừng hiểu bốn tên gọi là bốn kiểu dữ liệu SQL cố định.

## 2. Thuộc tính đơn: “đơn giản” phụ thuộc cách sử dụng

**Thuộc tính đơn (simple attribute)** là thuộc tính được xem như một đơn vị không cần phân rã thêm trong **mô hình khái niệm đang xét**.

Ví dụ:

- `learner_id`: mã định danh được xử lý như một giá trị.
- `date_of_birth`: một ngày theo kiểu ngày của DBMS.
- `is_active`: trạng thái đúng/sai đã được định nghĩa.
- `course_code`: mã khóa học được sử dụng như một giá trị nguyên vẹn.

Một số chuỗi vẫn có nhiều ký tự, và một ngày có ngày–tháng–năm, nhưng như vậy **không tự động khiến chúng là thuộc tính phức hợp**. Nếu hệ thống chỉ so sánh, lưu, kiểm tra hay hiển thị một mã như đơn vị hoàn chỉnh, mô hình có thể xem nó là đơn.

Ví dụ, `date_of_birth` trên PostgreSQL nên có kiểu `DATE` vì DBMS biết kiểm tra lịch, sắp xếp ngày và tính toán ngày. Không cần tách nó thành `birth_day`, `birth_month` và `birth_year` chỉ vì giá trị ngày có ba thành phần. Ngược lại, nếu nghiệp vụ thực sự có “chỉ biết tháng và năm sinh nhưng không biết ngày”, mô hình dữ liệu có thể phải thay đổi để biểu diễn **độ chính xác không đầy đủ** một cách trung thực.

### “Đơn” không đồng nghĩa “đơn trị”

Hai câu hỏi khác nhau:

1. **Đơn giản hay phức hợp?** Cần chia một giá trị thành các thành phần có nghĩa không?
2. **Đơn trị hay đa trị?** Có bao nhiêu giá trị của thuộc tính ứng với một thực thể?

Một số điện thoại có thể được xem như **thuộc tính đơn** (không cần tách mã quốc gia, vùng và số trong mô hình cụ thể) nhưng **tập số điện thoại của một học viên** vẫn là **thuộc tính đa trị**.

| Tình huống | Về cấu trúc giá trị | Về số lượng giá trị |
| --- | --- | --- |
| Một mã học viên | Đơn | Đơn trị |
| Một địa chỉ hiện tại, cần tách thành phố | Phức hợp | Đơn trị trong mô hình này |
| Nhiều số điện thoại, mỗi số được xử lý nguyên vẹn | Đơn | Đa trị |
| Nhiều địa chỉ giao hàng, mỗi địa chỉ có thành phần | Phức hợp | Đa trị |

Việc phân loại phải dựa trên **câu hỏi của hệ thống**. Không có danh sách thuộc tính đơn tuyệt đối cho mọi ứng dụng.

## 3. Thuộc tính phức hợp: một giá trị có nhiều thành phần ý nghĩa

**Thuộc tính phức hợp (composite attribute)** là thuộc tính có thể phân thành các thuộc tính con có ý nghĩa độc lập đối với nghiệp vụ.

Ví dụ địa chỉ liên hệ:

```text
address
├── street_address  : số nhà, tên đường
├── ward            : phường/xã
├── city            : tỉnh/thành phố
└── postal_code     : mã bưu chính, nếu có
```

Một bản ghi có một địa chỉ nhưng khi tìm học viên theo thành phố, hệ thống cần dùng riêng `city`. Khi in nhãn bưu phẩm, hệ thống có thể ghép những thành phần thích hợp thành một dòng hoặc nhiều dòng.

### 3.1. Vì sao không luôn lưu địa chỉ thành một chuỗi?

Giả sử lưu:

```text
"12 Nguyễn Trãi, phường X, Hà Nội, 100000"
```

Một truy vấn tìm “mọi học viên ở Hà Nội” sẽ phải dựa trên tìm chuỗi hay phân tích văn bản; dễ gặp cách viết tên khác nhau, dấu câu, thứ tự thành phần hoặc mã địa phương thay đổi. Nếu nghiệp vụ có bộ lọc theo địa phương, nên cân nhắc lưu những phần cần tìm dưới dạng cột có cấu trúc rõ.

Tuy nhiên, **không phải mọi địa chỉ đều bắt buộc tách thành đúng bốn phần**. Địa chỉ nhiều quốc gia có cấu trúc khác nhau; ở một số nơi số nhà/tên đường không phù hợp. Mô hình cần theo phạm vi hệ thống, khả năng mở rộng và quy tắc xác thực cụ thể.

### 3.2. Ví dụ một thuộc tính phức hợp khác

Trong hệ thống thanh toán, có thể xem `money` như một cặp:

```text
amount = 120000.00
currency = "VND"
```

Nếu hệ thống hỗ trợ nhiều loại tiền, **giá trị tiền có thể cần cả phần số và đơn vị tiền tệ** để tránh cộng nhầm 100 USD với 100 VND. Khi đó `money` có thể là thuộc tính phức hợp ở tầng khái niệm, rồi ánh xạ thành `amount NUMERIC` và `currency CHAR(3)`.

Khác với ví dụ địa chỉ, đây là một lựa chọn mô hình cụ thể. Không nên nhầm thuộc tính phức hợp với **khóa chính ghép (composite primary key)**: một bên là cách chia nghĩa của thuộc tính; bên kia là tập một hoặc nhiều cột dùng để định danh hàng.

### 3.3. Thuộc tính phức hợp có thể lồng nhau

Ví dụ:

```text
contact_information
├── address
│   ├── street
│   ├── city
│   └── postal_code
└── preferred_contact
    ├── channel
    └── time_window
```

Không có quy tắc cứng rằng phải dừng ở đúng một cấp. Nhưng mỗi cấp được thêm cần phục vụ **nghĩa nghiệp vụ hoặc nhu cầu truy vấn**; tránh chia thành hàng chục thành phần không được ứng dụng sử dụng.

## 4. Thuộc tính đa trị: một thực thể có nhiều giá trị cùng loại

**Thuộc tính đa trị (multivalued attribute)** xuất hiện khi **một thực thể có thể gắn với nhiều giá trị** của cùng một đặc điểm.

Ví dụ:

- Một học viên có **0, 1 hoặc nhiều số điện thoại**.
- Một giảng viên có **nhiều chuyên môn**.
- Một sản phẩm có **nhiều ảnh**.
- Một hồ sơ có **nhiều địa chỉ giao hàng**.

Nếu lưu số điện thoại trong một chuỗi:

```text
learner_id | phone_numbers
-----------+--------------------------------
1001       | "+84901234567,+84987654321"
```

ta gặp những bất tiện:

1. Muốn tìm đúng một số phải phân tách chuỗi, xử lý dấu phẩy và chuẩn hóa cách viết.
2. Không dễ khai báo khóa duy nhất **cho từng số thuộc từng học viên**.
3. Cập nhật một phần tử có thể cần đọc–sửa–ghi toàn bộ chuỗi.
4. Các trường đi kèm như `phone_type`, `is_verified`, `verified_at` không có nơi biểu diễn tốt cho **từng số**.
5. Không thể dễ dàng dùng khóa ngoại đến từng số như một hàng độc lập.

**Thiết kế quan hệ phổ biến** là tách thuộc tính đa trị thành **một bảng con**:

```text
LEARNERS
learner_id | display_name
-----------+-------------
1001       | An

LEARNER_PHONES
learner_id | phone_e164   | phone_type
-----------+--------------+-----------
1001       | +84901234567 | mobile
1001       | +84987654321 | work
```

Bây giờ mỗi số là một hàng có thể được kiểm tra, cập nhật và truy vấn riêng. Khóa ghép `(learner_id, phone_e164)` có thể ngăn cùng một số được ghi hai lần cho **cùng học viên**, đồng thời vẫn cho phép hai học viên dùng chung số nếu nghiệp vụ cho phép.

### 4.1. “Nhiều số” có phải quan hệ nhiều–nhiều?

Không nhất thiết. Với thuộc tính **số điện thoại liên hệ**, ta có thể mô hình hóa thành bảng con vì đây là giá trị của học viên, chưa chắc là thực thể độc lập. Với **kỹ năng** có tên và danh mục dùng chung, có thể có thực thể `skills` và quan hệ nhiều–nhiều `learner_skills`; khi đó bài toán không đơn giản chỉ là lưu chuỗi đa trị.

Nên hỏi:

- Mỗi giá trị có **định danh/vòng đời độc lập** không?
- Có thông tin và quy tắc chung về giá trị không?
- Nhiều thực thể có cần tham chiếu đến cùng một giá trị không?
- Có cần kiểm soát tính duy nhất, trạng thái, khoảng thời gian hiệu lực của **mối liên kết** không?

Một danh sách đa trị có thể được chuyển thành bảng con chứa giá trị, hoặc thành **thực thể riêng + bảng nối** tùy ngữ nghĩa.

### 4.2. “Không có số điện thoại” thể hiện thế nào?

Nếu học viên chưa cung cấp số, **không cần một hàng `learner_phones` có `phone_e164 = NULL`**. Có thể đơn giản là **không có hàng con nào**.

Điểm khác nhau:

- `learners` vẫn có một hàng cho học viên.
- Bảng `learner_phones` có **0 hàng liên quan**.
- Khi thống kê, `COUNT` trên các hàng con cho kết quả 0; khi `LEFT JOIN` có thể xuất hiện một hàng kết quả có các cột bên phải là `NULL` để giữ học viên.

Việc số lượng hàng liên quan bằng 0 không đồng nhất hoàn toàn với một giá trị thuộc tính đơn bằng SQL `NULL`. Chúng là hai cách biểu diễn hai cấu trúc khác nhau.

## 5. Thuộc tính dẫn xuất: giá trị được tính thay vì nhập độc lập

**Thuộc tính dẫn xuất (derived attribute)** là thuộc tính được xác định từ những dữ liệu khác dựa trên một quy tắc tính.

Ví dụ:

| Thuộc tính dẫn xuất | Dữ liệu nguồn | Quy tắc |
| --- | --- | --- |
| Tuổi tại thời điểm xem | Ngày sinh, ngày đánh giá | Số năm tròn theo quy ước tuổi |
| Tổng một dòng đơn | Số lượng, đơn giá tại thời điểm mua | `quantity × unit_price` |
| Tổng đơn hàng | Các dòng đơn hợp lệ | `SUM(line_total)` |
| Số điện thoại của học viên | Hàng trong `learner_phones` | `COUNT(*)` theo học viên |
| Số bài đã hoàn thành | Những bản ghi tiến độ | Đếm theo điều kiện hoàn thành |

Điểm cốt lõi: **không yêu cầu người dùng nhập hoặc cập nhật độc lập một kết quả vốn có thể tính lại**. Nếu vừa lưu `date_of_birth` vừa cho phép cập nhật `age_years` bằng tay, hai giá trị có thể mâu thuẫn sau sinh nhật hoặc do nhập sai.

### 5.1. Tuổi không chỉ phụ thuộc ngày sinh

Ta có thể viết:

```text
age_years = f(date_of_birth, reference_date, birthday_rule)
```

Trong đó `reference_date` là **ngày dùng để tính**; nếu ngày đánh giá thay đổi, tuổi có thể đổi mà dữ liệu ngày sinh không hề thay đổi. Định nghĩa tuổi theo ngày sinh ngày 29/2 trong năm không nhuận có thể phụ thuộc quy tắc nghiệp vụ/pháp lý; hãy mô tả rõ nếu việc tính tuổi dùng để xác định quyền lợi hoặc điều kiện pháp lý.

Với PostgreSQL, biểu thức minh họa cho tuổi theo số năm tròn ở thời điểm truy vấn:

```sql
SELECT
    learner_id,
    display_name,
    date_of_birth,
    EXTRACT(YEAR FROM age(CURRENT_DATE, date_of_birth))::INTEGER
        AS age_years
FROM learners
ORDER BY learner_id;
```

`CURRENT_DATE` phụ thuộc thời điểm chạy truy vấn (và ngữ cảnh phiên/múi giờ), nên đây là giá trị **dẫn xuất động**; nó không phải một cột nhất thiết phải lưu. Nếu `date_of_birth IS NULL`, biểu thức cũng cho `NULL` thay vì tự suy đoán tuổi.

### 5.2. Tổng tiền dòng đơn: dẫn xuất từ cùng một hàng

Nếu bảng lưu `quantity` và `unit_price`, tổng tiền dòng:

```text
line_total = quantity × unit_price
```

Ta có thể tính trong một `SELECT`; hoặc ở một số DBMS, khai báo **generated/computed column**. Đây là trường hợp thuận tiện vì biểu thức phụ thuộc **các cột cùng một hàng** và không phụ thuộc ngày hiện tại.

### 5.3. Tổng đơn: dẫn xuất từ nhiều hàng

Tổng của một đơn có thể là:

```text
order_total(order_id) = SUM(line_total của mọi dòng thuộc order_id)
```

Khác với tổng dòng, tổng đơn phụ thuộc **nhiều hàng liên quan**. Một cột sinh tự động thông thường của PostgreSQL **không thể trực tiếp dùng subquery/tổng hợp từ bảng khác** trong biểu thức generated column. Lựa chọn thường gặp là:

- Tính tổng bằng `SELECT ... GROUP BY` khi cần.
- Tạo **view** chứa truy vấn tổng hợp.
- Dùng bảng tổng hợp lưu sẵn/materialized view khi nhu cầu đọc và tải lớn biện minh được; có chính sách cập nhật/refresh và bảo vệ tính nhất quán.

Không nên mặc định “thuộc tính dẫn xuất” đồng nghĩa “phải luôn tính lại” hoặc “phải luôn lưu sẵn”. **Dẫn xuất mô tả nguồn gốc logic; có lưu kết quả hay không là quyết định triển khai.**

## 6. Nhìn các loại thuộc tính trên sơ đồ ER

Trong ký pháp **Chen ER** cổ điển, thường dùng:

- **Hình elip đơn:** thuộc tính thông thường.
- **Một elip cha nối các elip con:** thuộc tính phức hợp.
- **Elip hai nét (double oval):** thuộc tính đa trị.
- **Elip nét đứt:** thuộc tính dẫn xuất.
- **Gạch dưới tên thuộc tính:** thuộc tính khóa/định danh trong sơ đồ theo quy ước tương ứng.

Không phải mọi công cụ ERD sử dụng ký pháp Chen. Nhiều công cụ dùng **Crow's Foot** hoặc ký pháp bảng: thuộc tính đa trị được thể hiện **bằng quan hệ một–nhiều**, còn thuộc tính dẫn xuất có thể được ghi chú hoặc biểu diễn bằng view/generated column.

Sơ đồ logic dưới đây ưu tiên **quan hệ giữa khái niệm**, không cố tái hiện chính xác nét elip của Chen trong Mermaid:

```mermaid
flowchart LR
    L["HỌC VIÊN"] --- ID(["learner_id: đơn / định danh"])
    L --- N(["display_name: đơn"])
    L --- DOB(["date_of_birth: đơn"])
    L --- ADDR(["address: phức hợp"])
    ADDR --- STREET(["street"])
    ADDR --- WARD(["ward"])
    ADDR --- CITY(["city"])
    ADDR --- POST(["postal_code"])
    L --- PHONES(["phone_numbers: đa trị"])
    L -. "suy từ DOB + ngày đánh giá" .-> AGE(["age_years: dẫn xuất"])
```

Một sơ đồ ER khác có thể **không vẽ `age_years` thành cột lưu trữ**, nhưng vẫn ghi nó như một thuộc tính nghiệp vụ để các bên thống nhất cách tính.

### Bản đồ từ ER sang thiết kế SQL

```mermaid
flowchart TD
    ER["Mô hình ER: HỌC VIÊN"] --> S["Thuộc tính đơn"]
    ER --> C["Thuộc tính phức hợp"]
    ER --> M["Thuộc tính đa trị"]
    ER --> D["Thuộc tính dẫn xuất"]
    S --> SC["Cột có kiểu phù hợp"]
    C --> CC["Các cột thành phần<br/>hoặc cấu trúc riêng khi cần"]
    M --> MT["Bảng con và FK<br/>hoặc bảng nối cho thực thể độc lập"]
    D --> V["Biểu thức truy vấn / VIEW<br/>hoặc kết quả duy trì có kiểm soát"]
```

Đây là **đường ánh xạ thường gặp**, không phải luật bắt buộc cho mọi hệ quản trị. RDBMS có kiểu cấu trúc/array/JSON; một tài liệu NoSQL có thể nhúng mảng hoặc object. Trước khi chọn cách lưu, cần xét **mẫu truy vấn, ràng buộc, số lượng phần tử, đồng thời và yêu cầu phân tích**.

## 7. Thực hành ánh xạ ER sang PostgreSQL

Ta sẽ triển khai một mô hình đơn giản gồm:

- `learners`: một hàng cho mỗi học viên; các thuộc tính đơn và thành phần của địa chỉ.
- `learner_phones`: nhiều hàng số điện thoại theo học viên.
- `orders`: đơn đặt hàng thuộc học viên.
- `order_items`: dòng hàng của đơn, có tổng dòng là thuộc tính dẫn xuất.

Các lệnh dưới đây dành cho **PostgreSQL 12+** trong môi trường thực hành trống, không có các bảng cùng tên.

### 7.1. Thuộc tính đơn và phức hợp thành cột

```sql
CREATE TABLE learners (
    learner_id     BIGINT PRIMARY KEY,
    display_name   TEXT NOT NULL
                   CHECK (btrim(display_name) <> ''),
    date_of_birth  DATE,
    street_address TEXT,
    ward           TEXT,
    city           TEXT,
    postal_code    TEXT
);
```

Quyết định thiết kế:

1. `learner_id` là thuộc tính đơn dùng làm **khóa chính**. `PRIMARY KEY` đảm bảo duy nhất và không `NULL`.
2. `display_name` là một trường văn bản. Ta không buộc tách họ/tên vì bài toán minh họa chỉ cần **tên hiển thị nguyên vẹn**; thứ tự, cấu trúc họ tên khác nhau theo văn hóa.
3. `date_of_birth` dùng kiểu `DATE`, không lưu như chuỗi tự do; cho phép `NULL` nếu chưa có ngày sinh.
4. Thuộc tính khái niệm `address` được trải thành bốn **cột thành phần** vì cần tìm kiếm theo thành phố và xử lý mã bưu chính. `postal_code` lưu `TEXT` để không mất số 0 ở đầu và vì có thể chứa chữ tùy quốc gia.
5. Ở bản thiết kế này, **một học viên có tối đa một địa chỉ liên hệ** qua các cột trên. Nếu cần nhiều địa chỉ, phải đổi sang mô hình đa trị ở phần sau.

Đây là cách ánh xạ từ mô hình ER sang quan hệ; **một thuộc tính phức hợp không bắt buộc phải trở thành cột JSON**.

### 7.2. Thuộc tính đa trị thành bảng con

```sql
CREATE TABLE learner_phones (
    learner_id BIGINT NOT NULL
               REFERENCES learners(learner_id)
               ON DELETE CASCADE,
    phone_e164 TEXT NOT NULL,
    phone_type TEXT NOT NULL DEFAULT 'other'
               CHECK (phone_type IN ('mobile', 'home', 'work', 'other')),
    PRIMARY KEY (learner_id, phone_e164),
    CONSTRAINT phone_format_example
        CHECK (phone_e164 ~ '^\+[1-9][0-9]{1,14}$')
);
```

Các ràng buộc ở đây có ý nghĩa rõ:

- `learner_id` là **khóa ngoại** về `learners`; không thể ghi số cho một học viên không tồn tại.
- Mỗi cặp `(learner_id, phone_e164)` phải duy nhất. Nếu một học viên có hai loại điện thoại, lưu hai hàng.
- `phone_type` được giới hạn trong tập giá trị đã chọn.
- `phone_format_example` là **kiểm tra cú pháp minh họa** cho chuỗi gần dạng E.164, không chứng minh số thực sự tồn tại, đã được xác minh hay thuộc người học.
- `ON DELETE CASCADE` tự xóa các số điện thoại khi hàng học viên bị xóa. Đây là **chính sách nghiệp vụ cần cân nhắc**; hệ có yêu cầu giữ lịch sử có thể chọn cấm xóa hoặc lưu dữ liệu theo cơ chế khác.

Khóa ghép ở bảng con **không có nghĩa thuộc tính số điện thoại là thuộc tính phức hợp**. Nó chỉ là một lựa chọn định danh **mỗi giá trị số gắn với một học viên**.

### 7.3. Thuộc tính dẫn xuất từ các cột cùng hàng

```sql
CREATE TABLE orders (
    order_id     BIGINT PRIMARY KEY,
    learner_id   BIGINT NOT NULL
                 REFERENCES learners(learner_id),
    ordered_on   DATE NOT NULL
);

CREATE TABLE order_items (
    order_id   BIGINT NOT NULL
               REFERENCES orders(order_id)
               ON DELETE CASCADE,
    line_no    INTEGER NOT NULL CHECK (line_no > 0),
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    line_total NUMERIC(18, 2)
               GENERATED ALWAYS AS (quantity * unit_price) STORED,
    PRIMARY KEY (order_id, line_no)
);
```

`line_total` có nguồn gốc từ `quantity × unit_price`, nên về mặt ER đó là **thuộc tính dẫn xuất**. Trong ví dụ PostgreSQL, ta chọn cách lưu giá trị được DBMS tính bằng **stored generated column**:

- Không chèn hoặc cập nhật tùy ý một `line_total` khác công thức.
- Khi `quantity` hoặc `unit_price` thay đổi qua một lệnh ghi hợp lệ, DBMS tính lại `line_total` tương ứng.
- Biểu thức này chỉ tham chiếu cột cùng hàng và dùng phép toán thích hợp cho generated column.
- `NUMERIC` giúp tính tiền thập phân cố định theo quy tắc của kiểu số; không dùng số thực nhị phân `FLOAT` để lưu số tiền nghiệp vụ khi cần độ chính xác thập phân.

**Lưu ý:** generated column là **quyết định cài đặt**, không phải định nghĩa của mọi thuộc tính dẫn xuất. PostgreSQL phiên bản mới có thêm tùy chọn và quy tắc riêng; ví dụ chọn `STORED` để dễ quan sát. Nếu công thức tính tiền còn gồm chiết khấu, thuế hay tỉ giá, phải mô hình hóa rõ nguồn dữ liệu, thời điểm áp dụng và quy tắc làm tròn.

### 7.4. Nhập dữ liệu mẫu

```sql
INSERT INTO learners (
    learner_id, display_name, date_of_birth,
    street_address, ward, city, postal_code
) VALUES
    (1001, 'An', DATE '2003-10-20',
     '12 Nguyễn Trãi', 'Phường X', 'Hà Nội', '100000'),
    (1002, 'Bình', NULL, NULL, NULL, NULL, NULL);

INSERT INTO learner_phones (learner_id, phone_e164, phone_type)
VALUES
    (1001, '+84901234567', 'mobile'),
    (1001, '+84987654321', 'work');

INSERT INTO orders (order_id, learner_id, ordered_on)
VALUES
    (501, 1001, DATE '2026-12-01'),
    (502, 1002, DATE '2026-12-03');

INSERT INTO order_items (
    order_id, line_no, quantity, unit_price
) VALUES
    (501, 1, 2, 100000.00),
    (501, 2, 1,  50000.00),
    (502, 1, 3,  40000.00);
```

Ta có:

| Học viên | Ngày sinh | Số điện thoại | Địa chỉ |
| --- | --- | ---: | --- |
| An (1001) | 20/10/2003 | 2 | Có thành phần địa chỉ |
| Bình (1002) | `NULL` | 0 | Chưa cung cấp |

Dữ liệu đơn hàng:

| Đơn | Dòng | Số lượng | Đơn giá | `line_total` được tính |
| ---: | ---: | ---: | ---: | ---: |
| 501 | 1 | 2 | 100.000 | 200.000 |
| 501 | 2 | 1 | 50.000 | 50.000 |
| 502 | 1 | 3 | 40.000 | 120.000 |

Khi chạy `INSERT`, ứng dụng **không cần gửi `line_total`** vì DBMS tạo giá trị từ biểu thức đã khai báo.

## 8. Truy vấn dữ liệu theo đúng bản chất từng loại thuộc tính

### 8.1. Thuộc tính đơn: chọn trực tiếp cột

```sql
SELECT learner_id, display_name, date_of_birth
FROM learners
ORDER BY learner_id;
```

Mỗi hàng trả về một bộ giá trị của ba cột; `date_of_birth` có thể `NULL`. Ràng buộc cột có nhiệm vụ bảo đảm những yêu cầu đã khai báo, chứ không tự quyết định thông tin nào là bắt buộc cho mọi nghiệp vụ.

### 8.2. Thuộc tính phức hợp: truy vấn thành phần có ý nghĩa

```sql
SELECT learner_id, display_name, street_address, city, postal_code
FROM learners
WHERE city = 'Hà Nội'
ORDER BY learner_id;
```

Truy vấn lấy An nhờ cột `city` riêng. Nếu muốn hiển thị địa chỉ nguyên vẹn, ứng dụng có thể kết hợp các phần và xử lý trường còn thiếu:

```sql
SELECT
    learner_id,
    concat_ws(', ', street_address, ward, city, postal_code)
        AS address_display
FROM learners
ORDER BY learner_id;
```

`concat_ws` của PostgreSQL bỏ qua đối số SQL `NULL` và nối những phần có mặt bằng dấu phẩy. Tuy nhiên, nó không kiểm tra tính hợp lệ về địa lý hoặc tự xác định đúng thứ tự địa chỉ của mọi quốc gia. Đừng dùng chuỗi hiển thị này làm **khóa định danh duy nhất** của địa chỉ.

### 8.3. Thuộc tính đa trị: một–nhiều hàng qua `JOIN`

```sql
SELECT
    l.learner_id,
    l.display_name,
    p.phone_e164,
    p.phone_type
FROM learners AS l
LEFT JOIN learner_phones AS p
    ON p.learner_id = l.learner_id
ORDER BY l.learner_id, p.phone_e164;
```

Từ dữ liệu mẫu, An xuất hiện **hai hàng kết quả** vì có hai số; Bình vẫn xuất hiện nhờ `LEFT JOIN`, với các cột phía số điện thoại là `NULL`.

Việc An xuất hiện hai lần **không có nghĩa có hai hàng An trong bảng `learners`**. Đây là hiệu ứng khi ghép quan hệ một–nhiều. Nếu ứng dụng mong “mỗi học viên một dòng”, cần chọn phép tổng hợp hoặc phương pháp trình bày khác.

### 8.4. Đếm các giá trị đa trị

```sql
SELECT
    l.learner_id,
    l.display_name,
    COUNT(p.phone_e164) AS phone_count
FROM learners AS l
LEFT JOIN learner_phones AS p
    ON p.learner_id = l.learner_id
GROUP BY l.learner_id, l.display_name
ORDER BY l.learner_id;
```

Kết quả:

| `learner_id` | `display_name` | `phone_count` |
| ---: | --- | ---: |
| 1001 | An | 2 |
| 1002 | Bình | 0 |

**Không dùng `COUNT(*)` một cách máy móc ở truy vấn này**: sau `LEFT JOIN`, Bình có một hàng kết quả do phần nối rỗng được điền `NULL`; `COUNT(*)` sẽ đếm hàng đó thành 1. `COUNT(p.phone_e164)` chỉ đếm những số không `NULL`, phản ánh số bản ghi con.

### 8.5. Tuổi dẫn xuất tại thời điểm đọc

```sql
SELECT
    learner_id,
    display_name,
    date_of_birth,
    EXTRACT(YEAR FROM age(CURRENT_DATE, date_of_birth))::INTEGER
        AS age_years
FROM learners
ORDER BY learner_id;
```

Tuổi của An phụ thuộc ngày chạy lệnh. Tuổi của Bình là `NULL` vì chưa có ngày sinh. **Không cần gán tuổi bằng 0** hoặc một giá trị giả để tránh `NULL`; nếu thiếu ngày sinh thì không đủ dữ liệu để tính.

### 8.6. Tổng tiền dẫn xuất từ nhiều dòng đơn

```sql
SELECT
    o.order_id,
    SUM(oi.line_total) AS order_total
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
```

Kết quả:

| `order_id` | `order_total` |
| ---: | ---: |
| 501 | 250.000 |
| 502 | 120.000 |

Ở đây, `order_total` là **kết quả dẫn xuất** của `GROUP BY`. Ta chưa tạo cột `order_total` trong bảng `orders`; nó chỉ tồn tại trong kết quả truy vấn.

Nếu cần hiển thị cả đơn chưa có dòng hàng, dùng `LEFT JOIN` và định nghĩa rõ tổng khi không có dòng. Ví dụ `COALESCE(SUM(oi.line_total), 0)` quy định tổng đơn rỗng là 0 cho màn hình thống kê; đó là **quy tắc nghiệp vụ**, không phải sự thật rằng mọi tổng trong SQL mặc định bằng 0.

## 9. View cho thuộc tính dẫn xuất và cách dùng lại

Nếu nhiều API cần tổng số điện thoại và tuổi của học viên, có thể đặt biểu thức trong một **view**. PostgreSQL view thông thường lưu **định nghĩa truy vấn**, không duy trì một bảng riêng chứa kết quả mới nhất của mọi lần tính.

```sql
CREATE VIEW learner_summary AS
SELECT
    l.learner_id,
    l.display_name,
    EXTRACT(YEAR FROM age(CURRENT_DATE, l.date_of_birth))::INTEGER
        AS age_years,
    COALESCE(p.phone_count, 0) AS phone_count
FROM learners AS l
LEFT JOIN (
    SELECT learner_id, COUNT(*) AS phone_count
    FROM learner_phones
    GROUP BY learner_id
) AS p
    ON p.learner_id = l.learner_id;
```

Dùng lại:

```sql
SELECT learner_id, display_name, age_years, phone_count
FROM learner_summary
ORDER BY learner_id;
```

`age_years` và `phone_count` đều là giá trị dẫn xuất, nhưng **nguồn tính khác nhau**: tuổi dựa vào ngày sinh và thời gian truy vấn; số điện thoại đếm các hàng liên quan.

### Tại sao không lưu `age_years` bằng generated column?

Với PostgreSQL, biểu thức generated column có những hạn chế, trong đó yêu cầu về tính bất biến (*immutability*) đối với biểu thức; `CURRENT_DATE` thay đổi theo thời gian nên **không phù hợp** làm biểu thức sinh cột lưu bằng cách dùng trực tiếp. Hơn nữa, giá trị tuổi sẽ cũ đi khi tới sinh nhật dù không có thao tác ghi nào vào hàng.

Do đó:

- `line_total`: có thể tính và lưu tự động vì chỉ phụ thuộc cột **trong cùng hàng** với biểu thức phù hợp.
- `age_years`: thường nên tính khi đọc với ngày đánh giá đã xác định.
- `phone_count` và `order_total`: phụ thuộc **nhiều hàng**, nên thường dùng truy vấn tổng hợp/view hoặc cơ chế duy trì kết quả riêng nếu cần.

### Materialized view và dữ liệu có thể cũ

Một **materialized view** có thể lưu kết quả đã tính cho mục đích đọc nhanh, nhưng không đồng nghĩa dữ liệu sẽ được cập nhật ngay sau mỗi `INSERT`/`DELETE`. Trên PostgreSQL cần quản lý việc làm mới (*refresh*) theo cơ chế tương ứng.

Nếu ứng dụng dùng tổng tiền đơn hàng để tính phí, đối soát hay quyết định trạng thái thanh toán, phải xem xét **mức nhất quán cần thiết và thời điểm các dòng hàng được thay đổi**. Không dùng một bản tổng hợp có thể cũ làm nguồn sự thật cho giao dịch mà không có cơ chế kiểm soát phù hợp.

## 10. Thuộc tính phức hợp và đa trị kết hợp: nhiều địa chỉ giao hàng

Ví dụ một học viên có thể có **nhiều địa chỉ giao hàng**, và mỗi địa chỉ lại gồm các phần:

```text
delivery_addresses (đa trị)
├── address 1 (phức hợp)
│   ├── street
│   ├── city
│   └── postal_code
└── address 2 (phức hợp)
    ├── street
    ├── city
    └── postal_code
```

Nếu mô hình ban đầu dùng các cột `street_address`, `city`, `postal_code` trong `learners`, nó chỉ biểu diễn **một nhóm thành phần**. Khi nhu cầu thêm nhiều địa chỉ xuất hiện, một hướng mô hình quan hệ là:

```sql
CREATE TABLE learner_delivery_addresses (
    address_id BIGINT PRIMARY KEY,
    learner_id BIGINT NOT NULL
               REFERENCES learners(learner_id),
    label      TEXT NOT NULL,
    street     TEXT NOT NULL,
    city       TEXT NOT NULL,
    postal_code TEXT,
    CONSTRAINT address_label_not_blank
        CHECK (btrim(label) <> ''),
    CONSTRAINT address_city_not_blank
        CHECK (btrim(city) <> '')
);

CREATE INDEX idx_addresses_by_learner
ON learner_delivery_addresses (learner_id);
```

Thiết kế cho phép nhiều địa chỉ mỗi học viên, mỗi địa chỉ có định danh, tên gợi nhớ và các thành phần. Khóa ngoại giữ địa chỉ không trỏ về học viên không tồn tại; chỉ mục hỗ trợ lấy danh sách địa chỉ của một học viên.

Nếu mỗi học viên chỉ được có **một địa chỉ mặc định**, cần mô hình `is_default` và một ràng buộc duy nhất có điều kiện phù hợp, hoặc mô hình chỉ định `default_address_id` theo cách bảo đảm tham chiếu cùng học viên. **Một cột boolean `is_default` đơn lẻ không tự ngăn hai hàng cùng đánh dấu mặc định**.

### Tách giá trị hay tạo thực thể?

Địa chỉ giao hàng thường có:

- ID hoặc mã tham chiếu riêng.
- Trạng thái (đã xác minh/chưa xác minh).
- Thời điểm hiệu lực và lịch sử.
- Người nhận, hướng dẫn giao hàng.
- Có thể được đơn hàng tham chiếu hoặc được lưu snapshot tại thời điểm đặt đơn.

Khi những yêu cầu này xuất hiện, mô hình hóa mỗi địa chỉ như một **thực thể có vòng đời riêng** thường sáng rõ hơn việc xem nó chỉ là một chuỗi đa trị.

## 11. So sánh cách lưu thuộc tính đa trị: bảng con, array và JSON

PostgreSQL và một số DBMS cung cấp kiểu `ARRAY` hoặc JSON. Ví dụ thay vì bảng `learner_phones` có thể lưu:

```text
phones = ["+84901234567", "+84987654321"]
```

Điều này có thể tiện khi luôn đọc/ghi **toàn bộ danh sách nhỏ** cùng một thực thể. Nhưng cần phân tích hệ quả.

| Tiêu chí | Bảng con `learner_phones` | Mảng/JSON chứa danh sách |
| --- | --- | --- |
| Mỗi số có thêm trường `phone_type`, xác minh, thời gian hiệu lực | Dễ biểu diễn bằng cột trong mỗi hàng | Phải thiết kế object/phần tử và validation bên trong |
| Ngăn số trùng trong một học viên | Khóa ghép `(learner_id, phone_e164)` | Cần logic/ràng buộc riêng, tùy DBMS |
| Tìm người có một số điện thoại | Có thể tạo chỉ mục theo `phone_e164` | Cần toán tử/index tương ứng, phụ thuộc DBMS |
| Liên kết số với thực thể khác | Quan hệ/cột FK dễ xem xét | FK đến phần tử riêng thường khó hoặc không có |
| Thêm/xóa một số | Thao tác trên một hàng | Có thể cập nhật cả giá trị cột theo cơ chế lưu trữ |
| Đọc danh sách nhỏ kèm học viên | Cần JOIN hoặc truy vấn hai lần | Có thể đọc một hàng |
| Kiểm soát số lượng rất lớn | Thường dễ phân trang và quản lý riêng | Mảng/tài liệu lớn có chi phí và giới hạn riêng |

Không có quy tắc “mảng/JSON luôn sai” hoặc “bảng con luôn nhanh”. Nhưng trong môn nền tảng quan hệ, **bảng con là ánh xạ tự nhiên cho thuộc tính đa trị khi cần khóa, ràng buộc, truy vấn từng phần tử và cập nhật độc lập**.

### 1NF và từ “nguyên tử”

**Dạng chuẩn thứ nhất (1NF)** thường được dạy là mỗi ô chứa một giá trị phù hợp với miền thuộc tính, không lưu danh sách các giá trị lặp trong một cột văn bản. Theo cách thực hành cơ sở dữ liệu quan hệ, tách thuộc tính đa trị thành bảng con giúp tránh nhóm lặp và thao tác khó trên chuỗi ghép.

Tuy nhiên, **“nguyên tử” phụ thuộc mô hình và miền giá trị được định nghĩa**: các DBMS hiện đại có kiểu dữ liệu cấu trúc như array/JSON, và khái niệm 1NF có các cách diễn giải khác nhau trong tài liệu. Vì vậy không nên kết luận máy móc rằng *bất cứ cột JSON nào cũng vi phạm 1NF*. Hãy đánh giá điều quan trọng hơn: **ta cần quản lý từng phần tử như một giá trị có khóa, ràng buộc và truy vấn riêng hay không?**

## 12. Ràng buộc toàn vẹn: loại thuộc tính kéo theo cách bảo vệ

Phân loại thuộc tính không dừng ở việc vẽ sơ đồ. Nó giúp chọn nơi đặt ràng buộc:

| Loại | Vấn đề cần kiểm tra | Ví dụ bảo vệ |
| --- | --- | --- |
| Đơn | Kiểu, miền giá trị, có bắt buộc không, có duy nhất không | `DATE`, `NOT NULL`, `CHECK`, `PRIMARY KEY` |
| Phức hợp | Thành phần nào có thể thiếu, quy tắc giữa các phần | `city NOT NULL` khi đã có địa chỉ, kiểm tra mã bưu chính theo quốc gia |
| Đa trị | Số lượng phần tử, giá trị trùng, FK tới chủ sở hữu | Bảng con, `PRIMARY KEY (learner_id, phone_e164)`, `FOREIGN KEY` |
| Dẫn xuất | Công thức đúng, thời điểm tính, thay đổi nguồn | `SELECT`, generated column, view hoặc cơ chế duy trì có kiểm soát |

### 12.1. Điều kiện bắt buộc có thể phụ thuộc nhóm thuộc tính

Trong bảng `learners`, ta cho phép cả bốn cột địa chỉ `NULL` vì một học viên có thể chưa khai báo địa chỉ. Nếu yêu cầu là “đã nhập địa chỉ thì phải có `street_address` và `city`”, có thể thêm ràng buộc phù hợp, chẳng hạn:

```sql
-- Minh họa quy tắc gắn với mô hình hiện có.
ALTER TABLE learners
ADD CONSTRAINT address_requires_city_and_street
CHECK (
    (
        street_address IS NULL
        AND ward IS NULL
        AND city IS NULL
        AND postal_code IS NULL
    )
    OR
    (
        street_address IS NOT NULL
        AND city IS NOT NULL
        AND btrim(street_address) <> ''
        AND btrim(city) <> ''
    )
);
```

Điều kiện này cho phép **toàn bộ địa chỉ vắng mặt**, hoặc yêu cầu có cả đường và thành phố khi bất kỳ thành phần địa chỉ nào xuất hiện. `ward` và `postal_code` là tùy chọn trong nhánh có địa chỉ.

Đây chỉ là **quy tắc ví dụ**, không phải cấu trúc địa chỉ hợp pháp cho mọi quốc gia. Trước khi thêm vào bảng dữ liệu thật, phải kiểm tra hàng cũ có vi phạm và thống nhất với ứng dụng.

### 12.2. Ràng buộc dữ liệu dẫn xuất

Nếu lưu `line_total` là generated column, ứng dụng không có quyền nhập một tổng khác công thức. Nhưng điều đó không bảo đảm mọi nghiệp vụ về **thuế, giảm giá, hoàn tiền, số dư** đều đúng. Những giá trị như vậy có thể cần quy tắc tính rõ hơn và giao dịch điều phối giữa nhiều bảng.

Nếu lưu một **tổng đơn** được cập nhật bằng ứng dụng, một thao tác sửa dòng hàng có thể quên cập nhật tổng. Khi đó xuất hiện **bất thường cập nhật**, một trong những lý do cần cân nhắc chỉ lưu dữ liệu cơ sở và dẫn xuất khi đọc hoặc dùng cơ chế duy trì tổng phù hợp.

### 12.3. Thao tác đồng thời lên các giá trị đa trị

Với bảng `learner_phones`, hai yêu cầu cùng thêm một số điện thoại cho cùng học viên có thể xảy ra đồng thời. Khóa chính `(learner_id, phone_e164)` cho DBMS một ràng buộc **tính duy nhất** để phân xử; chỉ kiểm tra “chưa có số” ở ứng dụng trước khi thêm không đủ, vì hai giao dịch có thể cùng nhìn thấy chưa tồn tại.

Một yêu cầu “tối đa ba số điện thoại mỗi học viên” lại là **ràng buộc đếm nhiều hàng**. Nó không được bảo đảm chỉ bằng một `CHECK` theo từng hàng. Cần thiết kế transaction/khóa hoặc cơ chế điều phối thích hợp, rồi thử ca cạnh tranh. Ràng buộc dữ liệu đa trị có thể liên quan **toàn tập hàng con**, không chỉ một ô.

## 13. Khóa và chỉ mục: đừng nhầm cấu trúc thuộc tính với khóa

### 13.1. Thuộc tính đơn có thể là khóa, nhưng không phải luôn vậy

`learner_id` được chọn làm khóa chính vì có thể định danh từng học viên. `display_name` cũng là thuộc tính đơn, nhưng nhiều người có thể cùng tên, nên không tự phù hợp làm khóa chính.

### 13.2. Thuộc tính phức hợp không tự tạo khóa ghép

Địa chỉ có bốn thành phần không đồng nghĩa `(street, ward, city, postal_code)` sẽ duy nhất. Hai học viên có thể ở cùng một địa chỉ. Khóa ghép là quyết định **định danh**, phải dựa trên quy tắc duy nhất của thực thể, không dựa trên việc một thuộc tính có nhiều phần.

### 13.3. Bảng cho thuộc tính đa trị cần khóa thích hợp

`learner_phones` dùng `PRIMARY KEY (learner_id, phone_e164)` để ngăn lặp một số trong cùng học viên. Nếu mỗi số được phép xuất hiện nhiều lần theo lịch sử hiệu lực, có thể dùng khóa hàng riêng `phone_record_id` cùng một ràng buộc không chồng khoảng thời gian hoặc chính sách lịch sử; chỉ thay khóa khi nghiệp vụ yêu cầu.

### 13.4. Thuộc tính dẫn xuất không mặc nhiên có chỉ mục

`age_years` trong view phụ thuộc thời gian; một chỉ mục B-tree thường trên một cột tuổi lưu thủ công sẽ đòi hỏi quy trình cập nhật mỗi khi tuổi đổi. Nếu truy vấn thường lọc theo nhóm tuổi, có thể chuyển điều kiện sang **khoảng ngày sinh** được tính từ ngày tham chiếu, hoặc có giải pháp tiền tính với lịch cập nhật và kiểm chứng phù hợp. Quy tắc so sánh các mốc ngày phải được xác định rõ, đặc biệt với sinh nhật 29/2.

Ví dụ tạo chỉ mục phục vụ truy vấn tìm theo thành phố hoặc số điện thoại:

```sql
CREATE INDEX idx_learners_city
ON learners (city);

CREATE INDEX idx_phones_phone_e164
ON learner_phones (phone_e164);
```

**Không phải cứ có thuộc tính mới là thêm chỉ mục.** Chỉ mục tăng chi phí ghi và dung lượng; hãy dùng `EXPLAIN` và dữ liệu đủ lớn để xác minh truy vấn thực sự hưởng lợi.

## 14. Vòng đời dữ liệu và thay đổi mô hình

Một thiết kế có thể hợp lý lúc đầu nhưng cần thay đổi khi nghiệp vụ phát triển.

### Tình huống A: từ một số điện thoại sang nhiều số

**Thiết kế ban đầu:** `learners.phone_e164` là một cột đơn trị.

**Yêu cầu mới:** mỗi người có tối đa nhiều số, mỗi số có trạng thái xác minh.

**Hướng đổi:** tạo `learner_phones`, chuyển các giá trị cũ sang bảng con, thay API đọc/ghi, đặt khóa và ràng buộc. Cần xử lý dữ liệu trùng, định dạng số và hành vi nếu chuyển đổi thất bại giữa chừng.

### Tình huống B: từ địa chỉ một dòng sang địa chỉ có phần

**Thiết kế ban đầu:** `learners.address_text` lưu nguyên chuỗi.

**Yêu cầu mới:** lọc người học theo thành phố.

**Hướng đổi:** định nghĩa các phần địa chỉ, chọn chiến lược phân tích dữ liệu cũ và xác minh; không tự suy thành phố từ văn bản tự do nếu kết quả có thể sai. Có thể giữ bản gốc trong giai đoạn chuyển đổi để đối chiếu.

### Tình huống C: từ tổng tiền tính khi đọc sang tổng tiền lưu sẵn

**Thiết kế ban đầu:** `SUM(order_items.line_total)` mỗi lần cần.

**Yêu cầu mới:** màn hình điều hành đọc tổng rất thường xuyên, số dòng lớn và chi phí truy vấn cao.

**Hướng đổi:** đánh giá view, materialized view hoặc bảng tổng hợp có cơ chế duy trì; quyết định **mức độ mới** chấp nhận được, cách cập nhật khi dòng hàng thay đổi, cách đối soát sau sự cố và xử lý giao dịch đồng thời.

Đừng tối ưu bằng cách lưu trùng kết quả khi chưa biết chi phí thực. **Phi chuẩn hóa** để tăng tốc là quyết định có mục tiêu; nó làm xuất hiện trách nhiệm duy trì tính nhất quán mà thiết kế tính trực tiếp có thể không cần.

## 15. Từ ER sang NoSQL và kho dữ liệu

Phân loại thuộc tính là công cụ mô hình hóa **nghiệp vụ**, không phụ thuộc hệ lưu trữ quan hệ hay phi quan hệ.

Với document database, một học viên có thể được biểu diễn dạng:

```json
{
  "learner_id": 1001,
  "display_name": "An",
  "date_of_birth": "2003-10-20",
  "address": {
    "street": "12 Nguyễn Trãi",
    "ward": "Phường X",
    "city": "Hà Nội",
    "postal_code": "100000"
  },
  "phones": [
    { "number": "+84901234567", "type": "mobile" },
    { "number": "+84987654321", "type": "work" }
  ]
}
```

Trong cấu trúc này:

- `address` vẫn là **thuộc tính phức hợp** theo nghĩa ER.
- `phones` vẫn là **thuộc tính đa trị** theo nghĩa ER.
- `date_of_birth` vẫn là dữ liệu cơ sở, còn tuổi thường **dẫn xuất khi đọc**.
- Có lưu cả `age_years` trong tài liệu hay không vẫn phải quyết định theo **nguồn sự thật và yêu cầu nhất quán**.

Một tài liệu không mặc nhiên tốt hơn bảng quan hệ. Khi số điện thoại cần tìm kiếm xuyên nhiều học viên, có thuộc tính xác minh độc lập, hoặc cần FK và khóa duy nhất theo từng giá trị, cách tổ chức quan hệ có thể dễ bảo vệ dữ liệu hơn. Ngược lại, một object địa chỉ nhỏ thường được đọc nguyên cùng hồ sơ có thể phù hợp với cấu trúc lồng trong một hệ có API và constraint đáp ứng.

Với **kho dữ liệu/OLAP**, thuộc tính dẫn xuất như `order_total`, `monthly_revenue` hoặc số lần hoàn thành có thể được tính theo **mốc thời gian, tập bản ghi và quy tắc tổng hợp**. Phải nêu rõ định nghĩa chỉ số và phân biệt kết quả thời điểm báo cáo với dữ liệu giao dịch mới nhất. Việc dữ liệu được lưu trong một bảng báo cáo không làm nó ngừng là chỉ số dẫn xuất về mặt nghiệp vụ.

## 16. Các lỗi thiết kế phổ biến

| Nhầm lẫn | Vì sao sai hoặc thiếu | Cách tiếp cận tốt hơn |
| --- | --- | --- |
| “Thuộc tính đơn là thuộc tính chỉ có một giá trị.” | Đơn giản/phức hợp và đơn trị/đa trị là **hai chiều khác nhau**. | Hỏi riêng số lượng giá trị và cấu trúc mỗi giá trị. |
| “Hễ là địa chỉ thì phải luôn lưu một chuỗi.” | Có thể cần lọc thành phố, mã bưu chính hoặc kiểm tra từng phần. | Phân rã theo nhu cầu và phạm vi địa lý. |
| “Có nhiều số điện thoại thì thêm phone1, phone2, phone3.” | Tạo giới hạn cứng, cột lặp và khó tìm/đếm/kiểm tra. | Bảng con hoặc mô hình danh sách có quy tắc rõ. |
| “Lưu nhiều số trong một cột ngăn trùng dễ hơn.” | Việc tìm/sửa/kiểm tra từng số thường khó hơn. | Dùng khóa của bảng con nếu cần toàn vẹn từng phần tử. |
| “Một thuộc tính phức hợp phải có khóa chính ghép.” | Cấu trúc thuộc tính không tự quyết định định danh. | Chọn khóa theo tính duy nhất của thực thể. |
| “Tuổi là dữ liệu độc lập vì người dùng có thể nhập tuổi.” | Tuổi phụ thuộc ngày sinh và thời điểm tham chiếu, dễ cũ. | Lưu nguồn đáng tin cậy và tính theo ngày đánh giá. |
| “Thuộc tính dẫn xuất không bao giờ được lưu.” | Có thể lưu để tối ưu khi có cơ chế đồng bộ rõ. | Phân biệt nguồn logic với chiến lược vật lý. |
| “Generated column tính được mọi tổng hợp qua nhiều bảng.” | Nhiều DBMS giới hạn biểu thức generated theo từng hàng. | Dùng query/view hoặc cơ chế duy trì kết quả phù hợp. |
| “Đếm số qua `LEFT JOIN` chỉ cần `COUNT(*)`.” | Hàng bên trái không có phần tử vẫn có một hàng nối rỗng. | Dùng `COUNT(p.phone_e164)` hoặc đếm từ bảng con. |
| “JSON/ARRAY luôn vi phạm 1NF.” | Tính nguyên tử và miền giá trị trong hệ hiện đại có diễn giải cần ngữ cảnh. | Đánh giá nhu cầu thao tác phần tử, ràng buộc và chuẩn hóa. |
| “Nếu có hai địa chỉ thì cùng một địa chỉ có hai bộ phần tử.” | Cần phân biệt **một giá trị phức hợp** với **nhiều giá trị phức hợp**. | Tách thuộc tính theo cả cấu trúc và số lượng. |
| “Mỗi thuộc tính cần một chỉ mục.” | Chỉ mục có chi phí và không phải truy vấn nào cũng cần. | Thiết kế index theo `WHERE`/`JOIN`/`ORDER BY` và đo `EXPLAIN`. |

## 17. Bài thực hành phân loại và thiết kế

### Bài 1 — Phân loại thuộc tính của học viên

Cho các thuộc tính:

```text
learner_id
display_name
date_of_birth
contact_address = (street, ward, city, postal_code)
phone_numbers = {phone_1, phone_2, ...}
age_years = tuổi tại ngày đánh giá
```

Hãy chỉ ra thuộc tính đơn, phức hợp, đa trị, dẫn xuất. Có thuộc tính nào thuộc **nhiều trục phân loại** không? Nếu học viên có **nhiều địa chỉ**, phân loại `contact_addresses` như thế nào?

**Gợi ý:** `learner_id` và `date_of_birth` thường là đơn; `contact_address` phức hợp; `phone_numbers` đa trị; `age_years` dẫn xuất. Nhiều địa chỉ là **đa trị của giá trị phức hợp**.

### Bài 2 — Tìm lỗi thiết kế trong bảng phẳng

Một bản thiết kế ban đầu:

```text
STUDENTS(
    learner_id,
    name,
    phone1,
    phone2,
    phone3,
    address_text,
    age_years
)
```

Hãy nêu ít nhất bốn vấn đề khi yêu cầu thay đổi: thêm số thứ tư, tìm kiếm theo thành phố, học viên vừa qua sinh nhật, xác minh từng số điện thoại, đếm số có thật.

**Gợi ý:** cột số điện thoại lặp/giới hạn cứng; khó ràng buộc từng số; `address_text` khó lọc thành phần; `age_years` dễ cũ; đếm điện thoại có thể phải xét nhiều cột và các giá trị rỗng.

### Bài 3 — Tạo bảng quan hệ đúng bản chất

Dựa vào mô hình `learners` và `learner_phones` ở mục 7, hãy viết `INSERT` cho học viên 1003 có ba số điện thoại và địa chỉ ở Đà Nẵng. Sau đó thử thêm lại một số của người đó và giải thích lỗi nếu khóa chính ghép từ chối.

**Tiêu chí:** không thêm `phone3` vào bảng `learners`; phải dùng các hàng con và hiểu phạm vi tính duy nhất của cặp khóa.

### Bài 4 — Đếm đa trị qua `LEFT JOIN`

Viết truy vấn đếm số điện thoại của từng học viên, bao gồm người không có số. So sánh `COUNT(*)` và `COUNT(p.phone_e164)` trên kết quả `LEFT JOIN`.

**Đáp án dữ liệu mẫu:** An có 2 số, Bình có 0 số. Dùng `COUNT(p.phone_e164)` giúp không đếm hàng nối rỗng của Bình.

### Bài 5 — Phân biệt dữ liệu nguồn và dẫn xuất

Với `order_items`, viết truy vấn lấy `quantity`, `unit_price` và `line_total`; sau đó tính `order_total` theo `order_id`. Trả lời: hai giá trị tổng được dẫn xuất theo **cùng hàng** hay **nhiều hàng**?

**Đáp án:** `line_total` theo cùng hàng và đã được DBMS tính thành generated column trong ví dụ; `order_total` tổng hợp các hàng cùng đơn qua `SUM` và `GROUP BY`.

### Bài 6 — Phân loại thông tin thời gian

Một ứng dụng ghi `date_of_birth`, `created_at`, `last_login_at` và `account_age_days`. Thuộc tính nào là dữ liệu cơ sở, thuộc tính nào được dẫn xuất? `account_age_days` có nên lưu cố định hay tính theo mốc ngày?

**Gợi ý:** các mốc thời gian là dữ liệu nguồn; “số ngày tuổi tài khoản” là phép tính phụ thuộc `created_at` và ngày đánh giá. Nếu hệ cần snapshot cho báo cáo theo ngày, hãy lưu **ngày tham chiếu** cùng kết quả để không làm mất ngữ cảnh.

### Bài 7 — Nhiều chuyên môn của giảng viên

Giảng viên có nhiều chuyên môn; tên mỗi chuyên môn cần thống nhất giữa giảng viên, có mã và có thể đổi tên. Hãy chọn giữa:

- `teachers.skills_text` lưu chuỗi.
- `teacher_skills(teacher_id, skill_name)`.
- `skills(skill_id, skill_name)` và `teacher_skills(teacher_id, skill_id)` với khóa ngoại.

**Gợi ý:** khi chuyên môn là danh mục dùng chung có định danh và vòng đời riêng, **thực thể `skills` + bảng nối** thường hợp lý hơn việc lưu văn bản lặp. Đây là chỗ thuộc tính đa trị ban đầu có thể trở thành **mối quan hệ nhiều–nhiều**.

### Bài 8 — Kiểm soát trùng khi ghi đồng thời

Hai request cùng thêm số `+84901234567` cho học viên 1001. Nếu ứng dụng đều kiểm tra “chưa có” rồi cùng chèn, điều gì xảy ra? Ràng buộc nào bảo vệ tính duy nhất ở DBMS?

**Đáp án:** kiểm tra trước ở ứng dụng có thể bị race condition; `PRIMARY KEY (learner_id, phone_e164)` không cho hai hàng trùng cặp khóa. Ứng dụng cần xử lý xung đột phù hợp, không chỉ dựa vào kiểm tra trước.

### Bài 9 — Khi nào không nên lưu chỉ số dẫn xuất?

Hệ thống yêu cầu hiển thị số bài hoàn thành của học viên. Nếu lưu `completed_count` cùng hàng học viên, điều gì xảy ra khi:

1. Một bài mới được đánh dấu hoàn thành?
2. Một bài đã hoàn thành bị thu hồi trạng thái?
3. Hai request cùng cập nhật tiến độ?
4. Công cụ phân tích cần đếm theo **mốc cuối tháng trước**, không phải hiện tại?

**Gợi ý:** cần định nghĩa nguồn tiến độ và thời điểm tính, cơ chế duy trì tổng khi có thay đổi, chống mất cập nhật, cách đối soát và snapshot theo ngày nếu lưu tổng để tối ưu.

### Bài 10 — Thiết kế sơ đồ ER từ mô tả nghiệp vụ

Một hồ sơ nhà cung cấp có:

- Mã nhà cung cấp duy nhất.
- Tên pháp lý.
- Nhiều người liên hệ; mỗi người có họ tên, email, vai trò.
- Một địa chỉ xuất hóa đơn gồm nhiều phần.
- Số lượng hợp đồng đang có hiệu lực, tính theo các bản ghi hợp đồng.

Hãy vẽ sơ đồ có chú giải:

1. Thuộc tính đơn và khóa.
2. Thuộc tính phức hợp.
3. Thuộc tính đa trị hoặc thực thể liên hệ riêng.
4. Thuộc tính dẫn xuất.
5. Mối liên hệ, FK và các ràng buộc không `NULL` cần thiết.

**Tiêu chí:** số hợp đồng hiệu lực phải tính theo điều kiện về trạng thái/mốc thời gian đã định nghĩa; không tự cập nhật độc lập một con số không có cơ chế đồng bộ. Thông tin người liên hệ có nhiều thuộc tính và vòng đời riêng nên có thể phù hợp làm thực thể/bảng con.

## 18. Checklist từ phân tích nghiệp vụ đến lược đồ

Khi gặp một thuộc tính mới, hãy tự kiểm tra:

- [ ] Thuộc tính thuộc **thực thể** hay **mối liên hệ** nào?
- [ ] Đây là một giá trị đơn giản hay gồm các thành phần **cần truy vấn/kiểm tra riêng**?
- [ ] Mỗi thực thể có **0, 1 hay nhiều** giá trị thuộc tính đó?
- [ ] Mỗi giá trị con có định danh, trạng thái hoặc vòng đời **độc lập** không?
- [ ] Giá trị là dữ liệu được cung cấp/lưu, hay **dẫn xuất** từ nguồn nào? Công thức và mốc thời gian là gì?
- [ ] Nếu không có giá trị, dùng SQL `NULL`, không có hàng liên quan hay trạng thái nghiệp vụ khác?
- [ ] Thuộc tính nào cần `NOT NULL`, `CHECK`, `UNIQUE`, `PRIMARY KEY` hoặc `FOREIGN KEY`?
- [ ] Cách ánh xạ sang bảng/cột có tránh danh sách ghép chuỗi và cập nhật dư thừa không?
- [ ] Truy vấn thường đọc theo ID, thành phố, số điện thoại hay cần tổng hợp nhiều hàng?
- [ ] Nếu lưu trước dữ liệu dẫn xuất, cơ chế cập nhật/đối soát và mức độ mới chấp nhận được là gì?
- [ ] Có bài kiểm thử cho trường hợp **không có**, **một**, **nhiều** giá trị và **cập nhật đồng thời** chưa?

## 19. Tổng kết

**Thuộc tính đơn** là một giá trị không cần tách thêm theo nhu cầu mô hình; **thuộc tính phức hợp** có các thành phần con mang ý nghĩa riêng; **thuộc tính đa trị** có thể nhận nhiều giá trị cho một thực thể; **thuộc tính dẫn xuất** được tính từ dữ liệu khác. Các khái niệm này phải được phân biệt theo **cấu trúc, số lượng và nguồn gốc dữ liệu**, không chỉ dựa vào việc chúng trông giống một hay nhiều cột.

Khi triển khai mô hình quan hệ:

1. Thuộc tính đơn thường thành cột có kiểu phù hợp.
2. Thuộc tính phức hợp có thể thành các cột thành phần hoặc cấu trúc riêng nếu nhu cầu yêu cầu.
3. Thuộc tính đa trị thường thành bảng con/bảng nối để quản lý từng giá trị và ràng buộc.
4. Thuộc tính dẫn xuất có thể tính qua `SELECT`, view hoặc cơ chế lưu tính toán có kiểm soát nếu cần tối ưu.

Điều quan trọng nhất là **không để cách lưu trữ quyết định thay cho ý nghĩa nghiệp vụ**. Hãy mô tả dữ liệu trong ER trước, xác định ràng buộc và các câu hỏi cần truy cập, rồi mới chọn bảng, khóa, kiểu dữ liệu, chỉ mục và cơ chế tính toán. Cách làm này giúp cơ sở dữ liệu dễ hiểu, hạn chế bất thường cập nhật và giữ được tính đúng đắn khi hệ thống phát triển.
