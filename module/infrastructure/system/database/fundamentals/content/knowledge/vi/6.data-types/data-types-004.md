# Tiền tệ, đơn vị đo và quy tắc lưu giá trị số

> **Chương:** Kiểu dữ liệu  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Trong một hệ thống bán hàng, giá trị `12500` có thể là **12.500 VND**, **12.500 USD**, **12,5 kg** nếu dùng một quy ước ghi khác, hoặc **12.500 chiếc**. Con số đứng riêng không đủ xác định ý nghĩa. Đặc biệt, một sai sót nhỏ về **kiểu số, đơn vị, làm tròn hoặc quy đổi** có thể khiến hóa đơn, tồn kho và báo cáo không khớp nhau.

Vì vậy, thiết kế cơ sở dữ liệu không chỉ đặt tên cột `amount` hay `quantity` rồi chọn một kiểu số bất kỳ. Ta phải trả lời: **giá trị này đo cái gì, dùng đơn vị nào, cần chính xác đến đâu, được phép nằm trong khoảng nào và sẽ được tính toán ra sao?**

Bài học tập trung vào tiền tệ, đơn vị đo và cách lưu giá trị số trong cơ sở dữ liệu. Những nguyên tắc này liên hệ trực tiếp với mô hình quan hệ và phi quan hệ, kiểu cột, khóa và ràng buộc, SQL, giao dịch, truy cập đồng thời, chỉ mục, cũng như việc tích hợp và vận hành kho dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **số nguyên**, **số thập phân chính xác** và **số dấu phẩy động gần đúng**; chọn kiểu phù hợp với mục đích lưu trữ.
2. Nêu hai cách phổ biến để lưu tiền: **đơn vị nhỏ nhất bằng số nguyên** và **số thập phân chính xác**.
3. Thiết kế trường dữ liệu có **đơn vị tiền tệ** và **đơn vị đo** rõ ràng; tránh cộng hoặc so sánh các giá trị không cùng đơn vị.
4. Giải thích các khái niệm **độ chính xác (precision)**, **số chữ số thập phân (scale)**, **quy tắc làm tròn** và **thứ tự phép tính**.
5. Viết bảng và truy vấn SQL minh họa cách tính tiền, kiểm tra ràng buộc và tổng hợp số liệu đúng.
6. Nhận biết các vấn đề khi quy đổi tiền tệ, đơn vị đo, truyền dữ liệu qua API và lập báo cáo.

## 1. Giá trị số cần được hiểu trong ngữ cảnh

Xét một dòng hàng của đơn đặt mua gạo:

| Trường | Giá trị | Ý nghĩa |
|---|---|---|
| `quantity` | `1.250` | Số lượng **kilôgam** gạo |
| `unit_code` | `kg` | Đơn vị của `quantity` |
| `unit_price_vnd` | `20000` | Giá **20.000 VND cho mỗi kg** |
| `line_total_vnd` | `25000` | Thành tiền theo quy tắc tính của hệ thống |

Công thức nghiệp vụ là:

\[
\text{Thành tiền (VND)}
= \text{Số lượng (kg)} \times \text{Đơn giá (VND/kg)}
= 1{,}250 \times 20\,000
= 25\,000\ \text{VND}.
\]

Đơn vị đo giúp phép tính có nghĩa: **kg × VND/kg = VND**. Nếu lấy số lượng đo bằng **gram** mà vẫn nhân với đơn giá **VND/kg**, kết quả sẽ sai **1.000 lần**, trừ khi có bước quy đổi.

Khi định nghĩa một trường số, cần làm rõ ít nhất năm yếu tố:

| Yếu tố | Câu hỏi | Ví dụ |
|---|---|---|
| **Đại lượng** | Số đó mô tả điều gì? | Khối lượng, số chiếc, số tiền, tỷ lệ |
| **Đơn vị** | Giá trị được đo hoặc định giá bằng gì? | kg, g, VND, USD, % |
| **Độ phân giải** | Nhỏ nhất cần phân biệt bao nhiêu? | 0,001 kg; 1 VND; 0,01 USD |
| **Phạm vi** | Giá trị có thể lớn đến đâu, có âm không? | Số lượng dương; khoản hoàn tiền có thể có dấu âm theo thiết kế |
| **Quy tắc tính** | Quy đổi, cộng, nhân, chia, làm tròn thế nào? | Làm tròn từng dòng hóa đơn về VND nguyên |

**Kiểu dữ liệu** là một phần của thiết kế. Ý nghĩa của số còn phụ thuộc đơn vị và quy tắc nghiệp vụ.

## 2. Ba nhóm kiểu số thường gặp trong DBMS

### 2.1. Số nguyên: `SMALLINT`, `INTEGER`, `BIGINT`

**Số nguyên (integer)** biểu diễn chính xác các số không có phần thập phân trong một phạm vi nhất định.

Ví dụ:

- `quantity_pieces INTEGER`: 4 chiếc, không chấp nhận 4,5 chiếc nếu sản phẩm bán theo chiếc nguyên.
- `amount_minor BIGINT`: số đơn vị tiền nhỏ nhất, chẳng hạn 1.234 cent.
- `weight_g BIGINT`: khối lượng lưu bằng gram nguyên khi độ phân giải một gram là đủ.

Trong PostgreSQL, phạm vi điển hình của kiểu số nguyên có dấu là:

| Kiểu | Số byte | Phạm vi |
|---|---:|---|
| `SMALLINT` | 2 | −32.768 đến 32.767 |
| `INTEGER` | 4 | −2.147.483.648 đến 2.147.483.647 |
| `BIGINT` | 8 | −9.223.372.036.854.775.808 đến 9.223.372.036.854.775.807 |

Cần chọn phạm vi theo **giá trị lớn nhất có thể phát sinh**, bao gồm tổng hợp nhiều giao dịch. Dùng `BIGINT` không tự động ngăn tràn số trong mọi ngôn ngữ ứng dụng; còn phải kiểm tra kiểu dữ liệu của phép tính, giới hạn trình điều khiển và định dạng API.

