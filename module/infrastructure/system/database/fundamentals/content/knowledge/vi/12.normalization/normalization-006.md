# Dạng chuẩn thứ hai (2NF) và phụ thuộc vào một phần khóa

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phát biểu đúng **dạng chuẩn thứ hai (Second Normal Form — 2NF)** dựa trên dạng chuẩn thứ nhất, khóa ứng viên và phụ thuộc hàm.
2. Phân biệt **phụ thuộc hàm đầy đủ** với **phụ thuộc hàm vào một phần khóa ứng viên**, đặc biệt đối với khóa ghép.
3. Xác định **thuộc tính nguyên tố (prime attribute)** và **thuộc tính không nguyên tố (non-prime attribute)** khi kiểm tra 2NF.
4. Phân tích các bất thường khi thêm, sửa, xóa dữ liệu do lặp thông tin và phân rã bảng để khắc phục.
5. Hiện thực hóa các bảng sau phân rã bằng `PRIMARY KEY`, `FOREIGN KEY` và SQL; giải thích tại sao 2NF **chưa đồng nghĩa** với 3NF.

Đây là bài trong chương **Chuẩn hóa dữ liệu** thuộc module `DATABASE_FUNDAMENTALS`. Các khái niệm về mô hình quan hệ, thuộc tính, khóa, ràng buộc và SQL đều được sử dụng để thiết kế lược đồ dễ hiểu, giảm trùng lặp và duy trì tính toàn vẹn khi nhiều giao dịch cùng cập nhật dữ liệu.

## 1. Từ bài toán đăng ký học phần đến dấu hiệu chưa chuẩn hóa

Giả sử một hệ thống đào tạo lưu mọi thông tin đăng ký học phần vào **một bảng duy nhất**:

```text
DANG_KY_TONG_HOP(
    ma_sv,
    ho_ten_sv,
    ma_hp,
    ten_hp,
    so_tin_chi,
    hoc_ky,
    diem
)
```

Một trạng thái dữ liệu:

| ma_sv | ho_ten_sv | ma_hp | ten_hp | so_tin_chi | hoc_ky | diem |
| --- | --- | --- | --- | ---: | --- | ---: |
| SV01 | Nguyễn An | DB101 | Cơ sở dữ liệu | 3 | 2026-1 | 8.5 |
| SV01 | Nguyễn An | NET102 | Mạng máy tính | 3 | 2026-1 | 9.0 |
| SV02 | Trần Bình | DB101 | Cơ sở dữ liệu | 3 | 2026-1 | 7.5 |
| SV01 | Nguyễn An | DB101 | Cơ sở dữ liệu | 3 | 2026-2 | `NULL` |

**Giả định nghiệp vụ của ví dụ:**

- Mỗi sinh viên có mã `ma_sv` duy nhất; tại thời điểm đang xét, mã đó xác định họ tên hiện hành.
- Mỗi học phần có mã `ma_hp` duy nhất; mã học phần xác định tên và số tín chỉ theo danh mục hiện hành.
- Một sinh viên có thể học lại cùng học phần ở **học kỳ khác**, nhưng không đăng ký hai lần cùng học phần trong cùng học kỳ.
- Điểm `diem` là kết quả gắn với **lần đăng ký**; `NULL` biểu thị chưa có điểm.

Vì vậy, một **khóa ứng viên** của bảng là:

\[
K = \{\text{ma\_sv},\text{ma\_hp},\text{hoc\_ky}\}.
\]

Chỉ `ma_sv` không đủ định danh dòng vì một sinh viên có nhiều đăng ký. Chỉ `ma_hp` cũng không đủ vì nhiều sinh viên cùng học phần. Cặp `(ma_sv, ma_hp)` cũng không đủ vì có thể học lại ở học kỳ khác.

Nhưng nhìn kỹ hơn, **họ tên sinh viên** không phụ thuộc vào mã học phần hoặc học kỳ; **tên học phần** không phụ thuộc vào sinh viên đăng ký. Chúng chỉ phụ thuộc vào **một phần khóa ghép**. Đó là vấn đề mà 2NF muốn xử lý.

## 2. Những khái niệm cần nắm trước khi kiểm tra 2NF

### 2.1. Phụ thuộc hàm (functional dependency — FD)

Trong lược đồ quan hệ `R`, ký hiệu:

\[
X \rightarrow Y
\]

được đọc là **`X` xác định hàm `Y`**: ở mọi trạng thái hợp lệ của quan hệ, **hai bộ có cùng giá trị trên `X` phải có cùng giá trị trên `Y`**.

Ví dụ, nếu mã sinh viên định danh một hồ sơ sinh viên:

\[
\text{ma\_sv} \rightarrow \text{ho\_ten\_sv}.
\]

Đọc là: biết `ma_sv` thì xác định được `ho_ten_sv` ở trạng thái dữ liệu hiện tại theo quy tắc nghiệp vụ. Không có nghĩa họ tên không bao giờ được thay đổi; nếu họ tên đổi, mọi nơi lưu cùng thông tin hiện hành phải nhất quán.

Tương tự:

\[
\text{ma\_hp} \rightarrow \{\text{ten\_hp},\text{so\_tin\_chi}\}.
\]

Và theo giả định một lần đăng ký trong mỗi học kỳ:

\[
\{\text{ma\_sv},\text{ma\_hp},\text{hoc\_ky}\}\rightarrow \text{diem}.
\]

**Phụ thuộc hàm là quy tắc về mọi trạng thái hợp lệ**, không phải điều rút ra chắc chắn chỉ từ vài hàng dữ liệu mẫu. Dữ liệu mẫu có thể giúp **bác bỏ** một FD nếu tìm thấy phản ví dụ, nhưng không thể tự chứng minh FD đó sẽ luôn đúng về sau.

### 2.2. Siêu khóa, khóa ứng viên và khóa ghép

- **Siêu khóa:** một tập thuộc tính đủ xác định duy nhất một bộ trong quan hệ.
- **Khóa ứng viên:** một siêu khóa **tối thiểu**; bỏ bất kỳ thuộc tính nào thì tập còn lại không còn bảo đảm định danh.
- **Khóa chính:** một khóa ứng viên được chọn làm khóa định danh chính khi thiết kế bảng.
- **Khóa ghép:** một khóa có từ hai thuộc tính trở lên.

