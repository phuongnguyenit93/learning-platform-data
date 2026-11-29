# Ứng dụng vào điều kiện, mặt nạ bit và mạch số

Cùng một quy tắc Boolean có thể xuất hiện dưới ba dạng: một điều kiện trong chương trình, một phép xử lý các bit được đóng gói và một mạch gồm các cổng logic. Các dạng biểu diễn khác nhau nhưng có thể mô tả chính xác cùng một hàm đầu vào–đầu ra.

Để chuyển đổi đúng giữa chúng, cần xác định ý nghĩa các biến, các luật Boolean và miền dữ liệu. Bài học sử dụng một ví dụ xuyên suốt, sau đó giải thích cách kiểm tra cờ bit, biến đổi điều kiện và xây dựng mạch tương ứng.

## 1. Ví dụ xuyên suốt: khi nào một tác vụ được chạy?

Giả sử một mô hình tác vụ có bốn trạng thái Boolean:

- $E$: tác vụ được bật.
- $R$: tác vụ đã sẵn sàng.
- $F$: tác vụ đang có lỗi.
- $M$: có yêu cầu chạy thủ công.

Quy tắc cần mô hình hóa là:

> Tác vụ được chạy khi đã bật, không có lỗi và đã sẵn sàng hoặc có yêu cầu thủ công.

Ta xác định rõ nhóm của câu “hoặc” bằng công thức:

$$
\boxed{\operatorname{run}=E\wedge\neg F\wedge(R\vee M).}
$$

Yêu cầu thủ công chỉ thay thế điều kiện sẵn sàng. Nó không tự thay thế điều kiện bật hoặc điều kiện không có lỗi.

Đây là một mô hình minh họa. Điểm quan trọng về phương pháp là phải chuyển yêu cầu thành công thức có ngoặc trước khi tối ưu hay mã hóa dữ liệu.

### Bảng quyết định rút gọn

| $E$ | $F$ | $R$ | $M$ | $\operatorname{run}$ |
|---|---|---|---|---|
| $0$ | `-` | `-` | `-` | $0$ |
| $1$ | $1$ | `-` | `-` | $0$ |
| $1$ | $0$ | $0$ | $0$ | $0$ |
| $1$ | $0$ | $0$ | $1$ | $1$ |
| $1$ | $0$ | $1$ | $0$ | $1$ |
| $1$ | $0$ | $1$ | $1$ | $1$ |

Dấu `-` nghĩa là cả hai giá trị $0,1$ đều thuộc mẫu hàng đó; nó không phải giá trị chân trị thứ ba. Sáu mẫu trên bao phủ toàn bộ $2^4=16$ bộ đầu vào và không chồng lấn nhau.

## 2. Áp dụng vào điều kiện chương trình

Với các biến Boolean đã được xác định, công thức trở thành:

```java
boolean canRun = enabled
    && !fault
    && (ready || manualRequested);
```

Các phép toán tương ứng là:

| Đại số | Java với giá trị Boolean |
|---|---|
| $\neg p$ | `!p` |
| $p\wedge q$ | `p && q` |
| $p\vee q$ | `p || q` |

Dùng ngoặc làm rõ rằng OR chỉ kết hợp `ready` với `manualRequested`.

### 2.1. Một thay đổi ngoặc có thể thay đổi yêu cầu

Biểu thức

```java
(enabled && !fault && ready) || manualRequested
```

mô tả

$$
(E\wedge\neg F\wedge R)\vee M.
$$

Nó cho phép kết quả đúng chỉ vì $M=1$, ngay cả khi $E=0$. Chọn $E=0,M=1$ đã đủ tạo phản ví dụ so với quy tắc ban đầu.

Vì vậy không nên đánh giá một phép sửa điều kiện chỉ bằng mức độ dễ đọc. Trước hết cần xác nhận nó giữ nguyên hàm Boolean mong muốn.

### 2.2. Gom phần chung bằng phân phối

Một cách viết dài hơn nhưng tương đương là

$$
(E\wedge\neg F\wedge R)
\vee(E\wedge\neg F\wedge M).
$$

Gom phần chung $E\wedge\neg F$:

$$
(E\wedge\neg F)\wedge(R\vee M).
$$

Điều này có thể giúp tránh lặp điều kiện và làm rõ vai trò của từng yêu cầu. Chứng minh dựa trên luật phân phối, không dựa vào phỏng đoán về vài trường hợp đầu vào.

## 3. Viết điều kiện từ chối bằng De Morgan

Đôi khi chương trình thuận tiện hơn khi kiểm tra trường hợp bị chặn. Đặt

$$
\operatorname{blocked}=\neg\operatorname{run}.
$$

Dùng De Morgan và phủ định kép:

$$
\begin{aligned}
\operatorname{blocked}
&=\neg\big(E\wedge\neg F\wedge(R\vee M)\big)\\
&=\neg E\vee F\vee\neg(R\vee M)\\
&=\boxed{\neg E\vee F\vee(\neg R\wedge\neg M).}
\end{aligned}
$$

Cách viết tương ứng:

```java
boolean blocked = !enabled
    || fault
    || (!ready && !manualRequested);
```

Hai nhánh cuối của OR trong quy tắc cho phép trở thành một điều kiện AND trong quy tắc từ chối: bị chặn do thiếu cả sẵn sàng lẫn yêu cầu thủ công.

Không được chỉ thêm dấu phủ định vào từng biến rồi giữ nguyên mọi phép AND, OR. Việc đổi phép toán là một phần của luật De Morgan.

## 4. Giới hạn của phép biến đổi khi có tác dụng phụ

Các luật đại số nói về giá trị. Trong chương trình, một biểu thức còn có thể thực hiện lời gọi hàm, đọc trạng thái thay đổi hoặc phát sinh lỗi.

Java đánh giá ngắn mạch:

- `p && q` chỉ đánh giá `q` khi `p` đúng.
- `p || q` chỉ đánh giá `q` khi `p` sai.

Ví dụ:

```java
item != null && item.isReady()
```

có thể dùng vế trái làm điều kiện bảo vệ lời gọi ở vế phải. Đổi thứ tự hai vế có thể dẫn đến truy cập đối tượng `null`, dù AND trên hai giá trị Boolean có tính giao hoán.

Tương tự, rút gọn hai lần gọi một hàm thành một lần gọi chỉ giữ nguyên hành vi khi các giả thiết về trạng thái và tác dụng phụ phù hợp. Nếu đã lấy các giá trị Boolean ổn định vào biến, các luật đại số áp dụng trực tiếp cho những giá trị ấy.

Cần phân biệt ba câu hỏi:

1. Hai biểu thức có cùng giá trị với cùng đầu vào không?
2. Chúng có đánh giá cùng các thao tác theo cùng thứ tự không?
3. Chúng có cùng hành vi quan sát được trong chương trình cụ thể không?

Đại số Boolean trực tiếp giải quyết câu hỏi thứ nhất; hai câu hỏi sau cần ngữ nghĩa thực thi bổ sung.

## 5. Đóng gói các trạng thái thành mặt nạ bit

Thay vì lưu bốn biến riêng, có thể dành mỗi bit cho một trạng thái:

| Trạng thái | Vị trí bit | Mặt nạ bốn bit | Giá trị số nguyên |
|---|---|---|---|
| `ENABLED` | $0$ | `0001` | $1$ |
| `READY` | $1$ | `0010` | $2$ |
| `FAULT` | $2$ | `0100` | $4$ |
| `MANUAL` | $3$ | `1000` | $8$ |

Vũ trụ cờ hợp lệ có mặt nạ `1111`.

Trong Java:

```java
static final int ENABLED = 1 << 0;
static final int READY   = 1 << 1;
static final int FAULT   = 1 << 2;
static final int MANUAL  = 1 << 3;

static final int ALL_FLAGS = ENABLED | READY | FAULT | MANUAL;
```

Nếu `flags` bằng `0011`, trạng thái có `ENABLED` và `READY`. Nếu bằng `1001`, trạng thái có `ENABLED` và `MANUAL`.

Mỗi bit là một giá trị Boolean. Số nguyên chỉ là cách chứa đồng thời nhiều giá trị ấy; ý nghĩa của từng vị trí do mô hình quy định.