### 2.2. Số thập phân chính xác: `DECIMAL` / `NUMERIC`

Kiểu **`DECIMAL` hoặc `NUMERIC`** phù hợp khi cần biểu diễn và tính toán **chính xác theo hệ thập phân** trong giới hạn được khai báo. Ví dụ:

```sql
price_amount NUMERIC(18, 2)
```

Theo cách hiểu phổ biến của `NUMERIC(p, s)`:

- `p` (**precision**) là **tổng số chữ số thập phân** được phép biểu diễn.
- `s` (**scale**) là **số chữ số ở phần thập phân** theo khai báo.
- `NUMERIC(18, 2)` cho phép tối đa **16 chữ số trước dấu thập phân** và **2 chữ số sau dấu thập phân**; ví dụ giá trị lớn nhất dương có thể biểu diễn là `9999999999999999.99`.

Trong PostgreSQL, nhập một giá trị có nhiều chữ số thập phân hơn mức `scale` đã khai báo thường được **làm tròn khi lưu**. Vì thế, kiểu dữ liệu phải đi cùng kiểm tra ở ứng dụng: nếu nghiệp vụ **cấm** các giá trị có quá hai chữ số thập phân thì không nên dựa hoàn toàn vào việc DBMS tự làm tròn.

Ví dụ với số thập phân chính xác trong PostgreSQL:

```sql
SELECT
    CAST(0.1 AS NUMERIC) + CAST(0.2 AS NUMERIC) AS tong_chinh_xac,
    CAST(0.1 AS NUMERIC) + CAST(0.2 AS NUMERIC)
        = CAST(0.3 AS NUMERIC) AS bang_0_3;
-- tong_chinh_xac = 0.3; bang_0_3 = true
```

`NUMERIC` thường phù hợp cho **tiền tệ, tỷ lệ, đơn giá, khối lượng có phần thập phân** và những phép tính phải kiểm soát quy tắc làm tròn. Đổi lại, nó có thể tốn tài nguyên hơn kiểu số nguyên hoặc số dấu phẩy động, tùy DBMS và tải xử lý.

### 2.3. Số dấu phẩy động gần đúng: `REAL` / `DOUBLE PRECISION`

Kiểu **floating-point** biểu diễn số bằng dạng nhị phân với độ chính xác hữu hạn. Nhiều phân số thập phân đơn giản như `0.1` và `0.2` **không có biểu diễn nhị phân hữu hạn**, nên phép tính có thể xuất hiện sai khác rất nhỏ.

Ví dụ trong PostgreSQL:

```sql
SELECT
    0.1::DOUBLE PRECISION + 0.2::DOUBLE PRECISION
        AS ket_qua_float,
    (0.1::DOUBLE PRECISION + 0.2::DOUBLE PRECISION)
        = 0.3::DOUBLE PRECISION AS so_sanh_bang;
-- Thông thường: 0.30000000000000004 và false
```

Đây là hệ quả của biểu diễn gần đúng, không phải lỗi riêng của SQL. Floating-point vẫn rất hữu ích cho **đo đạc khoa học, mô phỏng, tín hiệu, tính toán thống kê** hoặc các đại lượng vốn đã có sai số và có thể dùng dung sai khi so sánh.

**Không nên lưu số tiền dùng để quyết toán bằng `REAL` hoặc `DOUBLE PRECISION`** khi cần cộng, đối soát và làm tròn thập phân chính xác. Tương tự, không nên kiểm tra bằng nhau tuyệt đối đối với kết quả floating-point nếu bài toán đòi hỏi dung sai.

### Bảng chọn nhanh

| Dữ liệu | Lựa chọn khởi đầu | Lưu ý |
|---|---|---|
| Số chiếc, lượt truy cập | `INTEGER` / `BIGINT` | Xác định có cho phép giá trị âm hay không |
| Số tiền theo đơn vị nhỏ nhất | `BIGINT` | Phải biết mã tiền và quy tắc quy đổi đơn vị nhỏ |
| Tiền, đơn giá, thuế cần thập phân chính xác | `NUMERIC(p,s)` | Xác định `precision`, `scale` và thời điểm làm tròn |
| Khối lượng chính xác đến 0,001 kg | `NUMERIC(18,3)` hoặc gram nguyên | Cần ghi rõ đơn vị và độ phân giải |
| Tỷ lệ phần trăm dùng trong thanh toán | `NUMERIC` | Thống nhất lưu `8` hay `0.08` |
| Kết quả cảm biến có sai số đo | `DOUBLE PRECISION` hoặc `NUMERIC` theo yêu cầu | Xác định sai số, độ phân giải và cách so sánh |

## 3. Hai chiến lược lưu tiền thông dụng

Giả sử hóa đơn có giá trị **12,34 USD**. Có hai chiến lược phổ biến:

### Cách A — Lưu số đơn vị nhỏ nhất bằng số nguyên

Nếu hợp đồng xác định **1 USD = 100 cent**, có thể lưu:

```json
{
  "currency": "USD",
  "amount_minor": 1234
}
```

Theo quy ước đó, `1234` nghĩa là **1.234 cent = 12,34 USD**. Cộng hai khoản có cùng đơn vị nhỏ nhất bằng số nguyên là chính xác nếu không vượt giới hạn kiểu.

Ưu điểm:

- Tránh sai số biểu diễn số thập phân trong các phép cộng/trừ đơn vị nhỏ nhất.
- Dễ kiểm tra rằng mọi giá trị đã **được chốt về độ phân giải thanh toán**.
- Phù hợp với nhiều API thanh toán khi hợp đồng API cũng dùng số nguyên.

Hạn chế:

- Phải xác định **đơn vị nhỏ nhất** hoặc **số chữ số thập phân của tiền tệ** theo hợp đồng.
- Một số **đơn giá theo khối lượng**, **tỷ giá** hoặc **thuế chưa làm tròn** có thể cần độ chính xác cao hơn cent; phải tính ở độ chính xác trung gian rồi mới chốt về đơn vị nhỏ nhất.
- Cần tránh tràn số ở tổng lớn và tránh chuyển qua kiểu số không biểu diễn chính xác toàn bộ dải số nguyên.

Ví dụ minh họa cách biểu diễn:

| Tiền tệ | Số tiền thể hiện | Quy ước scale trong ví dụ | Giá trị `amount_minor` |
|---|---:|---:|---:|
| USD | 12,34 USD | 2 | 1234 |
| EUR | 9,50 EUR | 2 | 950 |
| VND | 125.000 VND | 0 | 125000 |
| JPY | 800 JPY | 0 | 800 |

**Bảng chỉ minh họa các quy ước thường dùng.** Không được suy đoán `scale` chỉ từ việc mã tiền có ba ký tự: quy định về đơn vị tiền nhỏ nhất và quy ước của nhà cung cấp thanh toán có thể khác nhau và cần được kiểm tra tại thời điểm tích hợp. Nếu hệ thống lưu cả `currency` và `scale`, phải định nghĩa chúng như một **hợp đồng dữ liệu có thể kiểm chứng** để cùng một khoản tiền không bị hiểu theo hai cách.

### Cách B — Lưu số thập phân chính xác

Nếu hệ thống quản lý tài khoản USD hoặc EUR với hai chữ số thập phân, có thể dùng:

```sql
CREATE TABLE payment_amounts (
    payment_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    currency_code CHAR(3) NOT NULL
                  CHECK (currency_code IN ('USD', 'EUR')),
    amount       NUMERIC(18, 2) NOT NULL
);
```

Giá trị `12.34` được lưu trực tiếp theo đơn vị tiền chính (USD), thay vì `1234` theo cent. Cách này thuận tiện khi cần làm phép nhân/chia với đơn giá hoặc thuế ở dạng thập phân chính xác.

**Giới hạn của ví dụ:** nó chỉ minh họa hai mã tiền sử dụng cùng độ phân giải hai chữ số trong hợp đồng này. Nếu một bảng lưu nhiều đồng tiền với các quy tắc scale khác nhau, kiểu `NUMERIC(18,2)` **không tự kiểm tra** giá trị nào là hợp lệ cho từng đồng tiền; cần bổ sung quy tắc theo mã tiền, mô hình dữ liệu hoặc xử lý tại ứng dụng.

### Nên chọn cách nào?

- Chọn **số nguyên theo đơn vị nhỏ nhất** khi dữ liệu là số tiền **đã chốt**, độ phân giải xác định và các hệ thống tích hợp dùng cùng quy ước.
- Chọn **`NUMERIC/DECIMAL`** khi cần tính toán thập phân chính xác, có **đơn giá lẻ, tỷ giá hoặc giá trị trung gian** trước khi làm tròn.
- Có thể dùng **cả hai ở các ranh giới khác nhau**: ví dụ tính giá bằng `NUMERIC`, áp dụng chính sách làm tròn, rồi lưu tiền thanh toán cuối cùng bằng số nguyên đơn vị nhỏ nhất.

Không nên chuyển qua lại giữa hai cách một cách ngầm định. Tên trường, đơn vị và thời điểm làm tròn phải được ghi trong hợp đồng dữ liệu.

### Cần thận trọng với kiểu `MONEY`

Một số DBMS có kiểu riêng cho tiền, chẳng hạn `MONEY` trong PostgreSQL. Tuy nhiên, hành vi định dạng, độ phân giải, phép toán và tính di động có thể phụ thuộc sản phẩm hoặc thiết lập vùng. Với hệ thống cần lưu trữ và trao đổi dữ liệu minh bạch giữa nhiều dịch vụ, `NUMERIC` hoặc số nguyên có **mã tiền tệ riêng** thường dễ kiểm soát hơn.

## 4. Mã tiền tệ: không cộng các con số chưa cùng đơn vị

Với các số tiền:

- `100 USD`;
- `100 EUR`;
- `100000 VND`;

không thể viết `100 + 100 + 100000 = 100200` rồi gọi kết quả là “tổng tiền” hợp lệ. Các đại lượng đó **khác đơn vị**.

Một mô hình lưu trữ nên gắn mã tiền với số tiền:

```text
(amount, currency_code)
(100.00, USD)
(100.00, EUR)
(100000, VND)
```

Mã tiền tệ thường được biểu diễn bằng mã ba ký tự (chẳng hạn các mã theo ISO 4217). Trong hệ thống nghiệp vụ, nên có **danh sách mã được chấp nhận**, nguồn xác thực và quy trình cập nhật. Không nên cho phép mã tùy ý như `ABC` chỉ vì nó đúng ba ký tự.

### Cộng và tổng hợp dữ liệu tiền

Nếu một bảng lưu nhiều tiền tệ, có thể tổng hợp **theo mã tiền**:

```sql
SELECT
    currency_code,
    SUM(amount) AS tong_tien
FROM payment_amounts
GROUP BY currency_code;
```

Kết quả là **một tổng riêng cho mỗi tiền tệ**. Muốn tạo một tổng quy đổi về VND, cần có quy tắc tỷ giá, ngày áp dụng và nguồn dữ liệu rõ ràng.

### Tỷ giá là đại lượng có đơn vị

Giả sử ví dụ **minh họa**, không phải tỷ giá thị trường:

> 1 USD = 25.000 VND tại thời điểm và theo loại tỷ giá đã được quy định.

Tỷ giá này có đơn vị `VND/USD`. Khi quy đổi:

\[
12{,}34\ \mathrm{USD} \times 25\,000\ \mathrm{VND/USD}
= 308\,500\ \mathrm{VND}.
\]