Trong ví dụ này, `{ma_sv, ma_hp, hoc_ky}` là khóa ứng viên ghép. Còn `{ma_sv, ma_hp, hoc_ky, ho_ten_sv}` là siêu khóa **không tối thiểu**, vì thêm họ tên là dư thừa để định danh.

### 2.3. Thuộc tính nguyên tố và không nguyên tố

**Thuộc tính nguyên tố (prime attribute)** là thuộc tính xuất hiện trong **ít nhất một khóa ứng viên**. **Thuộc tính không nguyên tố (non-prime attribute)** là thuộc tính **không thuộc bất kỳ khóa ứng viên nào**.

Theo giả định bảng `DANG_KY_TONG_HOP` chỉ có khóa ứng viên `K` nêu trên:

| Loại thuộc tính | Các thuộc tính trong ví dụ |
| --- | --- |
| **Nguyên tố** | `ma_sv`, `ma_hp`, `hoc_ky` |
| **Không nguyên tố** | `ho_ten_sv`, `ten_hp`, `so_tin_chi`, `diem` |

Lưu ý: “nguyên tố” ở đây **không có nghĩa** “thuộc khóa chính duy nhất”; phải xem **tất cả khóa ứng viên**. Tương tự, “không nguyên tố” không có nghĩa giá trị thấp hoặc không quan trọng về nghiệp vụ.

## 3. Phụ thuộc hàm đầy đủ và phụ thuộc một phần khóa

### 3.1. Phụ thuộc hàm đầy đủ (full functional dependency)

Giả sử `X \rightarrow A`. Ta nói `A` **phụ thuộc hàm đầy đủ vào `X`** khi:

1. `X` xác định `A`; và
2. **không có tập con thực sự nào của `X`** vẫn xác định được `A`.

Viết theo ngôn ngữ tập hợp:

\[
X\rightarrow A
\quad \text{và} \quad
\forall X' \subsetneq X,\ X'\not\rightarrow A.
\]

Với điểm học phần trong ví dụ, ta **giả định**:

\[
\{\text{ma\_sv},\text{ma\_hp},\text{hoc\_ky}\}
\rightarrow \text{diem}
\]

là phụ thuộc **đầy đủ**: muốn biết điểm của một lần học cụ thể, cần cả sinh viên, học phần và học kỳ. Không một phần đúng nghĩa nào của khóa này xác định được điểm trong mọi trạng thái hợp lệ.

### 3.2. Phụ thuộc vào một phần khóa (partial dependency)

Một thuộc tính `A` **phụ thuộc một phần vào khóa ứng viên `K`** nếu `K` xác định `A`, nhưng tồn tại **một tập con thực sự `X` của `K`** sao cho:

\[
X \subsetneq K
\quad \text{và} \quad
X\rightarrow A.
\]

Với khóa ứng viên:

```text
K = (ma_sv, ma_hp, hoc_ky)
```

ta có:

```text
ma_sv                -> ho_ten_sv
ma_hp                -> ten_hp
ma_hp                -> so_tin_chi
(ma_sv, ma_hp, hoc_ky) -> diem
```

Vì `{ma_sv}` và `{ma_hp}` đều là tập con thực sự của `K`, ba thuộc tính `ho_ten_sv`, `ten_hp` và `so_tin_chi` **phụ thuộc vào một phần khóa ứng viên**. Ngược lại, theo giả định, `diem` cần đủ cả ba thành phần của `K` nên không có phụ thuộc một phần theo kiểu này.

```mermaid
flowchart LR
    K["Khóa ứng viên:<br/>ma_sv + ma_hp + hoc_ky"]
    SV["ma_sv"] --> TEN["ho_ten_sv"]
    HP["ma_hp"] --> TENHP["ten_hp"]
    HP --> TC["so_tin_chi"]
    K --> DIEM["diem"]
    SV -.-> K
    HP -.-> K
```

*Sơ đồ diễn tả các phụ thuộc hàm trong phạm vi ví dụ. Mũi tên nét đứt chỉ `ma_sv` và `ma_hp` là những thành phần của khóa ứng viên; không phải là quan hệ khóa ngoại.*

### 3.3. Hai nhầm lẫn cần tránh

**Nhầm lẫn 1 — “Phụ thuộc một phần” là giá trị chỉ được điền một phần.** Không đúng. “Một phần” nói về **tập thuộc tính ở vế trái của phụ thuộc hàm** so với khóa ghép, không phải dữ liệu trống hay `NULL`.

**Nhầm lẫn 2 — Mọi thuộc tính phụ thuộc vào khóa đều là phụ thuộc đầy đủ.** Không đúng. Từ `K\rightarrow A` mới biết khóa xác định `A`; phải kiểm tra **mọi tập con thực sự** của `K` trước khi kết luận phụ thuộc đầy đủ.

## 4. Định nghĩa chính xác của dạng chuẩn thứ hai (2NF)

Một lược đồ quan hệ ở **2NF** khi:

1. Nó đã ở **dạng chuẩn thứ nhất (1NF)** theo cách diễn giải quan hệ đang sử dụng.
2. **Mọi thuộc tính không nguyên tố đều phụ thuộc hàm đầy đủ vào mọi khóa ứng viên** của quan hệ; nói cách khác, **không tồn tại thuộc tính không nguyên tố phụ thuộc hàm vào một tập con thực sự của bất kỳ khóa ứng viên nào**.

Phát biểu ngắn gọn:

> **2NF = 1NF + không có phụ thuộc một phần của thuộc tính không nguyên tố vào khóa ứng viên.**

Điểm dễ bị bỏ sót là **“mọi khóa ứng viên”**, không chỉ khóa được chọn làm `PRIMARY KEY`. Nếu bảng có nhiều khóa ứng viên, phải kiểm tra từng khóa.

Trong `DANG_KY_TONG_HOP`, `ho_ten_sv`, `ten_hp`, `so_tin_chi` là thuộc tính không nguyên tố và mỗi thuộc tính phụ thuộc vào tập con của khóa ghép. Vì vậy, dưới các giả định đã nêu, bảng **không đạt 2NF**, ngay cả khi các ô lưu mỗi giá trị đơn và bảng không có cột lặp.