### Từ mặt nạ về các biến

```java
boolean enabled = (flags & ENABLED) != 0;
boolean ready   = (flags & READY) != 0;
boolean fault   = (flags & FAULT) != 0;
boolean manual  = (flags & MANUAL) != 0;
```

AND với một mặt nạ một bit giữ lại đúng bit cần đọc. Kết quả khác $0$ nghĩa là bit đó bằng $1$.

## 6. Các phép toán mặt nạ và ý nghĩa tập hợp

Gọi $A$ là tập cờ đang bật và $B$ là tập cờ được mô tả bởi `mask`. Các phép toán bit tương ứng trực tiếp với các phép toán tập hợp.

| Mục đích | Biểu thức | Ý nghĩa tập hợp |
|---|---|---|
| Bật các cờ trong mặt nạ | `flags | mask` | $A\cup B$ |
| Chỉ giữ các cờ trong mặt nạ | `flags & mask` | $A\cap B$ |
| Tắt các cờ trong mặt nạ | `flags & ~mask` | $A\setminus B$ |
| Đảo trạng thái các cờ trong mặt nạ | `flags ^ mask` | Hiệu đối xứng của $A,B$ |
| Bù trong vũ trụ cờ hợp lệ | `(~flags) & ALL_FLAGS` | $U\setminus A$ |

Trong bảng, giả sử `flags` và `mask` mô tả các cờ trong vũ trụ đã chọn.

### 6.1. Bật và tắt có tính lũy đẳng

Bật cùng một cờ hai lần không làm thay đổi kết quả sau lần đầu:

$$
(A\cup B)\cup B=A\cup B.
$$

Tắt cùng một cờ hai lần cũng không thay đổi kết quả sau lần đầu.

Ví dụ:

```java
flags |= READY;
flags |= READY;
```

có cùng kết quả cuối với chỉ một lần bật.

### 6.2. Đảo không phải tắt

XOR đổi $0$ thành $1$ và $1$ thành $0$ tại các vị trí được chọn. Vì vậy:

```java
flags ^= READY;
```

không phải cách tổng quát để tắt `READY`. Nếu bit đang bằng $0$, câu lệnh lại bật nó.

Muốn tắt bất kể trạng thái cũ:

```java
flags &= ~READY;
```

Đảo hai lần khôi phục trạng thái ban đầu, khác với tính lũy đẳng của bật hoặc tắt.

### 6.3. Cộng số nguyên không thay thế được OR

Ta có:

```text
0010 OR 0010 = 0010
0010 +  0010 = 0100
```

Trong ví dụ, cộng `READY` hai lần tạo ra bit `FAULT` do nhớ số học. OR không tạo nhớ giữa các vị trí.

Phép cộng chỉ tình cờ trùng OR khi các tập bit $1$ không giao nhau. Khi thao tác với tập cờ, phép OR thể hiện đúng ý nghĩa hợp tập hợp mà không cần giả thiết ấy.

## 7. Kiểm tra một cờ, mọi cờ hoặc không cờ nào

Giả sử `mask` có thể chứa nhiều bit.

### Có ít nhất một cờ

```java
boolean hasAny = (flags & mask) != 0;
```

Điều này tương đương $A\cap B\ne\varnothing$.

### Có tất cả cờ

```java
boolean hasAll = (flags & mask) == mask;
```

Điều này tương đương $B\subseteq A$. Sau khi giao với `flags`, mọi bit được yêu cầu trong `mask` đều phải còn nguyên.

### Không có cờ nào

```java
boolean hasNone = (flags & mask) == 0;
```

Điều này tương đương $A\cap B=\varnothing$.

### Trường hợp mặt nạ rỗng

Với `mask == 0`:

- `hasAny` là sai.
- `hasAll` là đúng.
- `hasNone` là đúng.

Đây không phải mâu thuẫn. Có tất cả phần tử của tập rỗng là một điều kiện đúng; có ít nhất một phần tử của tập rỗng là điều kiện sai.