Nếu lưu tỷ giá chỉ là số `25000` mà không có cặp tiền, chiều quy đổi và thời điểm, người khác có thể dùng ngược hoặc dùng sai kỳ. Một bản ghi tỷ giá nên xác định:

| Thông tin | Ví dụ minh họa |
|---|---|
| Đồng tiền nguồn | `USD` |
| Đồng tiền đích | `VND` |
| Tỷ giá | `25000 VND/USD` |
| Loại tỷ giá | Loại do hệ thống quy định: mua, bán hoặc tỷ giá tham chiếu |
| Thời điểm hiệu lực | Ngày/giờ áp dụng, kèm quy tắc múi giờ |
| Nguồn và phiên bản | Nhà cung cấp, mã bản ghi hoặc phiên bản dữ liệu |
| Quy tắc chốt tiền | Độ phân giải và phương pháp làm tròn tiền VND sau khi đổi |

Tỷ giá có thể cần nhiều chữ số thập phân hơn số tiền, đặc biệt khi biểu diễn **chiều nghịch**. Không dùng `NUMERIC(18,2)` cho mọi tỷ giá chỉ vì khoản tiền đích chỉ có hai chữ số thập phân.

**Đối soát lịch sử:** nếu giao dịch đã sử dụng một tỷ giá cụ thể, thường phải lưu/ghi tham chiếu tới tỷ giá được dùng cho giao dịch đó. Tính lại bằng tỷ giá hiện hành có thể cho số tiền khác và làm báo cáo quá khứ sai lệch.

## 5. Đơn vị đo: đại lượng, độ phân giải và cách quy đổi

Khối lượng, chiều dài, thể tích, thời gian và số lượng vật phẩm là các đại lượng khác nhau. Các giá trị số chỉ có thể so sánh hoặc cộng trực tiếp khi có **đơn vị tương thích**.

### 5.1. Chọn một đơn vị chuẩn để lưu

Ví dụ hệ thống bán hàng ghi khối lượng tới **1 gram**. Có hai phương án:

**Phương án A:** lưu **gram nguyên** bằng `BIGINT`.

```text
weight_g = 1250          -- 1250 g
weight_kg = 1.250        -- cách hiển thị tương đương
```

**Phương án B:** lưu **kilôgam thập phân** bằng `NUMERIC(18,3)`.

```text
weight_kg = 1.250        -- 1.250 kg
```

Cả hai đều có thể biểu diễn chính xác **1,25 kg** đến độ phân giải 1 gram. Chọn phương án nào phụ thuộc cách đo, giới hạn số, tần suất chuyển đổi và hợp đồng với thiết bị/ứng dụng.

Nếu thiết bị đo chính xác đến **0,1 gram** mà ta lưu gram nguyên, thông tin sẽ bị mất độ phân giải; nên chọn đơn vị nhỏ hơn hoặc `NUMERIC` có scale thích hợp. **Không dùng nhiều đơn vị ngầm định trong cùng một cột**: bản ghi này là `1.25 kg`, bản ghi khác là `1250 g` mà không có cách phân biệt.

### 5.2. Cố định đơn vị hoặc lưu cùng mã đơn vị

| Thiết kế | Ví dụ | Khi phù hợp |
|---|---|---|
| **Đơn vị cố định trong tên cột** | `weight_g BIGINT` | Tất cả bản ghi luôn lưu theo gram |
| **Đơn vị được khai báo trong hợp đồng dữ liệu** | `quantity NUMERIC(18,3)` luôn là kg | Hệ thống chỉ quản lý một loại đại lượng có đơn vị cố định |
| **Giá trị kèm mã đơn vị** | `quantity = 1.25`, `unit_code = 'kg'` | Nhiều sản phẩm dùng kg, lít, chiếc; quy tắc chuyển đổi rõ ràng |
| **Giá trị gốc và giá trị đã chuẩn hóa** | `raw_value`, `raw_unit`, `weight_g` | Cần giữ dấu vết dữ liệu đầu vào và thống nhất truy vấn |

Nếu lưu mã đơn vị, dùng **tập mã có kiểm soát** hoặc bảng tham chiếu để tránh cùng một đơn vị được ghi thành `kg`, `Kg`, `kilogram` hay `kilo`. Có thể áp dụng `FOREIGN KEY` và các phép kiểm tra đại lượng tương thích.

### 5.3. Quy đổi đơn vị có thể gây mất chính xác

Một vài quan hệ:

- `1 kg = 1.000 g`;
- `1 m = 100 cm`;
- `1 L = 1.000 mL`.

Đây là các hệ số quy đổi xác định. Tuy nhiên, **không phải mọi phép đổi đơn vị đều chỉ là nhân**: đổi nhiệt độ giữa độ C và kelvin cần **dịch gốc** (ví dụ `0 °C = 273,15 K`). Với thời gian lịch như “1 tháng”, số ngày không cố định; không nên tự xem “tháng” là số giây cố định.

Ngoài đơn vị, còn có **độ chính xác nguồn đo**. Ghi `1.250 kg` không chứng minh cân thực tế chính xác đến 1 gram. Phần mềm phải phân biệt **độ phân giải biểu diễn** với **độ không chắc chắn của phép đo**.

## 6. Lưu số lượng và đơn giá cùng một quy tắc đơn vị

Trong giao dịch bán hàng, **đơn giá** là giá cho **một đơn vị hàng**. Vì thế `unit_price_vnd` chưa đủ ý nghĩa nếu không biết đơn vị là `kg`, `piece` hay `liter`.

Ví dụ:

| Sản phẩm | Số lượng | Đơn vị | Đơn giá | Thành tiền trước làm tròn |
|---|---:|---|---:|---:|
| Gạo | 1,250 | kg | 20.000 VND/kg | 25.000 VND |
| Hộp đựng | 2 | chiếc | 12.990 VND/chiếc | 25.980 VND |