### 4.1. Vì sao phải bắt đầu từ 1NF?

Nếu một ô `ds_hoc_phan` chứa một danh sách học phần cần truy vấn và cập nhật độc lập, ta cần xử lý cách tổ chức các phần tử đó trước. 2NF tập trung vào **phụ thuộc giữa thuộc tính và các phần của khóa**, chứ không thay thế yêu cầu xác định các giá trị/nhóm lặp hợp lý trong 1NF.

Trong ví dụ, mỗi hàng tương ứng **một lần đăng ký** và `ma_hp` chỉ chứa một mã học phần, nên ta đã có một cấu trúc hàng phù hợp để phân tích FD và 2NF.

## 5. Bất thường dữ liệu xuất phát từ phụ thuộc một phần

Khi dữ liệu mô tả **sinh viên** và **học phần** bị lặp trên từng **lần đăng ký**, hệ thống gặp các bất thường (*anomalies*).

### 5.1. Bất thường khi cập nhật (update anomaly)

Sinh viên `SV01` đổi họ tên từ “Nguyễn An” thành “Nguyễn Minh An”. Trong bảng tổng hợp, `SV01` đang xuất hiện ở ba hàng. Nếu một lệnh chỉ cập nhật hai hàng, dữ liệu sẽ thành:

```text
SV01 | Nguyễn Minh An | DB101  | 2026-1
SV01 | Nguyễn Minh An | NET102 | 2026-1
SV01 | Nguyễn An      | DB101  | 2026-2
```

Một mã sinh viên giờ có **hai họ tên hiện hành**, vi phạm `ma_sv → ho_ten_sv`.

Tương tự, nếu tên học phần `DB101` được sửa, mọi hàng đăng ký học phần đó phải đổi cùng lúc; bỏ sót một hàng làm dữ liệu mâu thuẫn.

### 5.2. Bất thường khi thêm (insert anomaly)

Phòng đào tạo muốn thêm học phần mới `AI201` nhưng **chưa có sinh viên đăng ký**. Trong bảng tổng hợp với khóa chính `(ma_sv,ma_hp,hoc_ky)` và `ma_sv` bắt buộc, không thể thêm một hàng “chỉ chứa thông tin học phần” mà vẫn biểu diễn một lần đăng ký hợp lệ.

Tương tự, một sinh viên chưa đăng ký học phần nào cũng khó được lưu nếu hệ thống chỉ có bảng đăng ký tổng hợp.

### 5.3. Bất thường khi xóa (delete anomaly)

Nếu xóa **lần đăng ký cuối cùng** của `NET102`, thông tin `ten_hp` và `so_tin_chi` của học phần cũng mất khỏi bảng tổng hợp, dù học phần vẫn tồn tại theo nghiệp vụ.

**Gốc rễ:** Dữ liệu của các loại đối tượng có vòng đời khác nhau đang bị ràng buộc vào cùng một hàng đăng ký. Tách đúng phụ thuộc giúp chúng được lưu độc lập.

| Bất thường | Dấu hiệu | Nguyên nhân liên quan 2NF |
| --- | --- | --- |
| Cập nhật | Tên sinh viên/học phần bị lệch giữa các hàng. | Thuộc tính phụ thuộc chỉ một thành phần khóa nhưng lặp theo toàn bộ khóa. |
| Thêm | Không tạo được học phần khi chưa có đăng ký. | Đối tượng học phần phải “đi ké” hàng đăng ký. |
| Xóa | Xóa đăng ký cuối làm mất thông tin học phần. | Dữ liệu học phần không có nơi lưu độc lập. |

Các bất thường không chỉ gây tốn dung lượng: chúng tạo ra rủi ro **tính toàn vẹn, kết quả truy vấn sai và cập nhật đồng thời khó kiểm soát**.

## 6. Phân rã thành các quan hệ đạt 2NF

Dựa trên các phụ thuộc hàm đã nhận diện, ta tách thành:

```text
SINH_VIEN(
    ma_sv,          -- PK
    ho_ten_sv
)

HOC_PHAN(
    ma_hp,          -- PK
    ten_hp,
    so_tin_chi
)

DANG_KY(
    ma_sv,          -- một phần PK và FK -> SINH_VIEN
    ma_hp,          -- một phần PK và FK -> HOC_PHAN
    hoc_ky,         -- một phần PK
    diem
)
-- PK của DANG_KY: (ma_sv, ma_hp, hoc_ky)
```

```mermaid
erDiagram
    SINH_VIEN ||--o{ DANG_KY : "dang_ky"
    HOC_PHAN ||--o{ DANG_KY : "duoc_hoc"
    SINH_VIEN {
        varchar ma_sv PK
        text ho_ten_sv
    }
    HOC_PHAN {
        varchar ma_hp PK
        text ten_hp
        integer so_tin_chi
    }
    DANG_KY {
        varchar ma_sv PK, FK
        varchar ma_hp PK, FK
        varchar hoc_ky PK
        numeric diem
    }
```

### 6.1. Vì sao việc tách này giải quyết phụ thuộc một phần?

**Quan hệ `SINH_VIEN`:** `ma_sv` là khóa chính, `ho_ten_sv` phụ thuộc vào `ma_sv`. Không còn cột mã học phần/học kỳ làm thành phần khóa dư trong quan hệ sinh viên.

**Quan hệ `HOC_PHAN`:** `ma_hp` là khóa chính, `ten_hp` và `so_tin_chi` phụ thuộc vào mã học phần. Sửa tên học phần chỉ cần thực hiện trên **một hàng học phần**.

**Quan hệ `DANG_KY`:** `(ma_sv, ma_hp, hoc_ky)` là khóa chính ghép, còn `diem` theo giả định phụ thuộc đầy đủ vào **cả ba thành phần**. Tên sinh viên và tên học phần đã không còn được lặp trong các hàng đăng ký.

Thêm sinh viên hoặc học phần giờ không đòi tạo một đăng ký giả. Xóa đăng ký cuối cùng không xóa bản ghi sinh viên/học phần độc lập.

### 6.2. Cài đặt với PostgreSQL