Nếu một giao diện muốn coi mặt nạ rỗng là đầu vào không hợp lệ, đó là một ràng buộc bổ sung của giao diện, không phải thay đổi của các đẳng thức Boolean trên bit.

## 8. Viết quy tắc tác vụ trực tiếp trên mặt nạ

Ta có thể kiểm tra ba điều kiện:

1. Có `ENABLED`.
2. Không có `FAULT`.
3. Có ít nhất một trong `READY`, `MANUAL`.

```java
static boolean canRun(int flags) {
    boolean enabled = (flags & ENABLED) != 0;
    boolean noFault = (flags & FAULT) == 0;
    boolean hasTrigger = (flags & (READY | MANUAL)) != 0;

    return enabled && noFault && hasTrigger;
}
```

Phép OR trong `READY | MANUAL` tạo tập cờ có thể kích hoạt. Phép AND với `flags` tìm giao của hai tập; khác $0$ nghĩa là giao không rỗng.

### Các ví dụ cần phân biệt

| `flags` | Cờ đang bật | Kết quả |
|---|---|---|
| `0000` | Không có | Sai |
| `0001` | `ENABLED` | Sai |
| `0011` | `ENABLED`, `READY` | Đúng |
| `1001` | `ENABLED`, `MANUAL` | Đúng |
| `1011` | `ENABLED`, `READY`, `MANUAL` | Đúng |
| `0111` | `ENABLED`, `READY`, `FAULT` | Sai |
| `1010` | `READY`, `MANUAL` | Sai |

Thêm một bit $1$ không phải lúc nào cũng làm điều kiện dễ đúng hơn. Thêm `FAULT` vào `0011` làm kết quả từ đúng chuyển sang sai. Hàm có biến xuất hiện dưới phủ định nên không đơn điệu theo toàn bộ tập cờ.

### Vì sao cách kiểm tra đúng?

Với mỗi trạng thái bốn bit, việc trích các bit tạo duy nhất bộ $(E,R,F,M)$. Các phép so sánh trong hàm lần lượt tính

$$
E,\qquad\neg F,\qquad R\vee M.
$$

Phép `&&` cuối cùng tính đúng hội của ba kết quả. Do đó hàm trên mặt nạ và công thức Boolean xác định cùng hành vi trên toàn bộ $16$ trạng thái hợp lệ.

## 9. Phạm vi bit và kiểu dữ liệu

Phép NOT trong mô hình bốn cờ chỉ bù trong vũ trụ `1111`. Nhưng `~flags` trên `int` đảo toàn bộ các bit của kiểu dữ liệu, bao gồm các vị trí không dùng cho cờ.

Vì vậy, muốn nhận lại một mặt nạ chỉ gồm cờ hợp lệ, dùng:

```java
int complement = (~flags) & ALL_FLAGS;
```

Có thể phát hiện bit ngoài vũ trụ bằng:

```java
boolean hasUnknownBits = (flags & ~ALL_FLAGS) != 0;
```

Sau đó mô hình dữ liệu cần quy định rõ chấp nhận, loại bỏ hay báo đầu vào không hợp lệ. Việc dùng mặt nạ để chuẩn hóa và việc xác nhận dữ liệu hợp lệ là hai quyết định khác nhau.

### Bit dấu không làm thay đổi ý nghĩa “có bit hay không”

Nếu một mặt nạ dùng tới bit dấu của kiểu số nguyên có dấu, kết quả `flags & mask` có thể là số âm dù bit cần kiểm tra đang bật. Vì vậy phép kiểm tra khác $0$ tổng quát hơn phép kiểm tra lớn hơn $0$.

Ngoài ra, số vị trí có thể dùng phụ thuộc độ rộng kiểu. Khi tạo mặt nạ bằng dịch bit, cần xác định vị trí nằm trong miền hỗ trợ; không nên coi phép dịch trên kiểu có độ rộng cố định là một phép tạo số nguyên lớn tùy ý.

Các vấn đề này thuộc cách mã hóa. Luật Boolean theo từng bit vẫn giữ nguyên khi miền bit và phép diễn giải đã được xác định nhất quán.

## 10. Chuyển cùng công thức thành mạch số

Với