Tổng giá trị hai dòng là **50.980 VND**. Nếu lấy `1,250` với nghĩa **1.250 gram** mà vẫn nhân với 20.000 VND/kg, hệ thống sẽ tính sai. Phải quy đổi đúng đại lượng trước phép nhân.

### Ví dụ bảng và phép tính bằng PostgreSQL

Bảng sau có **một đồng tiền cố định là VND** và hỗ trợ hai đơn vị `kg`, `pcs`. Đơn giá có bốn chữ số thập phân để giữ độ chính xác trung gian; thành tiền của mỗi dòng được chốt về **VND nguyên**.

```sql
CREATE TABLE sale_lines (
    line_id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    item_name           VARCHAR(120) NOT NULL,
    quantity            NUMERIC(18,3) NOT NULL
                        CHECK (quantity > 0),
    unit_code           VARCHAR(10) NOT NULL
                        CHECK (unit_code IN ('kg', 'pcs')),
    unit_price_vnd      NUMERIC(18,4) NOT NULL
                        CHECK (unit_price_vnd >= 0),
    CHECK (unit_code <> 'pcs' OR quantity = TRUNC(quantity))
);

INSERT INTO sale_lines
    (item_name, quantity, unit_code, unit_price_vnd)
VALUES
    ('Gạo',      1.250, 'kg',  20000.0000),
    ('Hộp đựng', 2,     'pcs', 12990.0000);
```

Đọc lược đồ:

- `quantity NUMERIC(18,3)` cho phép đến ba chữ số thập phân.
- `unit_code` xác định `quantity` được hiểu theo kg hay số chiếc.
- `CHECK (unit_code <> 'pcs' OR quantity = TRUNC(quantity))` ngăn số lượng **0,5 chiếc** nếu đơn vị là `pcs`.
- `unit_price_vnd` được hiểu là **VND cho mỗi đơn vị `unit_code`**; không cần đổi khi tính vì đơn giá đã khớp với đơn vị số lượng.
- `NUMERIC(18,4)` hỗ trợ đơn giá trung gian có phần nhỏ hơn một VND; **không có nghĩa hóa đơn thanh toán bằng phần nhỏ của VND**.

Tính thành tiền theo **quy tắc minh họa**: làm tròn mỗi dòng về VND nguyên.

```sql
SELECT
    line_id,
    item_name,
    quantity,
    unit_code,
    unit_price_vnd,
    ROUND(quantity * unit_price_vnd, 0) AS line_total_vnd
FROM sale_lines
ORDER BY line_id;
```

Kết quả tương ứng:

| item_name | quantity | unit_code | unit_price_vnd | line_total_vnd |
|---|---:|---|---:|---:|
| Gạo | 1.250 | kg | 20000.0000 | 25000 |
| Hộp đựng | 2.000 | pcs | 12990.0000 | 25980 |

Tổng theo chính sách làm tròn **từng dòng**:

```sql
SELECT
    SUM(ROUND(quantity * unit_price_vnd, 0)) AS total_vnd
FROM sale_lines;
-- 50980
```

**Giới hạn của ví dụ:** bảng được rút gọn để luyện kiểu số và phép tính. Hệ thống thật còn cần quan hệ với đơn hàng, danh mục sản phẩm, thời điểm định giá, thuế, chiết khấu, quản lý sửa giá và kiểm soát giao dịch.

## 7. Làm tròn: quyết định nghiệp vụ phải được nêu rõ

Tính đúng với số thập phân không đồng nghĩa kết quả tự động phù hợp để thu tiền. Ví dụ phép tính `quantity × unit_price` có thể tạo phần lẻ nhỏ hơn đơn vị thanh toán.

Cần định nghĩa rõ:

1. **Làm tròn ở bước nào?** Từng đơn giá, từng dòng, từng loại thuế hay toàn hóa đơn?
2. **Làm tròn đến đơn vị nào?** Cent, VND nguyên, 0,001 kg hay một bước giá cụ thể?
3. **Quy tắc làm tròn nào?** Làm tròn nửa lên (half-up), nửa về số chẵn (half-even), cắt phần lẻ hay quy tắc khác?
4. **Xử lý số âm ra sao?** Hóa đơn hoàn trả, điều chỉnh hoặc bút toán đảo chiều có thể âm.
5. **Giữ dấu vết gì?** Giá gốc, tỷ lệ, kết quả trung gian và kết quả đã chốt có được lưu hoặc tái dựng không?

### Làm tròn từng dòng và làm tròn tổng có thể cho kết quả khác nhau

Giả sử **mô hình số học**, không khẳng định quy tắc thuế pháp lý: có hai dòng cơ sở tính thuế, mỗi dòng **5 VND**, thuế suất **10%**; tiền thuế cần làm tròn về VND nguyên theo quy tắc **nửa lên**.

| Cách tính | Phép tính | Tiền thuế |
|---|---|---:|
| Làm tròn **mỗi dòng** | `ROUND(5 × 0.10, 0) + ROUND(5 × 0.10, 0)` | 1 + 1 = **2 VND** |
| Cộng cơ sở rồi **làm tròn một lần** | `ROUND((5 + 5) × 0.10, 0)` | **1 VND** |

Cả hai phép tính đều dùng số thập phân chính xác; **khác biệt do chính sách làm tròn**, không phải do lỗi floating-point. Quy định thuế, chứng từ và thị trường thực tế phải được xác định từ nguồn có thẩm quyền và quy tắc nghiệp vụ đang áp dụng.

Trong PostgreSQL, `ROUND(numeric, 0)` làm tròn trường hợp đúng nửa theo hướng **ra xa số 0**; ví dụ `ROUND(0.5::numeric,0) = 1` và `ROUND(-0.5::numeric,0) = -1`. Các ngôn ngữ lập trình và DBMS khác có thể dùng quy tắc mặc định khác nhau. Vì thế, nếu cần **half-even** hoặc quy tắc khác, phải triển khai và kiểm thử rõ ràng, không dựa vào tên hàm `round` mà suy luận.

### Không làm tròn quá sớm