```sql
CREATE TABLE sinh_vien (
    ma_sv VARCHAR(20) PRIMARY KEY,
    ho_ten_sv TEXT NOT NULL
);

CREATE TABLE hoc_phan (
    ma_hp VARCHAR(20) PRIMARY KEY,
    ten_hp TEXT NOT NULL,
    so_tin_chi INTEGER NOT NULL CHECK (so_tin_chi > 0)
);

CREATE TABLE dang_ky (
    ma_sv VARCHAR(20) NOT NULL
        REFERENCES sinh_vien(ma_sv) ON DELETE RESTRICT,
    ma_hp VARCHAR(20) NOT NULL
        REFERENCES hoc_phan(ma_hp) ON DELETE RESTRICT,
    hoc_ky VARCHAR(20) NOT NULL,
    diem NUMERIC(4, 2) CHECK (diem BETWEEN 0 AND 10),
    PRIMARY KEY (ma_sv, ma_hp, hoc_ky)
);
```

Các ràng buộc phục vụ hai mục đích:

- `PRIMARY KEY` bảo vệ tính duy nhất của **từng thực thể và từng lần đăng ký**.
- `FOREIGN KEY` ngăn tạo đăng ký trỏ đến sinh viên/học phần không tồn tại; `CHECK` giới hạn miền tín chỉ và điểm.

`diem` cho phép `NULL` để lưu đăng ký **chưa có kết quả**. `CHECK (diem BETWEEN 0 AND 10)` của PostgreSQL không tự cấm `NULL`; nếu nghiệp vụ cần điểm bắt buộc ở trạng thái đã hoàn thành, phải thiết kế thêm trạng thái và quy tắc tương ứng.

### 6.3. Thêm dữ liệu

```sql
INSERT INTO sinh_vien (ma_sv, ho_ten_sv) VALUES
    ('SV01', 'Nguyễn An'),
    ('SV02', 'Trần Bình');

INSERT INTO hoc_phan (ma_hp, ten_hp, so_tin_chi) VALUES
    ('DB101', 'Cơ sở dữ liệu', 3),
    ('NET102', 'Mạng máy tính', 3);

INSERT INTO dang_ky (ma_sv, ma_hp, hoc_ky, diem) VALUES
    ('SV01', 'DB101',  '2026-1', 8.5),
    ('SV01', 'NET102', '2026-1', 9.0),
    ('SV02', 'DB101',  '2026-1', 7.5),
    ('SV01', 'DB101',  '2026-2', NULL);
```

### 6.4. Tái tạo góc nhìn tổng hợp bằng `JOIN`

Ứng dụng vẫn có thể lấy kết quả chứa tên sinh viên, tên học phần và điểm, nhưng không phải lưu trùng các trường đó trong từng đăng ký:

```sql
SELECT dk.ma_sv,
       sv.ho_ten_sv,
       dk.ma_hp,
       hp.ten_hp,
       hp.so_tin_chi,
       dk.hoc_ky,
       dk.diem
FROM dang_ky AS dk
JOIN sinh_vien AS sv ON sv.ma_sv = dk.ma_sv
JOIN hoc_phan AS hp ON hp.ma_hp = dk.ma_hp
ORDER BY dk.ma_sv, dk.ma_hp, dk.hoc_ky;
```

Do các bảng cha có khóa duy nhất và bảng đăng ký có khóa ngoại hợp lệ, mỗi hàng đăng ký khớp **đúng một** hàng sinh viên và **đúng một** hàng học phần. Trong điều kiện giả định của ví dụ, phép `JOIN` tái tạo đúng thông tin đã có trong các hàng đăng ký ban đầu.

### 6.5. Cập nhật và xóa sau phân rã

```sql
-- Đổi tên sinh viên ở một nơi:
UPDATE sinh_vien
SET ho_ten_sv = 'Nguyễn Minh An'
WHERE ma_sv = 'SV01';

-- Đổi tên học phần ở một nơi:
UPDATE hoc_phan
SET ten_hp = 'Cơ sở dữ liệu nền tảng'
WHERE ma_hp = 'DB101';

-- Xóa một lần đăng ký mà không xóa hồ sơ học phần:
DELETE FROM dang_ky
WHERE ma_sv = 'SV01'
  AND ma_hp = 'NET102'
  AND hoc_ky = '2026-1';
```

Nếu có thêm quy tắc lưu lịch sử kết quả học tập, quyền chỉnh sửa điểm hoặc thời gian đăng ký, đó là các **ràng buộc nghiệp vụ bổ sung**; 2NF không tự định nghĩa chúng.

## 7. Phân rã đúng phải xét tính không mất mát và bảo toàn phụ thuộc

Chuẩn hóa không có nghĩa cứ chia bảng thành các phần nhỏ là tốt. Phải kiểm tra hai tiêu chí quan trọng:

### 7.1. Kết nối không mất mát (lossless-join decomposition)

**Không mất mát** nghĩa là khi nối các quan hệ sau phân rã theo các điều kiện phù hợp, ta không tạo **bộ đăng ký giả** và không làm mất các bộ đăng ký hợp lệ vốn có trong quan hệ gốc.

Với ví dụ này, `SINH_VIEN.ma_sv` và `HOC_PHAN.ma_hp` là khóa duy nhất, còn `DANG_KY` tham chiếu các khóa đó. Khi nối `DANG_KY` với hai bảng cha, mỗi đăng ký ghép chính xác một sinh viên và một học phần. Nhờ vậy ta không phải suy đoán tên sinh viên/học phần từ văn bản bị lặp.

**Lưu ý phạm vi:** Sau khi tách, bảng `SINH_VIEN` có thể lưu **sinh viên chưa đăng ký**, bảng `HOC_PHAN` có thể lưu **học phần chưa có ai học**. Một `INNER JOIN` khởi đầu từ `DANG_KY` sẽ chỉ trả dữ liệu của **những lần đăng ký**; đây không phải dấu hiệu mất dữ liệu trong thiết kế mới. Nó là kết quả của việc mỗi loại thực thể đã được lưu độc lập.

### 7.2. Bảo toàn phụ thuộc (dependency preservation)

Các phụ thuộc quan trọng cần có nơi thực thi hợp lý:

| Phụ thuộc nghiệp vụ | Bảng sau tách | Ràng buộc tương ứng |
| --- | --- | --- |
| `ma_sv → ho_ten_sv` | `SINH_VIEN` | `PRIMARY KEY(ma_sv)`. |
| `ma_hp → ten_hp, so_tin_chi` | `HOC_PHAN` | `PRIMARY KEY(ma_hp)`. |
| `(ma_sv, ma_hp, hoc_ky) → diem` | `DANG_KY` | `PRIMARY KEY(ma_sv, ma_hp, hoc_ky)`. |
| Mọi đăng ký tham chiếu sinh viên/học phần có thật. | `DANG_KY` → hai bảng cha | Hai `FOREIGN KEY`. |

Trong ví dụ này, các phụ thuộc hàm cốt lõi được biểu diễn ngay trong các bảng tương ứng. Với một bài toán phức tạp hơn, phân rã có thể không đồng thời đạt mọi mục tiêu (dạng chuẩn cao, không mất mát, bảo toàn tất cả phụ thuộc); cần phân tích trước khi áp dụng.

## 8. Ví dụ thứ hai: hàng tồn kho theo kho và sản phẩm

Xét lược đồ:

```text
TON_KHO_TONG_HOP(
    ma_kho,
    ten_kho,
    ma_san_pham,
    ten_san_pham,
    so_luong
)
```

**Giả định:**

- Mỗi sản phẩm có một mã duy nhất; tên sản phẩm hiện hành được xác định bởi mã đó.
- Mỗi kho có một mã duy nhất; tên kho hiện hành được xác định bởi mã kho.
- Mỗi cặp `(ma_kho, ma_san_pham)` có một số lượng tồn kho hiện tại.

Do đó:

```text
(ma_kho, ma_san_pham) -> so_luong
ma_kho                 -> ten_kho
ma_san_pham            -> ten_san_pham
```

Nếu khóa ứng viên là `(ma_kho, ma_san_pham)`, hai tên `ten_kho` và `ten_san_pham` phụ thuộc vào **từng thành phần riêng** của khóa. Bảng có vấn đề 2NF tương tự ví dụ đăng ký học phần.

Thiết kế sau khi tách:

```text
KHO(ma_kho, ten_kho)
SAN_PHAM(ma_san_pham, ten_san_pham)
TON_KHO(ma_kho, ma_san_pham, so_luong)
```

```sql
-- Ví dụ độc lập, PostgreSQL
CREATE TABLE kho (
    ma_kho VARCHAR(20) PRIMARY KEY,
    ten_kho TEXT NOT NULL
);

CREATE TABLE san_pham (
    ma_san_pham VARCHAR(20) PRIMARY KEY,
    ten_san_pham TEXT NOT NULL
);

CREATE TABLE ton_kho (
    ma_kho VARCHAR(20) NOT NULL REFERENCES kho(ma_kho),
    ma_san_pham VARCHAR(20) NOT NULL REFERENCES san_pham(ma_san_pham),
    so_luong INTEGER NOT NULL CHECK (so_luong >= 0),
    PRIMARY KEY (ma_kho, ma_san_pham)
);
```

Hệ thống thay tên kho hoặc tên sản phẩm tại một nơi; mỗi hàng tồn kho chỉ lưu những gì gắn với **cặp kho–sản phẩm**. Dù vậy, 2NF không tự giải quyết bài toán **hai giao dịch đồng thời cùng trừ tồn kho**: hệ thống vẫn cần giao dịch, điều kiện cập nhật, khóa và mức cô lập phù hợp.

## 9. Ba điểm dễ nhầm khi đánh giá 2NF

### 9.1. Khóa chỉ có một thuộc tính: thường không có phụ thuộc một phần

Xét lược đồ:

```text
NHAN_VIEN(ma_nv, ma_phong, ten_phong)
```

Giả định `ma_nv` là **khóa ứng viên duy nhất**. Khi đó không có tập con thực sự **không rỗng** của khóa `{ma_nv}` để gây ra phụ thuộc một phần kiểu thông thường. Vì vậy, nếu bảng đã thỏa 1NF và các FD thích hợp, nó **đạt 2NF**, dù có thể vẫn dư thừa dữ liệu phòng ban.

Ví dụ:

```text
ma_nv   -> ma_phong
ma_phong -> ten_phong
```

Ở đây `ten_phong` phụ thuộc **bắc cầu** vào `ma_nv` thông qua `ma_phong`. Đây là loại vấn đề được phân tích tiếp ở **dạng chuẩn thứ ba (3NF)**, chứ không nhất thiết là lỗi 2NF.

> Có một khóa ứng viên đơn **không bảo đảm** bảng đã đạt 3NF, BCNF hay không có dư thừa.

### 9.2. Có khóa chính `id` tự sinh không tự “chữa” lỗi 2NF

Giả sử ta thêm cột `id` tự tăng vào `DANG_KY_TONG_HOP`:

```text
DANG_KY_TONG_HOP(
    id, ma_sv, ho_ten_sv, ma_hp, ten_hp,
    so_tin_chi, hoc_ky, diem
)
```

Thiết kế có hai ràng buộc duy nhất bắt buộc:

```sql
-- Minh họa cấu trúc, không phải lệnh áp dụng lên bảng đã tạo ở trên.
id BIGINT PRIMARY KEY,
ma_sv VARCHAR(20) NOT NULL,
ma_hp VARCHAR(20) NOT NULL,
hoc_ky VARCHAR(20) NOT NULL,
UNIQUE (ma_sv, ma_hp, hoc_ky)
```

Khi đó có **ít nhất hai khóa ứng viên**:

- `{id}` — được chọn làm khóa chính.
- `{ma_sv, ma_hp, hoc_ky}` — khóa ứng viên ghép theo nghiệp vụ.

Trong khi đó, `ma_sv → ho_ten_sv` vẫn là phụ thuộc vào **một phần khóa ứng viên ghép**. Theo định nghĩa chính xác xét **mọi khóa ứng viên**, bảng vẫn **vi phạm 2NF**, dù khóa chính `id` chỉ có một cột.