$$
\operatorname{run}=E\wedge\neg F\wedge(R\vee M),
$$

ta có thể tạo các tín hiệu trung gian:

$$
n=\neg F,\qquad t=R\vee M,
$$

$$
u=E\wedge n,\qquad\operatorname{run}=u\wedge t.
$$

Sơ đồ dùng NOT, OR và AND hai đầu vào:

```mermaid
flowchart LR
    F["F: có lỗi"] --> N["NOT"]
    E["E: được bật"] --> A1["AND"]
    N --> A1
    R["R: sẵn sàng"] --> O["OR"]
    M["M: yêu cầu thủ công"] --> O
    A1 --> A2["AND"]
    O --> A2
    A2 --> Y["run"]
```

Trong thư viện này, cách dựng có một NOT, một OR và hai AND, tổng cộng bốn cổng. Đường dài nhất đi từ $F$ qua NOT, AND, AND, nên độ sâu logic là $3$ nếu mỗi cổng được tính một mức.

Đây là cùng hàm với điều kiện Java và hàm trên mặt nạ. Khác biệt nằm ở cách biểu diễn đầu vào và cách thực hiện các phép toán.

### Tác dụng của việc gom phần chung

Nếu dựng hai nhánh

$$
(E\wedge\neg F\wedge R)
\vee(E\wedge\neg F\wedge M)
$$

riêng rẽ bằng cổng hai đầu vào, có thể lặp lại các phép AND. Dùng chung $E\wedge\neg F$ đã giảm phần lặp; tiếp tục phân phối về công thức có $R\vee M$ cho cách dựng bốn cổng ở trên.

Phép biến đổi giữ nguyên hàm không có nghĩa mọi triển khai có cùng chi phí. Cần biết thư viện cổng, khả năng chia sẻ tín hiệu và tiêu chí đang tối ưu.

## 11. Đánh giá nhiều bản ghi bằng mặt nạ theo cột

Ở cách đóng gói trước, một từ bit chứa nhiều **thuộc tính của một tác vụ**. Có một cách tổ chức khác: mỗi mặt nạ chứa một thuộc tính của **nhiều tác vụ**.

Giả sử tại vị trí bit $i$:

- `enabledBits` cho biết tác vụ $i$ được bật hay không.
- `faultBits` cho biết tác vụ $i$ có lỗi hay không.
- `readyBits` cho biết tác vụ $i$ sẵn sàng hay không.
- `manualBits` cho biết tác vụ $i$ có yêu cầu thủ công hay không.

Khi ấy có thể tính đồng thời:

```java
int runnableBits = enabledBits
    & ~faultBits
    & (readyBits | manualBits)
    & validItemsMask;
```

Tại mỗi vị trí, các phép toán thực hiện đúng

$$
E_i\wedge\neg F_i\wedge(R_i\vee M_i).
$$

Không có sự truyền nhớ giữa các vị trí, nên mỗi bit đầu ra là kết quả độc lập cho một tác vụ. `validItemsMask` giới hạn những vị trí thực sự chứa dữ liệu.

Đây là ý tưởng của việc lọc bằng bitmap: cùng công thức Boolean được áp dụng theo từng tọa độ. Số bản ghi xử lý trong một từ vẫn bị giới hạn bởi độ rộng từ; việc dùng một phép toán bit không làm số lượng vị trí trở thành vô hạn.

Hai cách đóng gói cần được phân biệt rõ:

| Cách tổ chức | Ý nghĩa một vị trí bit |
|---|---|
| Một số nguyên cờ cho một tác vụ | Một thuộc tính của tác vụ đó |
| Một bitmap cho một thuộc tính | Giá trị thuộc tính ấy ở một tác vụ |

Công thức đại số giống nhau nhưng ánh xạ dữ liệu vào các tọa độ khác nhau.

## 12. Một ví dụ số học mạch: tổng và bit nhớ

Không phải phép toán trên nhiều bit nào cũng thực hiện độc lập theo từng vị trí. Khi cộng số nguyên, bit nhớ tạo tương tác giữa các vị trí.

Với hai bit $a,b$, định nghĩa