Giả sử khối lượng `1.255 kg`, đơn giá `19.995 VND/kg`. Nếu làm tròn khối lượng còn `1.26 kg` trước khi tính tiền, kết quả sẽ khác phép nhân chính xác ban đầu. Nguyên tắc thường dùng là:

**Giữ đủ độ chính xác ở các bước trung gian theo hợp đồng nghiệp vụ, sau đó làm tròn tại điểm chốt đã được xác định.**

Điểm chốt có thể là giá từng dòng, từng hóa đơn, từng lần chuyển đổi tiền hoặc bút toán kế toán; không có một công thức áp dụng cho mọi nghiệp vụ.

## 8. Tỷ lệ, phần trăm và số trung gian

Một tỷ lệ `8%` có thể được lưu theo hai quy ước:

- `8` nghĩa là **8 phần trăm**.
- `0.08` nghĩa là **tỷ lệ dạng số thập phân** và tương đương 8%.

Nếu một dịch vụ hiểu `8` là tỷ lệ để nhân trực tiếp, hệ thống sẽ tính `8 ×` thay vì `0.08 ×`, sai **100 lần**.

Nên chọn tên và quy tắc cụ thể, ví dụ:

```text
tax_rate_fraction = 0.080000  -- 8% dạng hệ số nhân
discount_pct      = 8.00      -- 8 phần trăm
```

Có thể sử dụng `NUMERIC(9,6)` cho một hệ số tỷ lệ cần sáu chữ số sau dấu thập phân, kết hợp `CHECK` theo phạm vi nghiệp vụ. Tuy nhiên, không nên mặc định mọi tỷ lệ đều từ 0 đến 1: **tỷ lệ tăng trưởng, tỷ lệ nợ, lãi suất hay hệ số chênh lệch** có thể lớn hơn 1 hoặc âm tùy ý nghĩa. Ràng buộc phải đúng với trường cụ thể.

Ví dụ biểu diễn:

```sql
CREATE TABLE pricing_rules (
    rule_id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    discount_fraction  NUMERIC(9,6) NOT NULL
                       CHECK (discount_fraction BETWEEN 0 AND 1)
);
```

Bảng trên cố ý giới hạn **tỷ lệ giảm giá** từ 0% đến 100%. Không nên sao chép điều kiện này sang mọi cột tỷ lệ mà không xác minh nghiệp vụ.

## 9. Độ chính xác, miền giá trị và ràng buộc toàn vẹn

Thiết kế kiểu số phải dựa trên **độ lớn có thể phát sinh** và **tính hợp lệ của giá trị**, không chỉ dữ liệu mẫu.

### 9.1. Kích thước và tràn số

- `NUMERIC(18,2)` có giới hạn số chữ số; nếu hệ thống tổng hợp các khoản vượt giới hạn cột đích, thao tác lưu có thể thất bại.
- `BIGINT` có giới hạn trên và dưới; các phép nhân lớn có thể vượt phạm vi nếu ứng dụng vẫn tính bằng kiểu số nguyên 64 bit.
- Một số ngôn ngữ hoặc định dạng trao đổi dữ liệu không đảm bảo chính xác mọi giá trị `BIGINT`. Chẳng hạn kiểu `Number` của JavaScript chỉ biểu diễn chính xác mọi số nguyên tới **2^53 − 1**. Dữ liệu `BIGINT` lớn hơn có thể cần truyền dưới dạng chuỗi hoặc dùng kiểu xử lý số nguyên lớn.

Dải giá trị không nên chỉ dựa trên “mỗi đơn tối đa bao nhiêu”; còn phải xét **tổng theo tháng, theo năm, theo toàn hệ thống**, các phép nhân đơn giá × số lượng và các giá trị trung gian.

### 9.2. Âm, bằng 0 và giá trị thiếu có ý nghĩa khác nhau

Ví dụ:

- `quantity > 0` trong dòng bán hàng: không nhận số lượng bằng 0 hoặc âm.
- `refund_amount` có thể là **một số dương đại diện cho số tiền hoàn**; còn một bút toán điều chỉnh trong sổ cái có thể dùng **số có dấu**. Phải chọn quy tắc thống nhất.
- `balance = 0` có nghĩa số dư bằng 0.
- `balance IS NULL` có thể có nghĩa “chưa có thông tin” hoặc “không áp dụng”, tùy thiết kế; **không được tự đồng nhất `NULL` với 0**.

Trong SQL, `NULL` không phải một con số và nhiều phép tính có `NULL` cho kết quả `NULL`. Hàm `SUM` bỏ qua giá trị `NULL`, nhưng nếu mọi giá trị trong tập được tổng hợp đều `NULL` thì tổng thường là `NULL`, không mặc định bằng 0. Hãy quyết định `NOT NULL` và giá trị mặc định theo ý nghĩa nghiệp vụ.

### 9.3. Ràng buộc dữ liệu không thay thế quy tắc nghiệp vụ

`CHECK (price >= 0)` không thể tự biết **đơn giá đó đúng hay sai** theo bảng giá bán tại thời điểm đặt hàng. DBMS cũng không tự phát hiện việc thiết bị cân gửi dữ liệu bằng gram nhưng ứng dụng coi là kilogram.

Ràng buộc hữu ích cần đi cùng:

- Quy tắc kiểm tra dữ liệu đầu vào tại biên hệ thống.
- Mã đơn vị/mã tiền hợp lệ, có thể tham chiếu bảng danh mục.
- Kiểm tra quan hệ giữa số lượng và đơn giá.
- Giao dịch nguyên tử khi chốt hóa đơn, cập nhật tồn kho và ghi thanh toán.
- Quy trình đối soát số tiền/khối lượng với nguồn phát sinh.

Khi nhiều tiến trình cập nhật cùng một số dư hoặc tồn kho, phải áp dụng cơ chế giao dịch và kiểm soát đồng thời thích hợp. Chọn `NUMERIC` chính xác **không tự ngăn mất cập nhật** giữa hai giao dịch.