**Ngược lại**, nếu hệ thống chỉ khai báo `id` duy nhất và **không có quy tắc nghiệp vụ nào** khiến bộ ba là khóa ứng viên, cần xác định lại ngữ nghĩa dữ liệu; không thể tự suy rằng bộ ba chắc chắn là khóa chỉ từ dữ liệu mẫu. Cột ID không làm biến mất những bất thường cập nhật, nhưng kết luận hình thức về 2NF phải dựa trên **các khóa ứng viên thực sự**.

### 9.3. Thuộc tính nguyên tố và thuộc tính không nguyên tố

Một số tài liệu nhập môn diễn đạt 2NF là “mọi thuộc tính **không khóa** phải phụ thuộc vào **toàn bộ khóa chính**”. Cách nói này thuận tiện khi chỉ có **một khóa ứng viên**, nhưng có thể gây sai sót nếu có nhiều khóa ứng viên và những thuộc tính cùng tham gia khóa khác nhau.

Định nghĩa chuẩn chặt hơn dùng **thuộc tính không nguyên tố** và **mọi khóa ứng viên**. Một thuộc tính tham gia bất kỳ khóa ứng viên nào được gọi là **nguyên tố**, ngay cả khi nó không nằm trong khóa chính được chọn.

| Câu hỏi kiểm tra | Cách trả lời chính xác |
| --- | --- |
| “Có cột `id` làm PK nên chắc chắn đạt 2NF?” | Chưa đủ; phải tìm **tất cả khóa ứng viên**. |
| “Khóa ứng viên ghép có thể tồn tại cùng khóa đơn?” | Có. |
| “Phụ thuộc một phần nào cũng vi phạm 2NF?” | Điều kiện 2NF tập trung vào thuộc tính **không nguyên tố** phụ thuộc một phần khóa ứng viên. |
| “2NF bảo đảm không còn phụ thuộc bắc cầu?” | Không. Đây là một phần nội dung của 3NF. |
| “Nhìn dữ liệu mẫu không trùng là đủ xác định khóa?” | Không. Cần ràng buộc nghiệp vụ đúng với mọi trạng thái hợp lệ. |

## 10. 2NF khác 1NF và 3NF thế nào?

| Dạng chuẩn | Tập trung xử lý | Ví dụ vấn đề |
| --- | --- | --- |
| **1NF** | Cấu trúc quan hệ với thuộc tính có miền giá trị được xác định, tránh dùng nhóm lặp như nhiều cột cho cùng một tập phần tử cần thao tác độc lập. | `mon_1`, `mon_2`, `mon_3` trong một hàng sinh viên. |
| **2NF** | Không để thuộc tính **không nguyên tố** phụ thuộc vào **một phần khóa ứng viên**. | `ten_hp` chỉ phụ thuộc `ma_hp` trong bảng đăng ký có khóa ghép. |
| **3NF** | Xử lý các phụ thuộc không phù hợp giữa các thuộc tính theo điều kiện 3NF, đặc biệt tình huống phụ thuộc bắc cầu qua thuộc tính không phải siêu khóa. | `ma_nv → ma_phong → ten_phong` với `ma_phong` không phải siêu khóa và `ten_phong` không nguyên tố. |

**Mối quan hệ thứ bậc:** Một quan hệ đạt 3NF thì cũng đạt 2NF; một quan hệ đạt 2NF thì cũng đạt 1NF. Chiều ngược lại **không tự đúng**.

Không nên áp dụng khẩu hiệu “2NF xử lý phụ thuộc một phần, 3NF xử lý phụ thuộc bắc cầu” như một phép kiểm tra máy móc duy nhất: để kết luận hình thức, phải phân tích **phụ thuộc hàm và các khóa ứng viên**.

## 11. Quy trình kiểm tra 2NF cho một bảng mới

### Bước 1 — Xác nhận cấu trúc dữ liệu phù hợp để xét 1NF

Kiểm tra các giá trị và nhóm lặp: mỗi hàng biểu diễn điều gì? Những danh sách được lưu trong một ô có cần thành hàng con độc lập không? Có thể tách thành thực thể đăng ký, chi tiết đơn hay kỹ năng nhân viên không?

### Bước 2 — Liệt kê tất cả khóa ứng viên

Không chỉ ghi `PRIMARY KEY` hiện tại. Hỏi:

- Cặp/nhóm cột nào được nghiệp vụ bảo đảm duy nhất?
- Có thể bỏ bớt một thuộc tính mà vẫn định danh được hàng không?
- Có khóa tự nhiên và khóa đại diện cùng tồn tại không?
- Điều kiện `UNIQUE` có xử lý `NULL` phù hợp để làm định danh bắt buộc không?

### Bước 3 — Liệt kê các phụ thuộc hàm đáng tin cậy

Viết bằng mũi tên, ví dụ:

```text
ma_sv -> ho_ten_sv
ma_hp -> ten_hp, so_tin_chi
(ma_sv, ma_hp, hoc_ky) -> diem
```

Đối chiếu với quy tắc nghiệp vụ. Đừng suy ra “`ma_hp → so_tin_chi`” nếu số tín chỉ có thể khác nhau theo **phiên bản chương trình, thời gian hoặc loại lớp học** mà mã học phần không phân biệt.

### Bước 4 — Đánh dấu thuộc tính nguyên tố/không nguyên tố

Hợp tất cả thuộc tính thuộc **các khóa ứng viên** là tập thuộc tính nguyên tố. Các thuộc tính còn lại là không nguyên tố.

### Bước 5 — Tìm phụ thuộc từ tập con thực sự của từng khóa ứng viên

Với mỗi khóa ứng viên ghép `K`, kiểm tra xem có `X \subsetneq K` sao cho `X → A`, với `A` là thuộc tính không nguyên tố hay không. Nếu có, quan hệ **không đạt 2NF**.

### Bước 6 — Phân rã theo các phụ thuộc có ý nghĩa

Đưa các thuộc tính mô tả đối tượng độc lập về bảng của đối tượng đó, ví dụ:

```text
ma_sv -> ho_ten_sv             => SINH_VIEN
ma_hp -> ten_hp, so_tin_chi    => HOC_PHAN
khóa ghép -> diem             => DANG_KY
```

Không chia thành bảng chỉ dựa trên tên cột; mục tiêu là **đặt thuộc tính theo đúng đối tượng mà nó phụ thuộc**.

### Bước 7 — Kiểm tra kết nối và ràng buộc sau phân rã

