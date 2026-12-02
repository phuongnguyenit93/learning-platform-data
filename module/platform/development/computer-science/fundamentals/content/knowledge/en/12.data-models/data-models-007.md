# Quan hệ một một, một nhiều, nhiều nhiều và cách biểu diễn

Trong một nền tảng học tập, mỗi học viên có thể có **một hồ sơ mở rộng**, một khóa học có **nhiều bài học**, và mỗi học viên có thể đăng ký **nhiều khóa học** trong khi một khóa học cũng có nhiều học viên. Ba câu mô tả gần giống nhau nhưng dẫn đến ba thiết kế dữ liệu khác nhau. Nếu lưu sai, hệ thống có thể nhân đôi bản ghi, không xác định được dữ liệu thuộc về ai hoặc cho phép các liên kết không hợp lệ.

Các kiểu quan hệ **một–một (1:1)**, **một–nhiều (1:N)** và **nhiều–nhiều (N:M)** giúp chuyển quy tắc nghiệp vụ thành mô hình cấu trúc. Đây là một phần cốt lõi của **mô hình dữ liệu**: kết nối tư duy tập hợp và quan hệ trong toán học với khóa, bảng, đồ thị, cấu trúc dữ liệu, truy vấn SQL, API và các thao tác thực tế trên cơ sở dữ liệu.

Điều quan trọng là: **quan hệ mô tả quy tắc giữa thực thể, không chỉ hình dạng một bảng**. Trước khi chọn khóa ngoại hay bảng liên kết, cần hỏi rõ bao nhiêu đối tượng ở mỗi phía có thể hoặc bắt buộc liên hệ với nhau.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **thực thể**, **định danh**, **thuộc tính** và **mối quan hệ** trong một mô hình dữ liệu.
2. Xác định lực lượng quan hệ (*cardinality*) và tính bắt buộc/tùy chọn (*participation*), diễn đạt bằng `0..1`, `1..1`, `0..N` và `1..N`.
3. Biểu diễn đúng quan hệ 1:1, 1:N và N:M bằng **khóa chính, khóa ngoại, UNIQUE, NOT NULL và bảng liên kết**.
4. Phân biệt **cặp liên kết hợp lệ** với **mọi cặp ứng viên** trong tích Descartes; truy vấn đúng bằng `JOIN`.
5. Thiết kế bảng liên kết có thuộc tính riêng, xử lý trùng lặp, lịch sử và tính toàn vẹn khi cập nhật đồng thời.
6. Chọn cách biểu diễn phù hợp trong SQL, cấu trúc Python, JSON hoặc cơ sở dữ liệu tài liệu (*document database*).
7. Phát hiện lỗi về chiều quan hệ, khóa ngoại, truy vấn nhân bản ghi, xóa dây chuyền và quy tắc thay đổi theo thời gian.

## 1. Bắt đầu từ thực thể, thuộc tính và định danh

**Thực thể** (*entity*) là một đối tượng mà hệ thống cần quản lý thông tin riêng biệt. Trong ví dụ nền tảng học tập:

- `HocVien`: một người học có định danh riêng trong hệ thống.
- `HoSoHocVien`: dữ liệu mở rộng của người học như phần giới thiệu và tùy chọn hiển thị.
- `KhoaHoc`: một khóa học được phát hành.
- `BaiHoc`: một đơn vị nội dung thuộc một khóa học.
- `DangKy`: một lần liên kết học viên với khóa học theo quy tắc đăng ký.

**Thuộc tính** (*attribute*) mô tả một đặc điểm của thực thể, ví dụ `ten_hien_thi`, `tieu_de` hay `thu_tu`.

**Định danh** (*identifier*) giúp phân biệt đối tượng với đối tượng khác. Chẳng hạn, `hoc_vien_id = 101` có thể được dùng để tra cứu đúng một học viên. Định danh không nhất thiết là tên người hoặc mã hiển thị, vì những giá trị đó có thể thay đổi hoặc trùng.

### 1.1. Phân biệt giá trị và liên kết

Một tên như `"Nhập môn khoa học máy tính"` là **giá trị thuộc tính**. Việc học viên `101` đăng ký khóa học `7` lại là **mối quan hệ giữa hai thực thể có định danh**.

```text
Học viên:   id=101, ten="Lan"
Khóa học:   id=7,   tieu_de="CS Fundamentals"

Quan hệ đăng ký: (hoc_vien_id=101, khoa_hoc_id=7)
```

Nếu lưu tên khóa học trực tiếp vào bản ghi học viên thay vì liên kết tới định danh, việc đổi tên khóa học có thể đòi hỏi cập nhật nhiều bản sao; còn nếu hai khóa trùng tên thì khó biết học viên đăng ký khóa nào.

### 1.2. Mối quan hệ là một quy tắc của miền nghiệp vụ

Trong toán học, quan hệ nhị phân `R` giữa hai tập `A` và `B` là một **tập con của tích Descartes**:

$$
R\subseteq A\times B.
$$

Tích Descartes gồm **mọi cặp có thể tạo từ hai miền**; quan hệ chỉ giữ những cặp **thực sự thỏa quy tắc**. Ví dụ, không phải mọi học viên đều đăng ký mọi khóa học, dù mỗi cặp `(học viên, khóa học)` đều là một ứng viên về mặt kiểu dữ liệu.

Một mối quan hệ có thể được mô tả như **hành động**, **quyền**, **sở hữu**, **tham gia** hoặc **phụ thuộc**. Tên rõ ràng như «đăng ký», «chứa bài học», «có hồ sơ» tốt hơn một nhãn mơ hồ như «liên quan».

## 2. Lực lượng quan hệ và tính bắt buộc: đọc đúng cả hai chiều

**Lực lượng quan hệ** (*cardinality/multiplicity*) cho biết **một thực thể ở phía này** có thể liên hệ tối đa với **bao nhiêu thực thể ở phía kia**. **Tính tham gia** (*participation/optionality*) cho biết có **bắt buộc** phải có ít nhất một liên kết hay không.

Hai khía cạnh này thường được biểu diễn bằng một cặp **số tối thiểu..số tối đa**:

| Ký hiệu | Ý nghĩa cho một đối tượng |
| --- | --- |
| `0..1` | Không có hoặc có nhiều nhất một đối tượng liên quan |
| `1..1` | Bắt buộc có đúng một đối tượng liên quan |
| `0..N` | Có thể không có hoặc có nhiều đối tượng liên quan |
| `1..N` | Bắt buộc có ít nhất một, có thể có nhiều |

Một số ký pháp mô hình dữ liệu viết `*` thay vì `N` để chỉ số lượng tùy ý. Trong mô hình thực tế, số lượng luôn bị giới hạn bởi dữ liệu và tài nguyên ở một thời điểm, nhưng ký hiệu `N` diễn tả rằng mô hình **không quy định sẵn một cận nhỏ cố định**.

### 2.1. Vì sao phải hỏi theo cả hai hướng?

Ví dụ «mỗi bài học thuộc một khóa học» chỉ mô tả hướng **Bài học → Khóa học**. Ta vẫn cần hỏi:

> Một khóa học có thể có bao nhiêu bài học?

Nếu câu trả lời là «không có hoặc nhiều bài học», ta có:

- Mỗi `BaiHoc` thuộc **đúng một** `KhoaHoc` (`1..1`).
- Mỗi `KhoaHoc` có **không hoặc nhiều** `BaiHoc` (`0..N`).

Đây là quan hệ **một–nhiều**, dù về chiều ngược lại ta mô tả là **nhiều–một (N:1)**.

### 2.2. Một số phát biểu khác nhau dù đều gọi là 1:1

Giữa học viên và hồ sơ mở rộng, có thể có quy tắc:

- Mỗi học viên có `0..1` hồ sơ (hồ sơ là tùy chọn).
- Mỗi hồ sơ phải thuộc `1..1` học viên.

Đó là **1:1 tùy chọn ở phía học viên**, không phải «mỗi học viên bắt buộc đã có hồ sơ». Nếu nghiệp vụ yêu cầu **mọi học viên đều có hồ sơ**, phải bổ sung ràng buộc hoặc quy trình tạo dữ liệu tương ứng.

### 2.3. Sơ đồ tổng thể