$$
s=a\oplus b,\qquad c=a\wedge b.
$$

Ta có

$$
a+b=s+2c
$$

trong số nguyên thông thường.

| $a$ | $b$ | Bit tổng $s$ | Bit nhớ $c$ |
|---|---|---|---|
| $0$ | $0$ | $0$ | $0$ |
| $0$ | $1$ | $1$ | $0$ |
| $1$ | $0$ | $1$ | $0$ |
| $1$ | $1$ | $0$ | $1$ |

Mạch cần một XOR cho tổng và một AND cho nhớ nếu hai loại này được coi là cổng cơ bản.

Ví dụ giải thích đồng thời hai điều: có thể xây số học từ các hàm Boolean, nhưng OR hoặc XOR theo từng bit chưa phải phép cộng số nguyên đầy đủ. Phải mô hình hóa cả đầu ra nhớ và cách nối nó sang những vị trí khác.

## 13. Kiểm chứng ba dạng biểu diễn

Để bảo đảm điều kiện, mặt nạ và mạch cùng mô tả một yêu cầu, có thể dùng hai lớp lập luận.

### 13.1. Chứng minh theo phép toán

- Chứng minh mỗi bit được trích đúng thành biến Boolean tương ứng.
- Chứng minh mỗi cổng tính đúng NOT, AND hoặc OR.
- Chứng minh cả hai cách đều hợp thành theo công thức đã đặc tả.

Lập luận này cho sự tương ứng trên mọi đầu vào trong miền đã xác định.

### 13.2. Duyệt miền hữu hạn nhỏ

Với bốn cờ, có thể duyệt `flags` từ $0$ đến $15$. Ở mỗi giá trị:

1. Trích bốn biến.
2. Tính công thức trực tiếp.
3. Tính điều kiện mặt nạ.
4. Tính từng nút của mạch.
5. So sánh các đầu ra.

Nếu có khác biệt, bộ bit đó là phản ví dụ cụ thể. Nếu duyệt đủ mọi trạng thái và các mô hình đều xác định, phép so sánh kiểm tra được toàn bộ miền hữu hạn này.

Các tính chất dễ kiểm tra bổ sung gồm:

- Khi $E=0$, kết quả luôn sai.
- Khi $F=1$, kết quả luôn sai.
- Khi $E=1,F=0,R=1$, kết quả luôn đúng, bất kể $M$.
- Khi $E=1,F=0,R=0$, kết quả bằng $M$.

Những tính chất này xuất phát từ đặc tả, nên giúp phát hiện sai nhóm phép toán hoặc nhầm vị trí bit.

## 14. Tương đương Boolean và các giả thiết mô hình

Trong chương trình, phép biến đổi cần xét tác dụng phụ và giá trị đầu vào được đọc tại thời điểm nào. Trong mạch, mô hình hàm Boolean mô tả giá trị ổn định, còn thời gian truyền qua các đường có thể khác nhau.

Do đó, cùng hàm Boolean là một kết luận chính xác về quan hệ đầu vào–đầu ra trong mô hình đã chọn. Nó chưa tự khẳng định hai chương trình có cùng mọi thao tác thực thi, hoặc hai mạch có cùng tín hiệu tạm thời khi đầu vào đang đổi.

Tương tự, một hệ có giá trị chưa biết hoặc một miền chân trị khác $\{0,1\}$ cần bảng phép toán riêng. Các luật hai giá trị không nên được chuyển nguyên xi sang một hệ ba giá trị chỉ vì các toán tử có cùng tên.

Việc nêu giả thiết giúp biết chính xác kết luận nào đã được chứng minh và phần nào cần một mô hình bổ sung.

## 15. Những lỗi ứng dụng thường gặp