Xác nhận không tạo bộ giả, không mất lần đăng ký, bảo toàn các FD quan trọng, đặt `PRIMARY KEY`/`UNIQUE`/`FOREIGN KEY` và xác định chính sách khi cập nhật/xóa. Kiểm tra các truy vấn thường dùng bằng `JOIN`.

### Bước 8 — Xem tiếp 3NF/BCNF và nhu cầu vận hành

2NF là **một bước**, không phải điểm kết thúc. Nếu còn phụ thuộc bắc cầu, bảng mới vẫn có thể dư thừa. Đồng thời thiết kế chỉ mục, giao dịch và cách vận hành phù hợp với tải ghi/đọc thực tế.

## 12. Những lưu ý khi triển khai trên hệ thống đã có dữ liệu

### 12.1. Cần làm sạch dữ liệu trùng/mâu thuẫn trước khi phân rã

Giả sử bảng tổng hợp hiện có:

| ma_sv | ho_ten_sv | ma_hp | hoc_ky |
| --- | --- | --- | --- |
| SV01 | Nguyễn An | DB101 | 2026-1 |
| SV01 | Nguyễn Minh An | NET102 | 2026-1 |

Nếu `ma_sv → ho_ten_sv` là quy tắc thật, dữ liệu này đang **mâu thuẫn**. Không nên vội chạy `SELECT DISTINCT ma_sv, ho_ten_sv` để tạo `SINH_VIEN`, vì nó vẫn tạo **hai hàng với cùng mã sinh viên** và gây lỗi khóa chính.

Phải xác định **giá trị đúng** từ nguồn nghiệp vụ, bản ghi chủ hoặc quy tắc đối soát, rồi mới chuyển:

1. Xác định các mã có nhiều giá trị mô tả khác nhau.
2. Quyết định giá trị đúng và ghi lại những trường hợp cần xử lý thủ công.
3. Nạp bảng sinh viên/học phần duy nhất trước, rồi nạp các lần đăng ký.
4. Thêm và kiểm chứng khóa ngoại, khóa chính và các ràng buộc khác.
5. So sánh số lượng và nội dung lần đăng ký trước/sau chuyển.

Ví dụ truy vấn **phát hiện** mã sinh viên có nhiều tên khác nhau, giả sử đã có bảng cũ `dang_ky_tong_hop`:

```sql
SELECT ma_sv,
       COUNT(DISTINCT ho_ten_sv) AS so_ten_khac_nhau
FROM dang_ky_tong_hop
GROUP BY ma_sv
HAVING COUNT(DISTINCT ho_ten_sv) > 1;
```

Trong PostgreSQL, `COUNT(DISTINCT ...)` bỏ qua `NULL`; nếu nguồn cho phép tên `NULL`, phải kiểm tra thiếu dữ liệu riêng. Đây chỉ là truy vấn chẩn đoán, **không tự sửa** phụ thuộc hàm bị vi phạm.

### 12.2. Dữ liệu lịch sử có thể đòi mô hình khác

Nếu một học phần đổi tên hoặc số tín chỉ theo năm, nhưng kết quả học tập cũ phải giữ đúng **phiên bản lúc học**, giả định đơn giản `ma_hp → ten_hp, so_tin_chi` có thể không còn phù hợp với dữ liệu lịch sử.

Một phương án là mô hình hóa **phiên bản học phần**:

```text
HOC_PHAN(ma_hp, ten_hien_tai, ...)
PHIEN_BAN_HOC_PHAN(ma_hp, phien_ban, so_tin_chi_ap_dung, ...)
DANG_KY(ma_sv, ma_hp, phien_ban, hoc_ky, diem, ...)
```

Ở đây khóa và FK phải được thiết kế lại tương ứng; `phien_ban` có thể là một phần khóa của bản ghi phiên bản học phần. Không nên chuyển toàn bộ thuộc tính theo một FD chỉ đúng với **dữ liệu hiện tại** rồi vô tình ghi đè ý nghĩa lịch sử.

### 12.3. Chuẩn hóa có đánh đổi hiệu năng

Sau phân rã, truy vấn báo cáo thường phải `JOIN` nhiều bảng hơn. Điều này không phải lỗi thiết kế: mỗi bảng bây giờ quản lý **một loại thông tin** độc lập. Tuy nhiên:

- Cần chỉ mục thích hợp cho khóa ngoại và các điều kiện lọc phổ biến.
- Giao dịch thay đổi nhiều bảng phải bảo đảm tính nguyên tử.
- Khi nạp dữ liệu theo lô, cần kiểm soát trình tự và ràng buộc.
- Với báo cáo đọc nhiều, có thể dùng view, materialized view hoặc mô hình dữ liệu phân tích riêng **khi đã đo và có lý do rõ ràng**.

Không nên **phi chuẩn hóa** chỉ để tránh viết `JOIN` khi chưa xác định chi phí và cách duy trì dữ liệu sao chép nhất quán.

## 13. Những sai lầm phổ biến

**Sai lầm 1 — “Mọi bảng có khóa ghép đều vi phạm 2NF.”**  
Không. Khóa ghép là hoàn toàn hợp lệ. Chỉ có vấn đề khi một **thuộc tính không nguyên tố** phụ thuộc vào **một tập con thực sự của khóa ứng viên**.

**Sai lầm 2 — “Chỉ cần bỏ các cột trùng tên khỏi bảng đăng ký.”**  
Không đủ. Phải tạo quan hệ phù hợp, khóa, khóa ngoại và kiểm chứng không mất dữ liệu hay tạo bộ giả.

**Sai lầm 3 — “Có ID tự tăng thì không thể có lỗi phụ thuộc một phần.”**  
Không đúng nếu còn **khóa ứng viên ghép khác** hoặc các bất thường do lưu sai thông tin. 2NF xét mọi khóa ứng viên.

**Sai lầm 4 — “2NF chỉ là quy tắc giảm số byte.”**  
Không. Mục tiêu chính là giảm dư thừa gây **bất thường cập nhật, thêm và xóa**, từ đó bảo vệ tính nhất quán.