## 10. Quy tắc trao đổi số qua API, JSON, CSV và ứng dụng

Dữ liệu có thể chính xác ở DBMS nhưng sai sau khi đi qua một ứng dụng, tệp CSV hoặc một API.

### Truyền tiền qua JSON

Ví dụ một hợp đồng API sử dụng **số nguyên đơn vị nhỏ nhất**:

```json
{
  "order_id": "DH101",
  "currency": "USD",
  "amount_minor": 1234
}
```

Một hợp đồng khác có thể truyền **số thập phân chính xác dưới dạng chuỗi** để tránh các bên tự chuyển thành floating-point:

```json
{
  "order_id": "DH101",
  "currency": "USD",
  "amount": "12.34"
}
```

Hai cách đều có thể đúng nếu đã thống nhất **đơn vị, scale, phạm vi giá trị, quy tắc làm tròn và cách parse**. Chuỗi `"12.34"` là định dạng truyền tải; dịch vụ nhận phải kiểm tra và chuyển nó sang kiểu số thập phân chính xác, không nối chuỗi hoặc tính bằng `double` theo thói quen.

### Rủi ro khi đọc/ghi CSV hoặc Excel

- Một số vùng hiển thị `1,25` là một phẩy hai lăm; vùng khác dùng `1.25`. Nếu parser đọc sai dấu thập phân, giá trị có thể đổi nghĩa.
- Dấu chấm trong `12.500` có thể là dấu phân cách hàng nghìn hoặc dấu thập phân, tùy quy ước.
- Phần mềm bảng tính có thể tự chuyển kiểu hoặc định dạng số lớn, làm mất chữ số hoặc số 0 quan trọng.
- Giá trị `1250` không có tên cột/đơn vị vẫn có thể bị hiểu là gram hoặc kg.

Nên dùng **định dạng trao đổi có hợp đồng rõ ràng**, quy định dấu thập phân chuẩn khi truyền máy–máy, kèm tên trường có đơn vị hoặc trường mã đơn vị. Trước khi nhập dữ liệu hàng loạt, kiểm tra một tập mẫu có **giá trị âm, giá trị lớn, số lẻ, số 0 và giá trị thiếu**.

### Khi lưu dữ liệu trong kho dữ liệu

Giả sử nguồn A lưu `price_minor` theo cent, nguồn B lưu `price_amount` theo USD. Nếu ghép hai bảng và `SUM` trực tiếp, số liệu sẽ sai dù mỗi nguồn có kiểu số chính xác.

Một mô hình phân tích nên:

1. Xác định **đơn vị chuẩn** cho mỗi chỉ số.
2. Quy đổi có kiểm soát, lưu nguồn và quy tắc đã dùng.
3. Phân nhóm theo mã tiền hoặc áp dụng một tỷ giá có định nghĩa rõ ràng.
4. Kiểm tra kết quả tổng hợp với dữ liệu chi tiết đã chốt.
5. Tách số tiền **gốc**, số tiền **quy đổi** và số tiền **đã làm tròn** khi có yêu cầu đối soát.

## 11. Quy trình thiết kế cho một trường số

Đối với một trường mới, có thể tự đặt các câu hỏi sau trước khi chọn kiểu dữ liệu:

| Bước | Câu hỏi | Ví dụ |
|---|---|---|
| **1. Đặt tên và định nghĩa** | Trường biểu diễn đại lượng nào? | `quantity_kg` là khối lượng hàng bán theo kg |
| **2. Chốt đơn vị** | Đơn vị cố định hay thay đổi theo bản ghi? | kg; hoặc `quantity + unit_code` |
| **3. Chốt độ phân giải** | Cần phân biệt mức nhỏ nhất bao nhiêu? | 0,001 kg |
| **4. Chốt phạm vi** | Giá trị lớn nhất/nhỏ nhất, có âm không? | `0 < quantity ≤ 100000` theo yêu cầu minh họa |
| **5. Chọn kiểu lưu** | Nguyên, decimal hay floating-point? | `NUMERIC(18,3)` |
| **6. Chốt quy tắc tính** | Quy đổi, nhân, chia, làm tròn lúc nào? | Khớp đơn vị giá rồi làm tròn khi chốt tiền |
| **7. Gắn ràng buộc** | Điều kiện nào có thể được DBMS kiểm tra? | `CHECK (quantity > 0)` |
| **8. Kiểm tra tích hợp** | API, máy đo, CSV và kho phân tích hiểu giống nhau không? | JSON quy định kg và dấu thập phân `.` |
| **9. Kiểm thử biên** | Cực đại, rất nhỏ, âm, nửa đơn vị, mất dữ liệu? | `0.001`, `1.255`, `NULL`, giá trị vượt kiểu |