| Lỗi | Cách sửa |
|---|---|
| Đặt OR ngoài toàn bộ điều kiện nên vô tình cho phép vượt qua các yêu cầu chung | Viết công thức và kiểm tra ngoặc trước khi chuyển sang mã. |
| Dùng `+` để bật cờ | Dùng OR để tránh nhớ số học và giữ tính lũy đẳng. |
| Dùng XOR để tắt một cờ bất kể trạng thái | Dùng AND với phần bù mặt nạ. |
| Dùng `(flags & mask) != 0` khi cần mọi cờ | Dùng `(flags & mask) == mask`. |
| Cho rằng “có mọi cờ của mặt nạ rỗng” phải sai | Phân biệt lượng từ mọi với tồn tại; có thể thêm kiểm tra miền nếu giao diện yêu cầu. |
| Dùng `~flags` làm phần bù trong vũ trụ ít bit mà không giới hạn lại | AND với mặt nạ vũ trụ. |
| Dùng kiểm tra lớn hơn $0$ cho mọi mặt nạ | Khác $0$ còn đúng khi bit được xét là bit dấu. |
| Biến đổi lời gọi hàm như các giá trị thuần túy | Xét đánh giá ngắn mạch và tác dụng phụ. |
| Nghĩ ít ký hiệu hơn luôn nghĩa là mạch tốt hơn theo mọi tiêu chí | Xác định số cổng, độ sâu và thư viện đang dùng. |

## 16. Bài tập tự kiểm tra

### Bài 1: Phủ định điều kiện

Viết điều kiện không được chạy của

$$
E\wedge\neg F\wedge(R\vee M).
$$

**Lời giải:**

$$
\neg E\vee F\vee(\neg R\wedge\neg M).
$$

### Bài 2: Đọc mặt nạ

Với bảng cờ của bài, `flags = 0b1001` có cho chạy không?

**Lời giải:** Có. `ENABLED` và `MANUAL` bật, `FAULT` tắt; điều kiện $R\vee M$ đúng dù `READY` tắt.

### Bài 3: Có ít nhất một hay có tất cả?

Cho `flags = 0b0011` và `mask = READY | MANUAL`. Tính `hasAny` và `hasAll`.

**Lời giải:** `hasAny` đúng vì có `READY`. `hasAll` sai vì không có `MANUAL`.

### Bài 4: Bật lặp và cộng lặp

Bắt đầu từ $0$, so sánh bật `READY` hai lần bằng OR với cộng giá trị `READY` hai lần.

**Lời giải:** OR cho `0010`, giữ đúng cờ `READY`. Cộng cho `0100`, chuyển thành bit của `FAULT`, nên không mô tả đúng việc bật lặp một cờ.

### Bài 5: Tắt và đảo

Với `flags = 0b0001`, so sánh kết quả của `flags & ~READY` và `flags ^ READY`.

**Lời giải:** Phép tắt giữ `0001` vì `READY` vốn đã tắt. XOR cho `0011`, tức bật thêm `READY`.

### Bài 6: Phần bù trong vũ trụ

Với `flags = 0b0011` và `ALL_FLAGS = 0b1111`, phần bù hợp lệ là gì?

**Lời giải:**

```text
(~0011) AND 1111 = 1100
```

Trong vũ trụ bốn cờ, phần bù gồm `FAULT` và `MANUAL`.

### Bài 7: Mạch tương ứng

Với thư viện NOT, AND và OR hai đầu vào, hãy dựng mạch cho quy tắc tác vụ bằng các nút trung gian.

**Lời giải:**

```text
n = NOT(F)
t = OR(R, M)
u = AND(E, n)
run = AND(u, t)
```

Cách dựng dùng bốn cổng và có độ sâu logic $3$ theo mô hình một mức mỗi cổng.

## 17. Cách áp dụng vào một bài toán mới

Hãy xác định các biến Boolean và viết yêu cầu bằng công thức có ngoặc rõ ràng. Sau đó dùng luật đại số để biến đổi, chọn cách biểu diễn dữ liệu và chứng minh mỗi phép toán trong biểu diễn tương ứng với phép toán của công thức.

Với điều kiện chương trình, cần hiểu đánh giá ngắn mạch. Với mặt nạ, cần hiểu vị trí bit và vũ trụ phần bù. Với mạch số, cần hiểu dây nối, thư viện cổng và tiêu chí chi phí. Cùng một nền tảng Boolean có thể phục vụ cả ba, miễn là sự tương ứng giữa giá trị, ký hiệu và triển khai được giữ rõ ràng.