**Sai lầm 5 — “Mỗi giá trị xuất hiện lặp là sai chuẩn hóa.”**  
Không. Mã sinh viên xuất hiện trong nhiều hàng `DANG_KY` để biểu diễn khóa ngoại là bình thường. Vấn đề là **lặp thuộc tính mô tả phụ thuộc vào bảng khác** không đúng nơi quản lý.

**Sai lầm 6 — “2NF giải quyết mọi phụ thuộc hàm.”**  
Không. Phụ thuộc bắc cầu có thể tồn tại ở một bảng đạt 2NF. Các dạng chuẩn cao hơn còn có quy tắc riêng.

**Sai lầm 7 — “Cứ nhìn dữ liệu hiện tại là xác định được mọi phụ thuộc hàm.”**  
Không. FD phản ánh quy tắc nghiệp vụ về mọi trạng thái hợp lệ; một mẫu dữ liệu nhỏ có thể chỉ tình cờ không có phản ví dụ.

**Sai lầm 8 — “Tách bảng xong thì tự bảo đảm lịch sử.”**  
Không. Khi thuộc tính thay đổi theo phiên bản/thời gian, phải mô hình hóa ngữ nghĩa lịch sử và thời điểm hiệu lực rõ ràng.

## 14. Tự kiểm tra

**Câu 1.** Cho `DON_HANG_DONG(don_id, stt_dong, ngay_dat, ma_sp, so_luong)`, khóa ứng viên `(don_id, stt_dong)` và FD `don_id → ngay_dat`. Thuộc tính `ngay_dat` có vi phạm 2NF không?

*Gợi ý đáp án:* Có, nếu `ngay_dat` là không nguyên tố. Nó phụ thuộc vào `don_id`, là **một phần** khóa ứng viên ghép. Nên đưa `ngay_dat` về bảng `DON_HANG`.

**Câu 2.** Với `DANG_KY(ma_sv, ma_hp, hoc_ky, diem)`, khóa `(ma_sv,ma_hp,hoc_ky)` và giả định điểm cần đủ ba thành phần, `diem` có phụ thuộc một phần không?

*Gợi ý đáp án:* Không; theo giả định nó phụ thuộc **đầy đủ** vào toàn bộ khóa.

**Câu 3.** Một bảng có khóa ứng viên duy nhất `{id}` và các FD `id → ma_phong`, `ma_phong → ten_phong`. Có thể đạt 2NF không? Vấn đề nào có thể còn lại?

*Gợi ý đáp án:* Có thể đạt 2NF nếu đã ở 1NF, vì khóa ứng viên đơn không có tập con không rỗng gây phụ thuộc một phần. Tuy nhiên, phụ thuộc bắc cầu có thể vi phạm **3NF**.

**Câu 4.** `NHAN_VIEN(id, ma_nv, ten_nv, ma_phong)` có `PRIMARY KEY(id)` và `UNIQUE(ma_nv)`. Cần làm gì trước khi kết luận đã đạt 2NF?

*Gợi ý đáp án:* Liệt kê **mọi khóa ứng viên** (cả `id` và `ma_nv` nếu `ma_nv` bắt buộc, duy nhất), đánh dấu thuộc tính nguyên tố/không nguyên tố và kiểm tra các FD. Chỉ nhìn khóa chính `id` không đủ để đánh giá tổng thể.

**Câu 5.** Nếu dữ liệu `SV01` có hai họ tên trong bảng đăng ký, vì sao `SELECT DISTINCT ma_sv, ho_ten_sv` không tạo được bảng sinh viên hợp lệ với khóa `ma_sv`?

*Gợi ý đáp án:* Vì hai cặp `(SV01, tên A)` và `(SV01, tên B)` vẫn khác nhau theo cặp cột nhưng trùng `ma_sv`. Cần đối soát quy tắc `ma_sv → ho_ten_sv` và chọn giá trị đúng.

**Câu 6.** Tách bảng đăng ký tổng hợp thành `SINH_VIEN`, `HOC_PHAN`, `DANG_KY` làm thế nào để vẫn hiển thị danh sách đăng ký gồm tên sinh viên và tên học phần?

*Gợi ý đáp án:* Dùng `JOIN` từ `DANG_KY` sang hai bảng theo khóa ngoại, không lưu trùng tên trong `DANG_KY`.

**Câu 7.** Trong bảng tồn kho, `(ma_kho,ma_sp) → so_luong`, `ma_kho → ten_kho`, `ma_sp → ten_sp`. Nên tách thành những bảng nào?

*Gợi ý đáp án:* `KHO(ma_kho,ten_kho)`, `SAN_PHAM(ma_sp,ten_sp)`, `TON_KHO(ma_kho,ma_sp,so_luong)` với PK/FK thích hợp.

**Câu 8.** Tên và số tín chỉ học phần thay đổi theo phiên bản chương trình, còn điểm cũ phải giữ đúng thông tin lúc học. Có nên luôn coi `ma_hp → so_tin_chi` là đúng không?

*Gợi ý đáp án:* Không nhất thiết; cần làm rõ FD thực tế, có thể sử dụng `(ma_hp,phien_ban) → so_tin_chi_ap_dung` và tham chiếu phiên bản trong dữ liệu lịch sử.

## Tổng kết

**Dạng chuẩn thứ hai (2NF)** yêu cầu quan hệ đã ở **1NF** và **mọi thuộc tính không nguyên tố phụ thuộc hàm đầy đủ vào mọi khóa ứng viên**. Vấn đề đặc trưng là một thuộc tính mô tả như `ho_ten_sv` hoặc `ten_hp` chỉ phụ thuộc vào **một thành phần** của khóa ứng viên ghép trong khi bị lưu lặp ở mỗi lần đăng ký.

Giải pháp là phân tích **khóa ứng viên và phụ thuộc hàm**, rồi đưa các thuộc tính về **đúng quan hệ mà chúng mô tả**, kết nối bằng khóa ngoại. Khi phân rã, phải kiểm tra **kết nối không mất mát, bảo toàn phụ thuộc, quy tắc nghiệp vụ và dữ liệu lịch sử**. Đạt 2NF giúp giảm bất thường thêm/sửa/xóa, nhưng chưa loại bỏ mọi phụ thuộc bắc cầu hoặc thay thế việc thiết kế giao dịch, chỉ mục và ràng buộc toàn vẹn của hệ quản trị cơ sở dữ liệu.