```mermaid
erDiagram
    HOC_VIEN ||--o| HO_SO_HOC_VIEN : co
    KHOA_HOC ||--o{ BAI_HOC : chua
    HOC_VIEN ||--o{ DANG_KY : thuc_hien
    KHOA_HOC ||--o{ DANG_KY : nhan
    HOC_VIEN {
        bigint id PK
        string ten_hien_thi
    }
    HO_SO_HOC_VIEN {
        bigint hoc_vien_id PK,FK
        string gioi_thieu
    }
    KHOA_HOC {
        bigint id PK
        string tieu_de
    }
    BAI_HOC {
        bigint id PK
        bigint khoa_hoc_id FK
        int thu_tu
    }
    DANG_KY {
        bigint hoc_vien_id PK,FK
        bigint khoa_hoc_id PK,FK
        string trang_thai
    }
```

Trong sơ đồ chân quạ (*crow's-foot*) trên:

- `||` ở một đầu diễn tả **đúng một** thực thể tương ứng.
- `o|` diễn tả **không hoặc một**.
- `o{` diễn tả **không hoặc nhiều**.

Các quan hệ thể hiện **số lượng theo thiết kế hiện tại**, chưa tự động bao gồm toàn bộ điều kiện như «khóa học đã xuất bản», «đủ tuổi», «đã thanh toán» hoặc «không có lịch học trùng».

## 3. Quan hệ một–một (1:1): khóa ngoại phải là duy nhất

Quan hệ **một–một** nghĩa là một thực thể ở mỗi phía liên hệ với **tối đa một** thực thể ở phía còn lại. Để khẳng định «đúng một» hay «có thể không có», cần bổ sung quy định bắt buộc.

### 3.1. Ví dụ: học viên và hồ sơ mở rộng

Quy tắc:

1. Mỗi học viên có thể chưa tạo hồ sơ mở rộng.
2. Mỗi học viên có **tối đa một** hồ sơ mở rộng.
3. Mỗi hồ sơ phải thuộc **đúng một** học viên đang tồn tại.

Có thể dùng **khóa chính dùng chung** (*shared primary key*):

```sql
CREATE TABLE hoc_vien (
    id BIGINT PRIMARY KEY,
    ten_hien_thi VARCHAR(200) NOT NULL
);

CREATE TABLE ho_so_hoc_vien (
    hoc_vien_id BIGINT PRIMARY KEY,
    gioi_thieu VARCHAR(500),
    FOREIGN KEY (hoc_vien_id)
        REFERENCES hoc_vien(id)
        ON DELETE CASCADE
);
```

Ở bảng `ho_so_hoc_vien`:

- Cột `hoc_vien_id` là **khóa ngoại** (*foreign key*) nên phải tham chiếu học viên có thật.
- Cột đó đồng thời là **khóa chính** (*primary key*) nên **duy nhất và không NULL**.
- Vì không được có hai dòng hồ sơ có cùng `hoc_vien_id`, mỗi học viên có **tối đa một hồ sơ**.
- Không có dòng hồ sơ cho một học viên vẫn hợp lệ, nên từ phía học viên quan hệ là `0..1`.

`ON DELETE CASCADE` được dùng ở đây chỉ như **một ví dụ chính sách**: xóa học viên sẽ xóa hồ sơ phụ thuộc. Với dữ liệu có yêu cầu lưu trữ, kiểm toán hoặc quyền riêng tư, có thể cần chính sách khác; không nên mặc định sử dụng xóa dây chuyền.

### 3.2. Vì sao chỉ dùng khóa ngoại chưa đủ cho 1:1?

Nếu bảng hồ sơ có cột `hoc_vien_id` chỉ là khóa ngoại nhưng **không có UNIQUE/PRIMARY KEY**, cơ sở dữ liệu có thể cho phép:

```text
ho_so_id | hoc_vien_id | gioi_thieu
----------+-------------+-----------
1         | 101         | ...
2         | 101         | ...
```

Đây sẽ là **nhiều hồ sơ cho một học viên** về mặt dữ liệu, tức rơi vào cấu trúc 1:N, bất kể tài liệu nghiệp vụ gọi nó là «một–một».

Một cách khác là giữ khóa chính riêng cho hồ sơ và đặt `UNIQUE(hoc_vien_id)` cùng `NOT NULL`. Cả hai thiết kế đều có thể giữ tính duy nhất; chọn cách nào phụ thuộc vòng đời và định danh của hồ sơ.

### 3.3. Khi nào nên tách 1:1 thành hai bảng?

Một số lý do thực tế:

- Hồ sơ mở rộng **tùy chọn** và không phải lúc nào cũng được truy vấn.
- Dữ liệu có **quyền truy cập hoặc quy tắc bảo vệ khác** với bản ghi chính.
- Hai phần dữ liệu có **vòng đời, tần suất cập nhật hoặc kích thước khác nhau**.
- Có nhu cầu tách nhóm thuộc tính rất lớn hoặc ít truy cập.

Nếu hai nhóm thuộc tính luôn xuất hiện cùng nhau, có cùng vòng đời, cùng quyền truy cập và không có lý do tách, việc đặt chúng **trong một bảng** có thể đơn giản hơn. **Không phải mọi mối quan hệ 1:1 đều bắt buộc phải tách thành hai bảng.**

### 3.4. «Mỗi học viên bắt buộc có một hồ sơ» khó hơn «mỗi hồ sơ có một học viên»

Khóa ngoại ở bảng hồ sơ chỉ bảo đảm rằng **hồ sơ không mồ côi**. Nó **không tự bảo đảm** mọi học viên đều có hồ sơ: có thể tồn tại học viên chưa có hàng tương ứng.

Nếu cả hai phía đều bắt buộc phải tồn tại, cần xem xét một trong các hướng:

- Gộp dữ liệu vào cùng một bảng nếu phù hợp.
- Tạo hai bản ghi trong **giao dịch** và kiểm tra tính nhất quán theo quy trình.
- Sử dụng các cơ chế ràng buộc bổ sung mà hệ quản trị hỗ trợ và thiết kế vòng đời phù hợp.

Không nên tuyên bố chỉ với một `FOREIGN KEY` và một `UNIQUE` là đã ép được **tính bắt buộc tồn tại** ở cả hai phía.

## 4. Quan hệ một–nhiều (1:N): khóa ngoại ở phía nhiều

Trong ví dụ nền tảng học tập:

- Một `KhoaHoc` có thể có nhiều `BaiHoc`.
- Một `BaiHoc` thuộc **một** `KhoaHoc` theo mô hình này.

Cách biểu diễn quan hệ trong cơ sở dữ liệu quan hệ thường là đặt **khóa ngoại trên bảng phía nhiều**:

```sql
CREATE TABLE khoa_hoc (
    id BIGINT PRIMARY KEY,
    tieu_de VARCHAR(200) NOT NULL
);

CREATE TABLE bai_hoc (
    id BIGINT PRIMARY KEY,
    khoa_hoc_id BIGINT NOT NULL,
    thu_tu INTEGER NOT NULL,
    tieu_de VARCHAR(200) NOT NULL,
    FOREIGN KEY (khoa_hoc_id) REFERENCES khoa_hoc(id),
    CONSTRAINT bai_hoc_thu_tu_duong CHECK (thu_tu > 0),
    CONSTRAINT bai_hoc_thu_tu_unique UNIQUE (khoa_hoc_id, thu_tu)
);
```

Các ràng buộc có vai trò riêng:

| Ràng buộc | Điều được bảo đảm |
| --- | --- |
| `PRIMARY KEY (id)` ở `khoa_hoc` | Mỗi khóa học có định danh duy nhất |
| `FOREIGN KEY (khoa_hoc_id)` | Mỗi bài học tham chiếu đến khóa học đang tồn tại, theo quy tắc toàn vẹn tham chiếu |
| `NOT NULL` ở `khoa_hoc_id` | Không lưu bài học thiếu định danh khóa học |
| `CHECK (thu_tu > 0)` | Số thứ tự bài học phải dương |
| `UNIQUE (khoa_hoc_id, thu_tu)` | Trong một khóa học, không có hai bài học cùng số thứ tự |

Khóa ngoại cùng `NOT NULL` bảo đảm mỗi bài học thuộc **đúng một khóa học** theo mô hình. Nhưng **khóa học có thể chưa có bài học nào**. Nếu nghiệp vụ yêu cầu khóa học đã xuất bản phải có ít nhất một bài, cần quy tắc bổ sung liên quan đến **trạng thái xuất bản**.

### 4.1. Bảng dữ liệu ví dụ

```text
khoa_hoc
id | tieu_de
---+---------------------------------
7  | Nhập môn khoa học máy tính
8  | Cấu trúc dữ liệu

bai_hoc
id | khoa_hoc_id | thu_tu | tieu_de
---+-------------+--------+------------------
71 | 7           | 1      | Bit và byte
72 | 7           | 2      | Thuật toán
81 | 8           | 1      | Mảng và danh sách
```

Khóa học 7 có hai bài, khóa học 8 có một bài. Mỗi bài chỉ chứa **một khóa ngoại `khoa_hoc_id`**, không cần lưu danh sách ID bài học nối bằng dấu phẩy trong bảng khóa học.

### 4.2. Truy vấn bài học của một khóa

```sql
SELECT b.id, b.thu_tu, b.tieu_de
FROM bai_hoc AS b
WHERE b.khoa_hoc_id = 7
ORDER BY b.thu_tu, b.id;
```

`ORDER BY` tạo thứ tự rõ ràng cho kết quả. Trong SQL, không có `ORDER BY` thì không được giả định các hàng luôn trở về đúng thứ tự đã nhập.

### 4.3. Nếu một bài học được dùng lại ở nhiều khóa học?

Đó là **thay đổi quy tắc nghiệp vụ**. Nếu một nội dung bài học có thể được sử dụng trong nhiều khóa và một khóa chứa nhiều bài, quan hệ giữa **nội dung bài học** và **khóa học** trở thành **N:M**, cần một bảng liên kết có thể lưu thêm thứ tự bài trong từng khóa. Không nên cố giữ mô hình 1:N chỉ vì ban đầu đã có cột `khoa_hoc_id` trong bảng bài học.

## 5. Quan hệ nhiều–nhiều (N:M): bảng liên kết là một thực thể quan trọng

Xét học viên và khóa học:

- Một học viên có thể đăng ký **nhiều khóa học**.
- Một khóa học có thể được **nhiều học viên** đăng ký.

Nếu cố lưu `khoa_hoc_ids = "7,8,12"` vào một trường của bảng học viên, hệ thống khó tạo ràng buộc khóa ngoại, khó truy vấn theo từng khóa và khó cập nhật an toàn. Nếu lưu `hoc_vien_ids` ở phía khóa học cũng gặp vấn đề tương tự.

Trong cơ sở dữ liệu quan hệ, cách thông dụng là một **bảng liên kết** (*junction table / associative table*), ví dụ `dang_ky`.

### 5.1. Bảng liên kết với khóa ghép

Giả sử **mỗi cặp học viên–khóa học chỉ có tối đa một bản ghi đăng ký trong toàn bộ vòng đời**:

```sql
CREATE TABLE dang_ky (
    hoc_vien_id BIGINT NOT NULL,
    khoa_hoc_id BIGINT NOT NULL,
    trang_thai VARCHAR(20) NOT NULL,
    ngay_dang_ky TIMESTAMP NOT NULL,
    PRIMARY KEY (hoc_vien_id, khoa_hoc_id),
    FOREIGN KEY (hoc_vien_id) REFERENCES hoc_vien(id),
    FOREIGN KEY (khoa_hoc_id) REFERENCES khoa_hoc(id),
    CONSTRAINT dang_ky_trang_thai_hop_le
        CHECK (trang_thai IN ('ACTIVE', 'COMPLETED', 'CANCELLED'))
);
```

Khóa chính `(hoc_vien_id, khoa_hoc_id)` bảo đảm **mỗi cặp chỉ xuất hiện một lần**. Hai khóa ngoại bảo đảm mỗi bản ghi `dang_ky` liên kết tới **một học viên và một khóa học có thật**. Các cột `trang_thai`, `ngay_dang_ky` mô tả **thuộc tính của chính mối quan hệ đăng ký**, không phải thuộc tính chung của mọi học viên hoặc mọi khóa học.

Trong thiết kế này:

- `HocVien → DangKy` là **1:N**.
- `KhoaHoc → DangKy` là **1:N**.
- Nhìn xuyên qua `DangKy`, ta thấy `HocVien ↔ KhoaHoc` là **N:M**.

### 5.2. Từ toán học đến hàng dữ liệu

Cho:

```text
Học viên:  H = {101, 102}
Khóa học: K = {7, 8, 9}

H × K có 2 × 3 = 6 cặp ứng viên.

Quan hệ đăng ký thực tế:
R = {
    (101, 7),
    (101, 8),
    (102, 8)
}
```

Quan hệ `R` chỉ có **3 cặp**, là tập con của `H×K`. Nó có thể được lưu trong bảng:

| `hoc_vien_id` | `khoa_hoc_id` | `trang_thai` |
| ---: | ---: | --- |
| 101 | 7 | ACTIVE |
| 101 | 8 | COMPLETED |
| 102 | 8 | ACTIVE |

Từ bảng này:

- Học viên 101 có **2** liên kết đăng ký.
- Học viên 102 có **1** liên kết đăng ký.
- Khóa học 8 có **2** học viên đăng ký.
- Khóa học 9 hiện **không có** đăng ký nào.

Không thể suy ra học viên 102 đăng ký khóa 7, dù cặp `(102,7)` là một phần tử **hợp lệ về kiểu** trong tích Descartes.

### 5.3. Vì sao thuộc tính phải nằm trên bản ghi liên kết?

Ngày đăng ký, trạng thái đăng ký, tiến độ học hay điểm kết quả phụ thuộc vào **cặp học viên–khóa học**. Ví dụ, học viên 101 có thể hoàn thành khóa 8 nhưng đang học khóa 7; không thể đặt một cột `trang_thai_khoa_hoc` duy nhất trong bảng học viên để biểu diễn cả hai.

Tương tự, một khóa học có thể chứa cả học viên mới đăng ký và học viên đã hoàn thành. Đặt trạng thái đăng ký vào bảng khóa học sẽ làm mất thông tin thuộc từng cặp.

**Quy tắc hữu ích:** nếu một thông tin thay đổi theo **mối quan hệ giữa hai đối tượng**, hãy cân nhắc lưu nó ở bản ghi liên kết.

## 6. Khóa ghép hay định danh riêng cho bảng liên kết?

Hai lựa chọn đều phổ biến:

**Cách A — Khóa ghép gồm hai khóa ngoại**

```text
dang_ky(
    hoc_vien_id,
    khoa_hoc_id,
    ngay_dang_ky,
    trang_thai
)
PRIMARY KEY (hoc_vien_id, khoa_hoc_id)
```

Ưu điểm: thể hiện trực tiếp quy tắc **một cặp có tối đa một bản ghi**; không cần thêm định danh nếu mỗi cặp chính là một thực thể duy nhất.

**Cách B — Khóa chính riêng và ràng buộc duy nhất**

```sql
CREATE TABLE dang_ky_co_id (
    id BIGINT PRIMARY KEY,
    hoc_vien_id BIGINT NOT NULL,
    khoa_hoc_id BIGINT NOT NULL,
    trang_thai VARCHAR(20) NOT NULL,
    CONSTRAINT dang_ky_pair_unique
        UNIQUE (hoc_vien_id, khoa_hoc_id),
    FOREIGN KEY (hoc_vien_id) REFERENCES hoc_vien(id),
    FOREIGN KEY (khoa_hoc_id) REFERENCES khoa_hoc(id)
);
```

Ưu điểm: bản ghi đăng ký có **định danh riêng** để bảng khác tham chiếu, ví dụ hóa đơn hoặc sự kiện xử lý liên quan đến lần đăng ký đó. Tuy nhiên, **chỉ thêm cột `id` mà bỏ UNIQUE trên cặp** sẽ cho phép tạo nhiều bản ghi cùng học viên và khóa học, trái với quy tắc một cặp chỉ có một đăng ký.

### 6.1. Nếu cho phép đăng ký lại nhiều lần

Giả sử học viên có thể hủy khóa học rồi **đăng ký lại cùng khóa đó trong một đợt khác**. Khi ấy cặp `(hoc_vien_id, khoa_hoc_id)` **không còn là khóa duy nhất theo toàn bộ lịch sử**.

Một mô hình có thể lưu:

```text
dang_ky(
    id,
    hoc_vien_id,
    khoa_hoc_id,
    dot_hoc_id,
    ngay_dang_ky,
    trang_thai
)
```

và đặt ràng buộc duy nhất như `UNIQUE(hoc_vien_id, khoa_hoc_id, dot_hoc_id)` **nếu** quy tắc là mỗi học viên chỉ đăng ký một lần cho mỗi khóa ở mỗi đợt. Nếu muốn lưu **nhiều lần đăng ký, hủy, đăng ký lại trong cùng đợt**, lại cần định nghĩa sự kiện/lần đăng ký riêng và các quy tắc chống trùng khác.

**Không nên chọn khóa từ thói quen.** Khóa phải phản ánh điều mà nghiệp vụ coi là **duy nhất** tại một thời điểm hay trong toàn bộ lịch sử.

## 7. Từ lược đồ đến truy vấn: JOIN không giống CROSS JOIN

Một quan hệ N:M thường được truy vấn qua bảng liên kết.

### 7.1. Lấy các khóa học của một học viên

```sql
SELECT k.id, k.tieu_de, d.trang_thai
FROM dang_ky AS d
JOIN khoa_hoc AS k
    ON k.id = d.khoa_hoc_id
WHERE d.hoc_vien_id = 101
ORDER BY k.id;
```

Phép nối này đi từ **các bản ghi đăng ký thực tế**, không tự sinh ra mọi cặp học viên–khóa học.

### 7.2. Lấy học viên trong một khóa học

```sql
SELECT h.id, h.ten_hien_thi, d.trang_thai
FROM dang_ky AS d
JOIN hoc_vien AS h
    ON h.id = d.hoc_vien_id
WHERE d.khoa_hoc_id = 8
ORDER BY h.id;
```

Đây vẫn là cùng một quan hệ N:M, nhưng truy vấn theo **hướng ngược lại**.

### 7.3. Đếm đăng ký của từng khóa, kể cả khóa chưa có học viên

```sql
SELECT
    k.id,
    k.tieu_de,
    COUNT(d.hoc_vien_id) AS so_dang_ky
FROM khoa_hoc AS k
LEFT JOIN dang_ky AS d
    ON d.khoa_hoc_id = k.id
GROUP BY k.id, k.tieu_de
ORDER BY k.id;
```

`LEFT JOIN` giữ lại **khóa học không có bản ghi đăng ký**. Với những khóa như vậy, cột ở phía `d` nhận `NULL` trong hàng kết quả nối, nên:

- `COUNT(d.hoc_vien_id)` đếm **0** vì bỏ qua `NULL`.
- `COUNT(*)` sẽ đếm **1** hàng sau `LEFT JOIN` trong trường hợp không có liên kết, dẫn đến hiểu sai nếu dùng để báo «số lượt đăng ký».

Đây là lỗi đặc biệt thường gặp khi chuyển từ mô hình 1:N sang truy vấn thống kê.

### 7.4. Tại sao không dùng CROSS JOIN?

```sql
SELECT h.id, k.id
FROM hoc_vien AS h
CROSS JOIN khoa_hoc AS k;
```

Nếu có 10.000 học viên và 500 khóa học, truy vấn tạo **5.000.000 cặp hàng ứng viên**, trước bất kỳ phép lọc nào. Nó **không** có nghĩa hệ thống đã tồn tại năm triệu đăng ký.

`JOIN` theo khóa và điều kiện quan hệ trả các cặp thực sự liên quan theo bản ghi nguồn; `CROSS JOIN` không điều kiện liệt kê mọi cặp. Trong nhiều tác vụ, tránh tạo tích Descartes lớn sẽ giảm đáng kể công việc.

## 8. Lực lượng quan hệ còn ảnh hưởng số hàng sau JOIN

Khi nối các bảng, số hàng trong kết quả có thể lớn hơn nhiều so với số thực thể đang quan tâm.

### 8.1. Nhân bản ghi do hai quan hệ 1:N độc lập

Giả sử học viên 101 có:

- **3** bản ghi đăng ký.
- **4** thông báo cá nhân.

Nếu nối học viên với **cả hai bảng con** bằng `LEFT JOIN` trong cùng truy vấn, học viên đó có thể xuất hiện **3×4 = 12 hàng**, vì mỗi đăng ký được ghép với từng thông báo.

```sql
-- Minh họa rủi ro nhân số hàng, không phải truy vấn đếm đúng:
SELECT h.id, d.khoa_hoc_id, t.id AS thong_bao_id
FROM hoc_vien AS h
LEFT JOIN dang_ky AS d
    ON d.hoc_vien_id = h.id
LEFT JOIN thong_bao AS t
    ON t.hoc_vien_id = h.id
WHERE h.id = 101;
```

Nếu sau đó dùng `COUNT(d.khoa_hoc_id)` trên kết quả này, mỗi đăng ký có thể bị đếm **4 lần**. Lỗi không nằm ở khóa ngoại; nó đến từ **hình dạng phép nối**.

### 8.2. Cách xử lý đúng khi muốn hai số đếm

Có thể **tổng hợp từng bảng con trước**, rồi nối các bảng tổng hợp về bản ghi học viên:

```sql
SELECT
    h.id,
    COALESCE(d.so_dang_ky, 0) AS so_dang_ky,
    COALESCE(t.so_thong_bao, 0) AS so_thong_bao
FROM hoc_vien AS h
LEFT JOIN (
    SELECT hoc_vien_id, COUNT(*) AS so_dang_ky
    FROM dang_ky
    GROUP BY hoc_vien_id
) AS d
    ON d.hoc_vien_id = h.id
LEFT JOIN (
    SELECT hoc_vien_id, COUNT(*) AS so_thong_bao
    FROM thong_bao
    GROUP BY hoc_vien_id
) AS t
    ON t.hoc_vien_id = h.id
WHERE h.id = 101;
```

Truy vấn này giả định `thong_bao` là bảng thông báo có cột `hoc_vien_id`; nó là ví dụ bổ sung, không thuộc nhóm bảng DDL cơ bản ở phần trước. Bằng cách gom mỗi bảng về **một hàng trên mỗi học viên** trước khi nối, ta tránh tích số hàng con.

Một số tác vụ có thể dùng `COUNT(DISTINCT ...)`, nhưng không nên coi nó là cách sửa mọi truy vấn nhân hàng: cần hiểu **đang đếm thực thể duy nhất, lần phát sinh hay bản ghi quan hệ**.

## 9. Toàn vẹn tham chiếu và tính bắt buộc

Các ràng buộc trong cơ sở dữ liệu giúp đưa **một phần quy tắc nghiệp vụ** xuống tầng lưu trữ, thay vì chỉ tin vào code ứng dụng.

| Cơ chế | Vai trò | Không tự bảo đảm |
| --- | --- | --- |
| `PRIMARY KEY` | Định danh duy nhất, không NULL | Các liên kết nghiệp vụ đều đúng |
| `FOREIGN KEY` | Giá trị tham chiếu tồn tại theo quan hệ khóa được chỉ định | Đối tượng được tham chiếu đang «hoạt động» hoặc được phép dùng |
| `NOT NULL` | Cột bắt buộc có giá trị khác NULL | Giá trị đúng ý nghĩa miền nghiệp vụ |
| `UNIQUE` | Chặn trùng khóa/cặp theo ngữ nghĩa của hệ quản trị | Mọi dữ liệu đã đầy đủ hoặc chuẩn hóa |
| `CHECK` | Kiểm tra điều kiện trên một hàng, theo cú pháp và ngữ nghĩa hệ quản trị | Những điều kiện cần nhìn nhiều hàng/bảng |
| Giao dịch (*transaction*) | Phối hợp nhiều đọc/ghi thành đơn vị theo thuộc tính ACID của hệ thống | Tự bảo đảm mọi quy tắc nếu không thiết kế đúng mức cô lập và ràng buộc |

### 9.1. Khóa ngoại có thể NULL không?

Về nguyên tắc, **một khóa ngoại đơn có thể cho phép `NULL`** nếu cột không bị `NOT NULL` ràng buộc; khi ấy bản ghi có thể **chưa gắn đối tượng tham chiếu**. Ví dụ một nhiệm vụ có thể **chưa được giao** cho nhân viên nào:

```sql
CREATE TABLE nhiem_vu (
    id BIGINT PRIMARY KEY,
    nguoi_phu_trach_id BIGINT NULL,
    FOREIGN KEY (nguoi_phu_trach_id)
        REFERENCES hoc_vien(id)
);
```

Ví dụ chỉ minh họa quan hệ tùy chọn, vì trong miền ứng dụng thực nên đặt tên bảng/cột và miền tham chiếu cho đúng vai trò (ví dụ `nguoi_dung` thay vì `hoc_vien` nếu đây là người phụ trách nhiệm vụ).

Không nên lưu `0`, `-1` hoặc chuỗi rỗng như «không có» nếu định danh hợp lệ là khóa ngoại và hệ thống đã hỗ trợ `NULL`; ngoại lệ chỉ hợp lý khi có một hợp đồng biểu diễn rõ ràng.

### 9.2. Xóa bản ghi cha thì bản ghi con sẽ ra sao?

Các chính sách thông dụng:

- **RESTRICT/NO ACTION:** không cho xóa nếu còn liên kết phụ thuộc, theo chi tiết kiểm tra của hệ quản trị.
- **CASCADE:** xóa các bản ghi con phụ thuộc khi xóa bản ghi cha.
- **SET NULL:** đặt khóa ngoại phía con thành `NULL`, chỉ khả thi nếu cột và quy tắc cho phép.

Ví dụ, xóa khóa học có thể cần **giữ lịch sử đăng ký và kết quả học tập** cho kiểm toán, nên xóa dây chuyền toàn bộ `dang_ky` là quyết định có rủi ro. Một lựa chọn khác là **ngừng xuất bản/đánh dấu ngừng hoạt động** và giữ lịch sử. Quy tắc xóa phải đi từ yêu cầu dữ liệu, không từ sự tiện lợi khi viết DDL.

### 9.3. Cạnh tranh đồng thời có thể tạo bản ghi trùng

Giả sử hai yêu cầu cùng kiểm tra «học viên 101 đã đăng ký khóa 7 chưa?»:

```text
Yêu cầu A: kiểm tra → chưa có
Yêu cầu B: kiểm tra → chưa có
Yêu cầu A: INSERT
Yêu cầu B: INSERT
```

Nếu chỉ kiểm tra bằng code rồi chèn mà **không có ràng buộc duy nhất**, cả hai bản ghi có thể được lưu. `PRIMARY KEY (hoc_vien_id, khoa_hoc_id)` hoặc ràng buộc `UNIQUE` phù hợp giúp cơ sở dữ liệu **từ chối chèn trùng**, kể cả khi có nhiều yêu cầu đồng thời.

Ứng dụng vẫn phải quyết định cách xử lý xung đột: trả «đã đăng ký», retry có điều kiện hoặc dùng thao tác *upsert* phù hợp. **Đừng coi truy vấn kiểm tra tồn tại trước INSERT là bảo đảm chống trùng** trong hệ thống đồng thời.

## 10. Biểu diễn trong chương trình: đối tượng, danh sách và bản đồ khóa

Trong ứng dụng, ta có thể biểu diễn một quan hệ bằng đối tượng, danh sách hoặc cấu trúc ánh xạ. Nhưng **hình dạng đối tượng trong bộ nhớ không tự động tương đương ràng buộc cơ sở dữ liệu**.

### 10.1. Bản ghi có tên trường

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class HocVien:
    id: int
    ten_hien_thi: str


@dataclass(frozen=True)
class KhoaHoc:
    id: int
    tieu_de: str


@dataclass(frozen=True)
class DangKy:
    hoc_vien_id: int
    khoa_hoc_id: int
    trang_thai: str


hoc_vien = HocVien(id=101, ten_hien_thi="Lan")
khoa_hoc = KhoaHoc(id=7, tieu_de="CS Fundamentals")
dang_ky = DangKy(101, 7, "ACTIVE")
```

`DangKy` lưu **hai định danh** thay vì sao chép nguyên đối tượng học viên và khóa học vào mỗi bản ghi. Đây là một lựa chọn thiết kế có ích cho hệ thống lưu trữ có liên kết.

Tuy nhiên, `@dataclass(frozen=True)` và type hint **không tự kiểm tra** rằng `hoc_vien_id` đang tồn tại trong cơ sở dữ liệu hoặc `trang_thai` thuộc danh sách trạng thái cho phép. Muốn đảm bảo toàn vẹn, cần validation, giao dịch và ràng buộc tầng lưu trữ.

### 10.2. Dùng từ điển để tra cứu N:M

Nếu đã có các liên kết:

```python
enrollments = [
    (101, 7),
    (101, 8),
    (102, 8),
]

# Học viên -> tập khóa học
courses_by_student: dict[int, set[int]] = {}
for student_id, course_id in enrollments:
    courses_by_student.setdefault(student_id, set()).add(course_id)

# Khóa học -> tập học viên
students_by_course: dict[int, set[int]] = {}
for student_id, course_id in enrollments:
    students_by_course.setdefault(course_id, set()).add(student_id)

print(courses_by_student[101])  # {7, 8}
print(students_by_course[8])    # {101, 102}
```

Hai cấu trúc chỉ là **hai chỉ mục trong bộ nhớ cho cùng tập liên kết**. Nếu cập nhật một chỉ mục mà quên cập nhật chỉ mục kia, dữ liệu chương trình sẽ **không nhất quán**. Trong hệ thống có dữ liệu bền vững, thường nên có **một nguồn sự thật** rồi xây các chỉ mục hoặc bản tổng hợp dựa trên nguồn đó.

`set` tự loại bỏ cặp trùng theo thành phần được lưu và không bảo đảm thứ tự nghiệp vụ. Nếu cần thời điểm đăng ký, trạng thái hoặc nhiều lần đăng ký theo lịch sử, không thể thay bản ghi quan hệ bằng tập khóa học thuần mà không mất thông tin.

### 10.3. Danh sách và quan hệ không cùng ngữ nghĩa

Một danh sách có thể chứa **nhiều lần** cùng một giá trị và có **thứ tự**; quan hệ toán học là tập hợp các bộ nên không chứa bản sao trùng của cùng bộ. Bảng SQL lại có thể tạo ra **các hàng trùng** theo ngữ nghĩa đa tập (*bag semantics*) nếu không có ràng buộc hoặc `DISTINCT`.

Vì vậy, khi chuyển giữa **list**, **set**, bảng SQL và quan hệ toán học, cần quy định:

- Trùng lặp có ý nghĩa không?
- Thứ tự có ý nghĩa không?
- Một cặp có được lặp theo thời gian hay không?
- Phải lưu những thuộc tính nào của liên kết?

## 11. Biểu diễn API bằng JSON: lồng đối tượng hay tham chiếu ID?

Một API có thể biểu diễn quan hệ theo nhiều cách. Chọn cách nào phụ thuộc **mẫu truy cập**, **quy mô** và **hợp đồng trao đổi dữ liệu**.

### 11.1. Một–một bằng đối tượng lồng

```json
{
  "id": 101,
  "tenHienThi": "Lan",
  "hoSo": {
    "gioiThieu": "Đang học khoa học máy tính"
  }
}
```

Đây là biểu diễn thuận tiện khi hiển thị học viên và hồ sơ cùng lúc. Nhưng nếu hồ sơ phải có quyền truy cập riêng, API có thể trả **đường dẫn hoặc định danh** thay vì lồng đầy đủ; việc có lồng hay không **không tự quyết định** mô hình 1:1 hay 1:N.

### 11.2. Một–nhiều bằng danh sách con

```json
{
  "id": 7,
  "tieuDe": "CS Fundamentals",
  "baiHoc": [
    {"id": 71, "thuTu": 1, "tieuDe": "Bit và byte"},
    {"id": 72, "thuTu": 2, "tieuDe": "Thuật toán"}
  ]
}
```

Đây là một **dạng biểu diễn phản hồi API** tiện để tải một khóa và các bài của nó. Nó không buộc cơ sở dữ liệu phải lưu toàn bộ bài học trong một cột hay tài liệu duy nhất.

### 11.3. Nhiều–nhiều nên cân nhắc trả liên kết có thông tin

```json
{
  "hocVienId": 101,
  "dangKy": [
    {
      "khoaHocId": 7,
      "trangThai": "ACTIVE"
    },
    {
      "khoaHocId": 8,
      "trangThai": "COMPLETED"
    }
  ]
}
```

Nếu chỉ trả `"khoaHocIds": [7, 8]`, dữ liệu vẫn có thể biểu diễn quan hệ **tập ID**, nhưng **mất trạng thái đăng ký**. Nếu cần nhiều thuộc tính, bản ghi liên kết rõ ràng thường dễ mở rộng hơn.

### 11.4. Tránh vòng lồng vô hạn

Nếu đối tượng học viên chứa danh sách khóa học, mỗi khóa học lại chứa danh sách học viên, mỗi học viên lại chứa khóa học..., việc tuần tự hóa toàn bộ có thể tạo **đồ thị tham chiếu vòng** hoặc payload rất lớn.

Một cách làm là quy định **độ sâu mở rộng**, dùng ID/URL tham chiếu cho những chiều chưa mở và phân trang cho danh sách lớn. Cần xác định rõ phản hồi có chứa **bản ghi đầy đủ** hay chỉ **một góc nhìn** của dữ liệu.

## 12. Cơ sở dữ liệu tài liệu và NoSQL: lồng hay tham chiếu?

Các kiểu quan hệ 1:1, 1:N và N:M **không biến mất** khi dùng cơ sở dữ liệu tài liệu. Chỉ có cách **biểu diễn vật lý** và cơ chế đảm bảo nhất quán là khác.

| Tình huống | Lồng dữ liệu (*embed*) có thể hợp lý | Tham chiếu ID (*reference*) có thể hợp lý |
| --- | --- | --- |
| Hồ sơ mở rộng 1:1 | Luôn đọc cùng học viên, vòng đời gần như chung | Quyền truy cập hoặc vòng đời khác, cần tách |
| Danh sách bài học 1:N | Số mục nhỏ, có giới hạn và chủ yếu đọc cùng khóa | Nhiều bài, cập nhật độc lập, cần truy vấn/phân trang |
| Đăng ký khóa học N:M | Góc nhìn đọc nhỏ, dữ liệu tổng hợp có thể tạo lại | Nhiều học viên/khóa, liên kết có trạng thái riêng |

Ví dụ một tài liệu khóa học lồng hai bài học giúp đọc nhanh toàn bộ nội dung nhỏ, nhưng nếu hàng chục nghìn học viên đều lồng bản sao **toàn bộ khóa học** vào hồ sơ của họ thì khi đổi tiêu đề khóa có thể phải cập nhật rất nhiều bản sao.

**Phi chuẩn hóa** (*denormalization*) đôi khi được chọn để tối ưu đường đọc. Khi dùng nhiều bản sao, phải xác định:

- **Nguồn sự thật** (*source of truth*) của từng thuộc tính.
- Cách cập nhật hoặc làm mới bản sao.
- Khi nào chấp nhận dữ liệu **nhất quán cuối cùng** (*eventual consistency*) thay vì đồng bộ tức thì.
- Cách xử lý lỗi ghi một phần, retry và trùng sự kiện.

Không nên kết luận «NoSQL không có quan hệ» hoặc «lưu dạng JSON thì không cần ràng buộc»; quy tắc nghiệp vụ vẫn tồn tại và phải được hiện thực bằng cơ chế phù hợp.

## 13. Quan hệ tự tham chiếu và quan hệ có vai trò

Các quan hệ không chỉ xuất hiện giữa **hai loại thực thể khác nhau**. Một loại thực thể cũng có thể liên hệ với **chính nó**.

### 13.1. Một–nhiều tự tham chiếu

Ví dụ mỗi người có **tối đa một người quản lý trực tiếp**, còn một người quản lý có thể có nhiều người báo cáo:

```sql
CREATE TABLE nhan_vien (
    id BIGINT PRIMARY KEY,
    ten VARCHAR(200) NOT NULL,
    quan_ly_id BIGINT NULL,
    FOREIGN KEY (quan_ly_id) REFERENCES nhan_vien(id),
    CONSTRAINT khong_tu_quan_ly
        CHECK (quan_ly_id IS NULL OR quan_ly_id <> id)
);
```

`quan_ly_id` là khóa ngoại tham chiếu **cùng bảng**. Người không có quản lý trực tiếp có thể có giá trị `NULL`; mỗi nhân viên có tối đa một quản lý nhưng một quản lý có nhiều nhân viên.

Ràng buộc `quan_ly_id <> id` chỉ chặn **tự quản lý trực tiếp**. Nó **không chặn chu trình dài hơn**, ví dụ `A` quản lý `B`, `B` quản lý `C` và `C` quản lý `A`. Nếu cấu trúc phải là cây hoặc rừng phân cấp không chu trình, cần cơ chế kiểm tra bổ sung.

### 13.2. Nhiều–nhiều tự tham chiếu

Quan hệ «người dùng theo dõi người dùng khác» có thể là N:M tự tham chiếu:

```text
theo_doi(
    nguoi_theo_doi_id,
    nguoi_duoc_theo_doi_id
)
```

Hai cột cùng tham chiếu bảng người dùng nhưng có **vai trò khác nhau**. Nếu quan hệ có hướng, `(A,B)` không đồng nghĩa `(B,A)`. Nếu quy định quan hệ **không có hướng** như «kết bạn hai chiều», có thể cần chuẩn hóa thứ tự cặp hoặc thêm quy trình bảo đảm tính đối xứng.

### 13.3. Một mối quan hệ có nhiều vai trò

Một học viên có thể vừa là **người học**, vừa là **trợ giảng** trong các khóa khác nhau. Nếu mối quan hệ tham gia có vai trò, bảng liên kết có thể cần thêm cột `vai_tro`:

```text
tham_gia_khoa(
    nguoi_dung_id,
    khoa_hoc_id,
    vai_tro
)
```

Khóa duy nhất phụ thuộc quy tắc:

- Nếu mỗi người có **một vai trò duy nhất trong một khóa**, cặp `(nguoi_dung_id,khoa_hoc_id)` có thể duy nhất.
- Nếu một người có thể có **nhiều vai trò trong cùng khóa**, có thể cần khóa bao gồm `vai_tro` hoặc tách bảng quyền/được phân công.

Không có một đáp án khóa chính duy nhất đúng cho mọi miền nghiệp vụ.

## 14. Thời gian và phạm vi có thể làm thay đổi loại quan hệ

Một quan hệ có thể là 1:1 **tại mỗi thời điểm**, nhưng lịch sử lại chứa nhiều bản ghi liên kết theo thời gian.

### 14.1. Ví dụ nhân viên và vị trí làm việc

Quy tắc: «Tại một thời điểm, mỗi nhân viên có tối đa một vị trí chính; một vị trí chính có thể được nhiều người đảm nhiệm hay không tùy thiết kế». Nếu cần giữ lịch sử:

```text
phan_cong(
    nhan_vien_id,
    vi_tri_id,
    valid_from,
    valid_to
)
```

Một nhân viên có thể có nhiều hàng `phan_cong` **qua các giai đoạn**, nhưng chỉ được có một hàng **đang hiệu lực** tại một thời điểm nếu đó là quy định. Chỉ đặt `UNIQUE(nhan_vien_id)` sẽ ngăn **mọi lịch sử thay đổi**, trái với yêu cầu.

Muốn bảo đảm **không chồng lấp thời gian hiệu lực**, cần chiến lược ràng buộc thích hợp với cơ sở dữ liệu đang dùng, chẳng hạn ràng buộc theo khoảng thời gian, khóa/transaction hoặc quy trình kiểm tra an toàn trước cạnh tranh. `UNIQUE(nhan_vien_id, valid_from)` chỉ ngăn hai bản ghi bắt đầu cùng thời điểm, **không tự ngăn các khoảng chồng lấp**.

### 14.2. Phạm vi theo tổ chức hoặc tenant

Trong ứng dụng đa tổ chức (*multi-tenant*), một mã lớp `"L01"` có thể duy nhất **trong một tổ chức**, nhưng không duy nhất **trong toàn hệ thống**.

Khi đó định danh nghiệp vụ có thể cần **khóa ghép với `tenant_id`**. Các khóa ngoại và kiểm tra quyền phải ngăn một bản ghi thuộc tổ chức A vô tình tham chiếu dữ liệu của tổ chức B.

Ví dụ, chỉ biết hai hàng có cùng `khoa_hoc_id` chưa đủ để kết luận chúng được phép liên kết nếu định danh được tái sử dụng theo tổ chức. Thiết kế phải rõ **phạm vi duy nhất** của từng khóa.

### 14.3. Quan hệ bậc ba không phải luôn tách đúng thành ba quan hệ bậc hai

Một lịch học có thể phụ thuộc đồng thời vào **lớp học**, **phòng học** và **ca học**:

```text
lich_hoc(lop_hoc_id, phong_id, ca_hoc_id)
```

Nếu ràng buộc thực sự liên quan tới **bộ ba**, việc tách thành ba bảng cặp `(lớp,phòng)`, `(lớp,ca)`, `(phòng,ca)` có thể làm mất tính ràng buộc chung. Ghép lại các cặp đôi đôi khi tạo ra **những bộ ba chưa từng tồn tại** (*spurious tuples*).

Vì vậy, các nhãn 1:1, 1:N, N:M rất hữu ích cho quan hệ **hai phía**, nhưng khi một sự kiện phụ thuộc vào nhiều thực thể cùng lúc, hãy mô hình hóa **thực thể liên kết nhiều ngôi** và các ràng buộc của nó.

## 15. Quy trình thiết kế quan hệ từ yêu cầu nghiệp vụ

Một quy trình có thể thực hiện theo các bước:

### Bước 1 — Liệt kê thực thể và định danh

Chỉ ra học viên, khóa học, bài học, hồ sơ và các sự kiện cần lưu. Xác định mỗi đối tượng được phân biệt bằng khóa gì, trong phạm vi nào.

### Bước 2 — Viết hai câu cho mỗi quan hệ

Ví dụ:

1. «Một học viên có thể đăng ký bao nhiêu khóa học?»
2. «Một khóa học có thể có bao nhiêu học viên đăng ký?»

Ghi cả **số tối thiểu** và **số tối đa**. Đừng chỉ gán nhãn N:M khi chưa xác định có cho phép không liên kết hay không.

### Bước 3 — Chọn nơi lưu liên kết

| Kiểu quan hệ | Biểu diễn quan hệ thường dùng |
| --- | --- |
| 1:1 | Khóa ngoại có `UNIQUE`, hoặc khóa chính dùng chung |
| 1:N | Khóa ngoại ở bảng phía nhiều |
| N:M | Bảng liên kết mang hai khóa ngoại, với khóa duy nhất phù hợp |

### Bước 4 — Gắn ràng buộc vào hợp đồng dữ liệu

Xác định `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, `CHECK`, khóa ghép, chính sách xóa và phạm vi thời gian. Ghi rõ quy tắc nào **DB kiểm tra được**, quy tắc nào cần **giao dịch hoặc kiểm tra liên bảng**.

### Bước 5 — Xác định các đường đọc/ghi thực tế

Ứng dụng thường hỏi gì? Danh sách bài học theo khóa, học viên theo khóa, trạng thái đăng ký, số lượt tham gia, lịch sử thay đổi? Các truy vấn này giúp quyết định **chỉ mục**, cấu trúc trả JSON và nhu cầu phân trang.

### Bước 6 — Kiểm tra tình huống biên

- Học viên chưa có hồ sơ mở rộng.
- Khóa học vừa được tạo nhưng chưa có bài học.
- Một học viên đăng ký nhiều khóa.
- Một khóa có nhiều học viên.
- Hai yêu cầu đăng ký cùng lúc.
- Hủy và đăng ký lại cùng khóa.
- Xóa hoặc ngừng hoạt động một khóa đã có lịch sử.

### Bước 7 — Kiểm tra hiệu năng và tính nhất quán

Thiết kế chỉ mục trên các cột khóa ngoại thường được truy vấn, nhất là ở bảng liên kết N:M. Cần nhớ: **khóa ngoại không mặc nhiên được tự tạo chỉ mục ở phía bảng con trên mọi hệ quản trị**. Thay vì đoán, hãy kiểm tra kế hoạch thực thi (*EXPLAIN*) và các chỉ mục hiện có.

Cuối cùng, xác định tính nhất quán khi nhiều yêu cầu cập nhật cùng lúc và cách dữ liệu được sao chép sang các màn hình, cache hoặc hệ thống phân tích.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao không chính xác | Cách hiểu đúng |
| --- | --- | --- |
| «1:1 chỉ cần FOREIGN KEY» | Một khóa ngoại không duy nhất vẫn có thể lặp | Dùng `UNIQUE`/khóa chính dùng chung khi yêu cầu tối đa một |
| «NOT NULL ở bảng hồ sơ bảo đảm mọi học viên có hồ sơ» | Nó chỉ bắt buộc mỗi **hồ sơ** có chủ sở hữu | Tính bắt buộc theo chiều ngược cần cơ chế khác |
| «1:N phải lưu một danh sách ID trong cột cha» | Khó đảm bảo khóa ngoại và truy vấn từng phần tử | Thường đặt FK ở bảng con |
| «N:M có thể lưu chuỗi ID phân tách dấu phẩy» | Không có toàn vẹn tham chiếu cho từng ID theo thiết kế quan hệ chuẩn | Dùng bảng liên kết |
| «Bảng liên kết không có thuộc tính» | Trạng thái/ngày tham gia có thể thuộc chính quan hệ | Lưu thuộc tính tại bản ghi liên kết |
| «Cứ thêm id tự tăng là hết bản ghi trùng» | Hai hàng khác ID vẫn có thể cùng một cặp FK | Thêm ràng buộc duy nhất phù hợp nghiệp vụ |
| «Mọi cặp trong CROSS JOIN đều là liên kết có thật» | Tích Descartes là ứng viên, không phải quan hệ thực | Đọc từ bảng liên kết/JOIN |
| «COUNT(*) sau LEFT JOIN luôn đếm số bản ghi con» | Cha không có con vẫn có một hàng kết quả nối | Dùng `COUNT(child.id)` theo mục tiêu |
| «Hai JOIN 1:N độc lập không ảnh hưởng nhau» | Có thể tạo tích số lượng bản ghi con | Tổng hợp từng quan hệ trước khi nối |
| «Mô hình N:M luôn có một khóa ghép cố định» | Lịch sử và nhiều lần tham gia thay đổi tính duy nhất | Thiết kế khóa theo vòng đời |
| «CSDL tài liệu không có quan hệ» | Quan hệ nghiệp vụ vẫn tồn tại | Chọn lồng/tham chiếu và bảo đảm nhất quán |
| «Khóa ngoại và giao dịch tự đảm bảo mọi nghiệp vụ» | Nhiều điều kiện phụ thuộc trạng thái, thời gian và cạnh tranh | Thiết kế quy trình và ràng buộc toàn diện |

## 17. Bài tập thực hành có gợi ý

### Bài 1 — Phân loại ba quan hệ

Một ứng dụng có:

- Mỗi tài khoản có tối đa một bản thiết lập bảo mật mở rộng.
- Một nhóm học tập có nhiều bài đăng, mỗi bài đăng thuộc một nhóm.
- Một người dùng có thể tham gia nhiều nhóm, mỗi nhóm có nhiều người dùng.

Hãy phân loại 1:1, 1:N, N:M và chọn nơi lưu khóa ngoại.

**Đáp án gợi ý:** tài khoản–thiết lập là **1:1** (FK duy nhất hoặc PK dùng chung); nhóm–bài đăng là **1:N** (FK `nhom_id` ở bảng bài đăng); người dùng–nhóm là **N:M** (bảng `thanh_vien_nhom` có hai FK).

### Bài 2 — Tìm thiếu sót trong DDL

Cho mô hình 1:1:

```sql
CREATE TABLE ho_so (
    id BIGINT PRIMARY KEY,
    hoc_vien_id BIGINT NOT NULL,
    FOREIGN KEY (hoc_vien_id) REFERENCES hoc_vien(id)
);
```

Điều gì còn thiếu nếu mỗi học viên chỉ được có tối đa một hồ sơ? Hãy đề xuất thay đổi.

**Đáp án:** cần `UNIQUE(hoc_vien_id)` hoặc dùng `hoc_vien_id` làm khóa chính. `FOREIGN KEY` và `NOT NULL` không tự ngăn hai hồ sơ thuộc cùng học viên.

### Bài 3 — Đếm N:M

Cho `H={101,102,103}` và `K={7,8}`. Các cặp đăng ký là:

```text
(101,7), (101,8), (103,8)
```

Hỏi `|H×K|` bằng bao nhiêu; có bao nhiêu bản ghi đăng ký thực; khóa học 7 có bao nhiêu học viên?

**Đáp án:** tích Descartes có `3×2=6` cặp; quan hệ thực có **3** bản ghi; khóa học 7 có **1** học viên đăng ký.

### Bài 4 — Thuộc tính thuộc mối quan hệ nào?

Một người tham gia hai dự án với **hai vai trò khác nhau**: dự án A là thành viên, dự án B là trưởng nhóm. Nên đặt `vai_tro` trong bảng người hay bảng dự án?

**Đáp án:** nếu vai trò phụ thuộc **cặp (người, dự án)**, nên lưu ở bảng liên kết `tham_gia_du_an` hoặc thực thể phân công phù hợp, không phải một trường vai trò toàn cục của người hay dự án.

### Bài 5 — Đếm đúng khi không có bản ghi con

Viết SQL đếm số bài học của **mọi** khóa học, kể cả khóa chưa có bài nào. Vì sao dùng `COUNT(*)` trên `LEFT JOIN` có thể sai?

**Gợi ý:**

```sql
SELECT k.id, COUNT(b.id) AS so_bai
FROM khoa_hoc AS k
LEFT JOIN bai_hoc AS b ON b.khoa_hoc_id = k.id
GROUP BY k.id;
```

Khóa không có bài vẫn có một hàng do `LEFT JOIN`, nhưng `b.id` là `NULL` ở hàng ấy nên `COUNT(b.id)=0`.

### Bài 6 — Tính duy nhất theo lịch sử

Một học viên có thể học lại cùng khóa trong những đợt khác nhau. Có nên dùng khóa chính `(hoc_vien_id, khoa_hoc_id)` cho toàn bộ bảng lịch sử không?

**Đáp án:** không, nếu cần giữ nhiều lần đăng ký cùng cặp. Phải xác định «một lần đăng ký» được phân biệt bằng `dot_hoc_id`, `lan_dang_ky_id` hoặc quy tắc khác; thiết kế khóa phải phản ánh tính duy nhất thực tế.

### Bài 7 — Lỗi nhân hàng do JOIN

Một học viên có 2 đăng ký và 3 thông báo. Truy vấn nối học viên với cả hai bảng con có thể tạo bao nhiêu hàng cho học viên đó? Nếu muốn đếm đúng số đăng ký và số thông báo, nên làm gì?

**Đáp án:** có thể tạo `2×3=6` hàng. Nên tổng hợp hai tập con **riêng biệt** rồi nối kết quả theo `hoc_vien_id`, hoặc dùng cách truy vấn khác giữ đúng ngữ nghĩa đếm.

### Bài 8 — Chọn biểu diễn JSON

Một API trả học viên và các khóa đã đăng ký; mỗi đăng ký cần có `trangThai` và `ngayDangKy`. So sánh hai phương án:

```json
{"khoaHocIds": [7, 8]}
```

và:

```json
{
  "dangKy": [
    {"khoaHocId": 7, "trangThai": "ACTIVE", "ngayDangKy": "2026-11-28"},
    {"khoaHocId": 8, "trangThai": "COMPLETED", "ngayDangKy": "2026-11-20"}
  ]
}
```

**Gợi ý:** phương án đầu chỉ giữ tập ID; phương án sau còn biểu diễn **thuộc tính của từng liên kết**. Cần thống nhất định dạng thời gian, ý nghĩa trường và chính sách lộ thông tin qua API.

### Bài 9 — Quan hệ tự tham chiếu

Nếu một nhân viên có tối đa một quản lý nhưng một quản lý có nhiều nhân viên, cần khóa ngoại đặt ở đâu? Ràng buộc `quan_ly_id <> id` có đủ chống mọi chu trình không?

**Đáp án:** khóa ngoại `quan_ly_id` đặt trên chính bảng nhân viên, tham chiếu `nhan_vien.id`. Điều kiện không tự quản lý chỉ chặn chu trình độ dài 1; chu trình nhiều nhân viên cần kiểm soát khác.

### Bài 10 — Mô hình quan hệ theo thời gian

Một học viên có thể đăng ký cùng một khóa nhiều lần ở các đợt khác nhau. Hãy thiết kế các cột chính của bảng liên kết và nêu ràng buộc cần thiết nếu mỗi học viên chỉ có **một đăng ký trong từng đợt**.

**Gợi ý:** các cột có thể là `hoc_vien_id`, `khoa_hoc_id`, `dot_hoc_id`, `trang_thai` và `ngay_dang_ky`. Ràng buộc duy nhất trên bộ ba `(hoc_vien_id,khoa_hoc_id,dot_hoc_id)` phù hợp theo giả định nêu trong đề; cần FK cho các ID và chính sách thay đổi trạng thái.

## 18. Bảng kiểm khi hoàn thiện mô hình quan hệ

1. **Thực thể:** đã xác định đúng đối tượng và định danh của từng loại chưa?
2. **Chiều quan hệ:** đã hỏi số lượng liên kết theo **cả hai hướng** chưa?
3. **Tính bắt buộc:** mỗi phía cho phép 0, 1 hay nhiều; có trạng thái tùy chọn không?
4. **1:1:** có khóa ngoại duy nhất/khóa chính dùng chung; tính bắt buộc hai phía đã được xử lý chưa?
5. **1:N:** khóa ngoại nằm ở bảng phía nhiều, đúng tên và đúng quy tắc NULL chưa?
6. **N:M:** có bảng liên kết, khóa ngoại, khóa duy nhất và thuộc tính riêng của liên kết chưa?
7. **Lịch sử:** cặp ID có thực sự duy nhất theo toàn vòng đời hay chỉ theo đợt/thời điểm?
8. **Toàn vẹn:** có `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `NOT NULL`, `CHECK` phù hợp không?
9. **Xóa và cập nhật:** đã quyết định `CASCADE`, từ chối xóa hoặc lưu lịch sử theo đúng nghiệp vụ chưa?
10. **Truy vấn:** dùng `JOIN` theo quan hệ thực hay vô tình sinh tích Descartes; có rủi ro nhân bản ghi con khi đếm không?
11. **Truy cập:** đã cân nhắc chỉ mục khóa ngoại, phân trang và kế hoạch thực thi chưa?
12. **Đồng thời:** thao tác tạo liên kết có ràng buộc chống trùng ngay ở tầng dữ liệu không?
13. **Biểu diễn API:** dùng ID, đối tượng lồng hay bản ghi liên kết; có tránh vòng lồng và payload quá lớn không?
14. **Phạm vi:** khóa có duy nhất theo tenant, thời gian và ngữ cảnh nghiệp vụ không?

**Ghi nhớ:** 1:1, 1:N và N:M mô tả **số lượng liên kết được phép giữa các thực thể**, chứ không chỉ cách đặt cột. Trong mô hình quan hệ, **1:1** thường cần khóa ngoại duy nhất, **1:N** thường có khóa ngoại ở phía nhiều, còn **N:M** thường cần **bảng liên kết**. Muốn thiết kế đúng, phải kết hợp **lực lượng quan hệ, tính bắt buộc, định danh, toàn vẹn tham chiếu, thời gian và quy tắc nghiệp vụ**, rồi kiểm tra hình dạng truy vấn và cách dữ liệu được trao đổi qua chương trình, API hoặc hệ thống lưu trữ khác.