Đây là quy trình phù hợp cho cả bảng quan hệ lẫn trường trong tài liệu JSON hoặc định dạng dữ liệu khác. DBMS phi quan hệ có thể cho phép lược đồ linh hoạt, nhưng **quy tắc tiền tệ và đơn vị đo vẫn cần được xác định và kiểm thử**.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Tiền là số nên dùng `FLOAT` cũng được.” | Số tiền dùng để quyết toán thường cần biểu diễn thập phân chính xác hoặc số nguyên đơn vị nhỏ nhất. |
| “`NUMERIC(18,2)` nghĩa là có 18 chữ số trước dấu thập phân.” | `18` là **tổng** số chữ số; `2` chữ số sau dấu thập phân, còn tối đa 16 chữ số trước dấu. |
| “Lưu `12500` là đủ vì mọi người biết tiền VND.” | Phải ghi nhận đơn vị, kể cả bằng hợp đồng dữ liệu hay tên trường, để tránh nhầm khi tích hợp. |
| “Tất cả tiền tệ đều có hai chữ số thập phân.” | Đơn vị nhỏ nhất và quy tắc xử lý tùy đồng tiền, hệ thống và hợp đồng thanh toán. |
| “Đơn giá và số lượng đều là số thì cứ nhân.” | Phải kiểm tra **đơn vị**: kg với VND/kg, chiếc với VND/chiếc. |
| “Dùng `NUMERIC` là không cần quy tắc làm tròn.” | Vẫn phải chốt **thời điểm, độ phân giải và phương pháp làm tròn**. |
| “Làm tròn từng dòng luôn bằng làm tròn tổng.” | Hai cách có thể cho kết quả khác nhau. |
| “`0` và `NULL` đều là không có tiền.” | `0` là số tiền bằng không; `NULL` thể hiện giá trị vắng mặt hoặc chưa biết theo ngữ nghĩa đã định. |
| “Chỉ mục hoặc giao dịch sửa được đơn vị đã nhập sai.” | Chỉ mục hỗ trợ truy cập; giao dịch hỗ trợ tính nhất quán thao tác. Cả hai không thể tự suy ra đơn vị đúng của số liệu nguồn. |
| “Dùng số thập phân trong DB là chắc chắn API không bị mất chính xác.” | Một hệ thống nhận có thể parse sang floating-point hoặc chuyển đổi đơn vị sai. Cần hợp đồng API và kiểm thử xuyên hệ thống. |

## 13. Bài tập tự kiểm tra

**Câu 1.** Một đơn hàng có `amount_minor = 1234`, `currency = USD` và hợp đồng quy định hai chữ số thập phân. Số tiền hiển thị là bao nhiêu USD?

**Câu 2.** Vì sao không nên dùng `DOUBLE PRECISION` làm kiểu mặc định cho số tiền quyết toán?

**Câu 3.** `NUMERIC(12,3)` cho phép tối đa bao nhiêu chữ số trước dấu thập phân? Có phù hợp để lưu khối lượng theo kg đến 0,001 kg không?

**Câu 4.** Một cảm biến gửi `1250` gram; phần mềm đang lưu `quantity_kg`. Giá trị hợp lệ cần ghi là bao nhiêu?

**Câu 5.** Có hai khoản `100 USD` và `100 EUR`. Có thể `SUM` chúng để báo cáo tổng doanh thu bằng một con số không? Cần thêm thông tin gì?

**Câu 6.** Hai dòng hàng mỗi dòng phát sinh tiền thuế 0,5 VND. Nếu chính sách làm tròn nửa lên về VND nguyên, hãy so sánh làm tròn từng dòng với làm tròn tổng.

**Câu 7.** Bảng có trường `quantity NUMERIC(18,3)` và `unit_code = 'pcs'`. Vì sao cần ràng buộc bổ sung nếu bán theo chiếc nguyên?

**Câu 8.** Một hệ thống lưu số tiền đã chốt bằng `BIGINT`. Khi truyền số nguyên rất lớn qua ứng dụng JavaScript, cần chú ý điều gì?

**Câu 9.** Dữ liệu ở hai nguồn đều có trường `price`: nguồn A dùng cent, nguồn B dùng USD. Cách nào để tổng hợp đúng?

**Câu 10.** Giá trị `balance = NULL` có chắc đồng nghĩa số dư bằng 0 không? Vì sao?

### Đáp án gợi ý

1. **12,34 USD**: `1234 / 100`.
2. Vì nhị phân floating-point không biểu diễn chính xác nhiều phân số thập phân; sai số có thể tích lũy và tạo khó khăn khi đối soát hoặc làm tròn.
3. Tối đa **9 chữ số trước dấu thập phân**; phù hợp để biểu diễn tới 0,001 kg nếu dải giá trị đủ và độ chính xác nguồn đo đáp ứng.
4. `1250 / 1000 = 1.250 kg`.
5. **Không cộng trực tiếp thành một tiền tệ duy nhất.** Cần quy đổi có cặp tiền, chiều, tỷ giá, thời điểm và quy tắc làm tròn, hoặc báo cáo riêng từng đồng.
6. Làm tròn từng dòng: **1 + 1 = 2 VND**. Làm tròn tổng: `ROUND(0.5 + 0.5) = 1 VND` theo nửa lên.
7. Vì `NUMERIC(18,3)` vẫn cho phép `1.500`; cần điều kiện số lượng nguyên khi đơn vị là `pcs`.
8. `Number` có giới hạn chính xác với số nguyên lớn hơn **2^53 − 1**; cân nhắc dùng chuỗi hoặc kiểu số nguyên lớn theo hợp đồng API.
9. Xác định đơn vị chuẩn, **chia nguồn cent cho 100** khi quy đổi sang USD (nếu đúng hợp đồng nguồn A), rồi mới tổng hợp và đối soát.
10. **Không.** `NULL` biểu thị không có giá trị được ghi nhận hoặc chưa biết theo quy ước, khác với giá trị số `0`.

## Ghi nhớ

- **Số tiền, số lượng và số đo phải có đơn vị và quy tắc diễn giải rõ ràng.**
- Với tiền cần đối soát, ưu tiên **số nguyên theo đơn vị nhỏ nhất** hoặc **`NUMERIC/DECIMAL` chính xác**, theo hợp đồng dữ liệu cụ thể.
- `NUMERIC(p,s)` phân biệt **tổng số chữ số** và **chữ số thập phân**; kiểu số phải đủ dải giá trị và độ phân giải.
- **Đơn giá luôn gắn với đơn vị số lượng**; mọi phép quy đổi phải được thực hiện trước khi cộng hoặc nhân các giá trị không cùng đơn vị.
- **Làm tròn là quy tắc nghiệp vụ**, phải xác định thời điểm, độ phân giải và phương pháp; làm tròn từng dòng có thể khác làm tròn cả tổng.
- **Kiểu dữ liệu, ràng buộc, giao dịch, API và mô hình phân tích** cần cùng tuân một hợp đồng về đơn vị, cách tính và khả năng truy vết.
