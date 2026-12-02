# Máy Turing và ý tưởng về một mô hình tính toán tổng quát

> **Chương:** Mô hình tính toán  
> **Phạm vi:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối nguyên lý với chương trình chạy trên hệ điều hành, mạng, cơ sở dữ liệu và những bài toán thực tế.

Một chương trình có thể được viết bằng Python, C++, Java hoặc nhiều ngôn ngữ khác. Các máy thật có CPU, thanh ghi, bộ nhớ RAM và thiết bị lưu trữ rất khác nhau. Vậy ta dựa vào đâu để nói rằng **một bài toán có thuật toán giải được**, thay vì chỉ nói rằng một máy cụ thể hiện chạy được một chương trình?

**Máy Turing (Turing machine)** là một mô hình toán học cực kỳ đơn giản nhưng đủ mạnh để diễn tả khái niệm **tính toán theo thuật toán**. Nó chỉ có một dải ô nhớ, một đầu đọc/ghi và một số hữu hạn trạng thái điều khiển. Từ mô hình này có thể giải thích cách xử lý thông tin, mô phỏng chương trình khác, phân biệt bài toán giải được với bài toán không thể có thuật toán tổng quát, đồng thời phân tích thời gian và bộ nhớ. Tầm quan trọng của nó nằm ở **sức biểu đạt và khả năng lập luận**, không phải ở tốc độ hay hình dáng của một chiếc máy vật lý.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao khoa học máy tính dùng **mô hình tính toán trừu tượng** để nghiên cứu thuật toán độc lập với phần cứng và ngôn ngữ lập trình.
2. Mô tả chính xác vai trò của **băng nhớ**, **bảng chữ cái**, **đầu đọc/ghi**, **tập trạng thái** và **hàm chuyển** trong máy Turing xác định.
3. Theo dõi một phép tính từng bước bằng cấu hình của máy; đọc/viết được các quy tắc chuyển trạng thái đơn giản.
4. Phân biệt máy Turing thông thường với **máy Turing phổ quát** mô phỏng một máy khác được mã hóa thành dữ liệu.
5. Giải thích ý nghĩa và giới hạn của **luận đề Church–Turing**, tính **Turing-complete**, khái niệm *bài toán quyết định được* và *nhận biết được*.
6. Trình bày trực giác của **bài toán dừng** và lý do không tồn tại thuật toán tổng quát luôn quyết định đúng mọi chương trình có dừng hay không.
7. Phân biệt **có thể tính được** với **có thể tính hiệu quả**, và nối mô hình với trình thông dịch, hệ điều hành, mạng và cơ sở dữ liệu.

## 2. Vì sao cần một mô hình tính toán trừu tượng?

Một CPU thực thi lệnh máy; Python có trình thông dịch; cơ sở dữ liệu có bộ máy truy vấn; trình duyệt có bộ thực thi JavaScript. Nếu muốn chứng minh một nguyên lý cho **mọi thuật toán**, ta không thể chỉ dựa trên tập lệnh của một bộ xử lý hoặc cú pháp của một ngôn ngữ.

Mô hình trừu tượng cố ý bỏ qua những chi tiết không quyết định bản chất tính toán: tốc độ xung nhịp, số thanh ghi, kích thước cache, hệ điều hành và cách thiết bị lưu byte. Nó giữ những thành phần đủ để mô tả **dữ liệu**, **trạng thái**, **quy tắc thực hiện một bước** và **điều kiện dừng**.

Ba câu hỏi cần phân biệt:

| Câu hỏi | Lĩnh vực quan tâm | Ví dụ |
| --- | --- | --- |
| **Có thuật toán giải được không?** | Lý thuyết tính được (computability) | Có thuật toán tổng quát xác định mọi chương trình có dừng không? |
| **Nếu giải được, cần bao nhiêu tài nguyên?** | Độ phức tạp tính toán (complexity) | Thời gian tăng theo n hay theo 2^n? |
| **Làm thế nào chạy hiệu quả, tin cậy trên máy thật?** | Hệ thống và kỹ nghệ phần mềm | CPU, RAM, I/O, mạng, giao dịch và lỗi ảnh hưởng ra sao? |

Một bài toán có thể **tính được về nguyên lý** nhưng chưa có cách giải đủ nhanh với dữ liệu thực tế. Ngược lại, **không tính được trong mô hình tổng quát** không có nghĩa “máy hiện nay hơi chậm”; nó có nghĩa không có thuật toán đáp ứng đặc tả đó trên **mọi đầu vào hợp lệ**, dưới mô hình đã xác định.

## 3. Máy Turing được cấu tạo từ những gì?

Hãy hình dung một dải băng gồm các ô, mỗi ô chứa một ký hiệu; một **đầu đọc/ghi** đang đứng tại một ô. **Bộ điều khiển hữu hạn trạng thái** xem ký hiệu ở ô hiện tại, quyết định viết gì, chuyển sang trạng thái nào và dịch đầu đọc/ghi sang trái hoặc phải một ô.

~~~mermaid
flowchart TD
    A["Trạng thái hiện tại q"] --> C["Tra quy tắc chuyển δ(q, ký hiệu đang đọc)"]
    B["Ký hiệu trên ô dưới đầu đọc/ghi"] --> C
    C --> D["Ghi ký hiệu mới vào ô"]
    D --> E["Đổi sang trạng thái kế tiếp"]
    E --> F["Di chuyển đầu đọc/ghi một ô trái/phải"]
    F --> G{"Đã vào trạng thái dừng?"}
    G -->|"Chưa"| A
    G -->|"Rồi"| H["Chấp nhận hoặc từ chối"]
~~~

### 3.1. Các bộ phận của mô hình

| Bộ phận | Ký hiệu | Vai trò |
| --- | --- | --- |
| Tập trạng thái hữu hạn | \(Q\) | Ghi nhớ chế độ điều khiển hiện tại, không phải toàn bộ dữ liệu |
| Bảng chữ cái đầu vào | \(\Sigma\) | Những ký hiệu được phép xuất hiện trong đầu vào |
| Bảng chữ cái trên băng | \(\Gamma\) | Những ký hiệu máy có thể đọc/ghi, gồm ký hiệu đầu vào và ký hiệu phụ |
| Ô trống | \(\square\) | Ký hiệu của ô chưa chứa dữ liệu |
| Hàm chuyển | \(\delta\) | Quy tắc quyết định bước kế tiếp từ trạng thái và ký hiệu đọc |
| Trạng thái bắt đầu | \(q_0\) | Điểm bắt đầu tính toán |
| Trạng thái chấp nhận, từ chối | \(q_{\mathrm{accept}},q_{\mathrm{reject}}\) | Hai kiểu kết thúc có ý nghĩa với bài toán quyết định |
| Đầu đọc/ghi | — | Chỉ đọc/ghi một ô tại một thời điểm và di chuyển giữa các ô |

Ở phiên bản thường dùng trong bài này, **băng trải vô hạn về hai phía** và chỉ chứa hữu hạn ký hiệu khác trống tại thời điểm bắt đầu. Đây là một **lý tưởng hóa toán học**: máy thật có bộ nhớ hữu hạn; tính “không bị chặn sẵn” của băng chỉ nhằm tránh đặt một giới hạn bộ nhớ cố định vào định nghĩa thuật toán. Mỗi bước chỉ truy cập một ô, và nếu một phép tính dừng sau hữu hạn bước thì nó chỉ có thể thăm hữu hạn ô.

Những biến thể dùng băng vô hạn về một phía, nhiều băng hoặc cho phép đầu đọc/ghi không di chuyển có thể được thiết kế tương đương về **khả năng tính được**. Tuy nhiên số bước và sự thuận tiện khi cài đặt có thể khác nhau.

### 3.2. Định nghĩa hình thức của máy xác định

Một cách định nghĩa máy Turing xác định là bộ bảy:

\[
M=(Q,\Sigma,\Gamma,\delta,q_0,q_{\mathrm{accept}},q_{\mathrm{reject}}).
\]

Với các giả định:

- \(Q,\Sigma,\Gamma\) là những tập hữu hạn; \(\Sigma\subseteq\Gamma\setminus\{\square\}\).
- \(q_0,q_{\mathrm{accept}},q_{\mathrm{reject}}\in Q\); hai trạng thái dừng là khác nhau.
- Hàm chuyển trên các trạng thái chưa dừng có dạng:

\[
\delta:\bigl(Q\setminus\{q_{\mathrm{accept}},q_{\mathrm{reject}}\}\bigr)
\times\Gamma\longrightarrow Q\times\Gamma\times\{L,R\}.
\]

Một quy tắc \(\delta(q,a)=(q',b,R)\) nghĩa là: **đang ở trạng thái q và đọc ký hiệu a**, máy **viết b** vào ô đó, chuyển sang **q'** và dịch đầu **sang phải một ô**. \(\;L\) nghĩa là dịch sang trái. Trạng thái chấp nhận/từ chối không có bước chuyển tiếp.

Đây là biến thể hàm chuyển **toàn phần trên các trạng thái chưa dừng**; một số tài liệu cho phép hàm chuyển từng phần hoặc có động tác đứng yên. Những lựa chọn đó không thay đổi lớp bài toán tính được khi dùng quy ước nhất quán.

### 3.3. Trạng thái, cấu hình và phép tính

**Trạng thái** \(q\) chỉ là một thành phần của máy. **Cấu hình (configuration)** mới mô tả toàn bộ tình huống tại một thời điểm:

1. Tập nội dung các ô băng (mặc định là trống ngoài phần hữu hạn đã ghi).
2. Vị trí đầu đọc/ghi.
3. Trạng thái điều khiển hiện tại.

Một **bước tính toán** biến một cấu hình thành cấu hình khác theo \(\delta\). Một **phép tính (computation)** là chuỗi các cấu hình như vậy.

Với bài toán quyết định, máy **chấp nhận** đầu vào khi đến \(q_{\mathrm{accept}}\), **từ chối** khi đến \(q_{\mathrm{reject}}\). Nếu máy không bao giờ vào trạng thái dừng, nó **chạy mãi**; không thể suy từ việc chạy lâu rằng cuối cùng nó sẽ từ chối.

## 4. Ví dụ cụ thể: cộng một vào một số viết bằng vạch

### 4.1. Biểu diễn unary

Để tách ý tưởng tính toán khỏi phép toán nhị phân, ta biểu diễn số tự nhiên n bằng **n ký hiệu `1` liên tiếp**, gọi là **unary**:

| Số | Biểu diễn unary |
| --- | --- |
| 0 | Chuỗi rỗng \(\varepsilon\) |
| 1 | `1` |
| 2 | `11` |
| 3 | `111` |

Bài toán: với đầu vào `1^n`, ghi ra `1^(n+1)`. Chiến lược là đi sang phải qua mọi `1`, gặp ô trống đầu tiên thì ghi thêm một `1` và chấp nhận.

### 4.2. Bảng quy tắc chuyển

Chọn các trạng thái `scan` và `accept`; `accept` là trạng thái dừng chấp nhận. Bảng chữ cái đầu vào \(\Sigma=\{1\}\); bảng chữ cái băng \(\Gamma=\{1,\square\}\).

| Trạng thái hiện tại | Ký hiệu đọc | Ký hiệu ghi | Trạng thái tiếp theo | Dịch đầu |
| --- | --- | --- | --- | --- |
| `scan` | `1` | `1` | `scan` | R |
| `scan` | \(\square\) | `1` | `accept` | R |

**Chỉ hai quy tắc đã mô tả trọn vẹn tính toán** trên mọi đầu vào đúng dạng unary. Máy không cần phép cộng cài sẵn: “cộng một” xuất hiện nhờ **quy tắc chuyển và cách biểu diễn số**.

### 4.3. Theo dõi chuỗi `111` từng bước

Trong bảng sau, ký hiệu trong ngoặc vuông là ô đang được đọc; \(\square\) là ô trống.

| Bước | Trạng thái | Băng gần đầu đọc/ghi | Hành động |
| --- | --- | --- | --- |
| 0 | `scan` | `[1]11□` | Đọc `1`, giữ `1`, sang phải |
| 1 | `scan` | `1[1]1□` | Đọc `1`, giữ `1`, sang phải |
| 2 | `scan` | `11[1]□` | Đọc `1`, giữ `1`, sang phải |
| 3 | `scan` | `111[□]` | Ghi `1`, sang phải, chấp nhận |
| 4 | `accept` | `1111[□]` | Đã dừng, kết quả là `1111` |

Đầu vào n = 0 (băng trống) cũng hợp lệ: ngay bước đầu máy đọc \(\square\), ghi `1`, chấp nhận; kết quả biểu diễn số 1.

### 4.4. Tại sao phép tính đúng?

**Bất biến trong trạng thái `scan`:** sau khi đầu đã đi qua k ký hiệu `1`, k ký hiệu đầu vẫn không đổi; đầu đứng ở ô thứ k tính từ vị trí bắt đầu. Nếu đầu vào là `1^n`, tại k = n máy gặp ô trống ngay sau n ký hiệu, ghi thêm một `1` và dừng. Không ký hiệu `1` nào trước đó bị xóa hay di chuyển; đầu ra có đúng n + 1 ký hiệu.

Với n ký hiệu đầu vào, máy thực hiện **n + 1 bước chuyển**; thời gian \(\Theta(n+1)\), số ô mang dữ liệu trên băng sau khi dừng là n + 1, và số ô được thăm là \(O(n+1)\). Đây là phân tích trên **mô hình một băng** và **biểu diễn unary**; không được suy ngay sang chi phí cộng một số nhị phân trên máy thật. Một thay đổi cách biểu diễn dữ liệu có thể làm kích thước đầu vào và chi phí thao tác thay đổi rất lớn.

## 5. Ví dụ: nhận biết chuỗi nhị phân có số lượng `1` chẵn

Xét bài toán quyết định:

> Đầu vào là một chuỗi thuộc \(\{0,1\}^*\). Chấp nhận nếu số ký hiệu `1` trong chuỗi là **số chẵn**, ngược lại từ chối.

Dùng các trạng thái `even` (đã đọc số `1` chẵn) và `odd` (đã đọc số `1` lẻ). Ban đầu số lượng `1` bằng 0 nên ở `even`.

| Trạng thái | Đọc `0` | Đọc `1` | Đọc ô trống \(\square\) |
| --- | --- | --- | --- |
| `even` | Giữ `0`, ở `even`, R | Giữ `1`, sang `odd`, R | Sang `accept` |
| `odd` | Giữ `0`, ở `odd`, R | Giữ `1`, sang `even`, R | Sang `reject` |

Máy không cần ghi lại số lượng chính xác: **một bit trạng thái chẵn/lẻ** là đủ. Ví dụ:

| Tiền tố đã đọc | Số `1` trong tiền tố | Trạng thái |
| --- | --- | --- |
| \(\varepsilon\) | 0 | `even` |
| `1` | 1 | `odd` |
| `10` | 1 | `odd` |
| `101` | 2 | `even` |
| `1011` | 3 | `odd` → gặp ô trống thì từ chối |

**Bất biến:** sau khi đọc k ký hiệu, trạng thái `even` khi và chỉ khi số `1` trong k ký hiệu đầu là chẵn. Khi gặp ô trống cuối chuỗi, máy chấp nhận đúng các chuỗi thỏa yêu cầu. Với n ký hiệu, thời gian \(O(n)\); bộ nhớ làm việc bổ sung của bộ điều khiển là hữu hạn, không tăng theo n.

Ví dụ này cố ý đơn giản: nó cũng có thể thực hiện bằng **ôtômát hữu hạn (finite automaton)**, không cần khả năng viết lên băng. Máy Turing **bao hàm được** một mô hình yếu hơn, nhưng sức mạnh vượt trội của nó nằm ở khả năng đọc/ghi bộ nhớ làm việc **không bị chặn sẵn**.

## 6. Vì sao băng đọc/ghi khiến mô hình mạnh hơn?

Nếu bộ điều khiển chỉ có hữu hạn trạng thái, nó không thể ghi nhớ một số đếm lớn tùy ý **trong trạng thái điều khiển**. Nhưng máy Turing có thể ghi dấu lên băng, dịch chuyển trở lại dữ liệu cũ, rồi dùng những dấu ấy để theo dõi tiến độ. Cùng một bộ quy tắc hữu hạn có thể xử lý đầu vào dài tùy ý, miễn có đủ ô băng và thời gian theo nghĩa lý thuyết.

### 6.1. Ví dụ ngôn ngữ \(\{0^n1^n2^n\mid n\ge0\}\)

Bài toán: chấp nhận các chuỗi gồm **n số 0, tiếp đến n số 1, rồi n số 2**, chẳng hạn chuỗi rỗng, `012`, `001122`; từ chối `00112`, `0102`, `00011122`.

Một chiến lược máy Turing **một băng**:

1. Quét đầu vào để xác minh chuỗi có dạng `0*1*2*` (các nhóm đúng thứ tự); quay đầu đọc về đầu chuỗi.
2. Tìm ký hiệu `0` chưa xử lý đầu tiên, thay bằng `X`.
3. Đi sang phải tìm ký hiệu `1` chưa xử lý đầu tiên, thay bằng `Y`. Nếu không có, từ chối.
4. Đi tiếp sang phải tìm ký hiệu `2` chưa xử lý đầu tiên, thay bằng `Z`. Nếu không có, từ chối.
5. Quay về đầu dữ liệu và lặp từ bước 2.
6. Khi không còn `0` chưa xử lý, **chấp nhận chỉ nếu** cũng không còn `1` hoặc `2` chưa xử lý; ngược lại từ chối.

~~~text
Đầu vào hợp lệ:       0 0 1 1 2 2
Sau một lượt ghép:    X 0 Y 1 Z 2
Sau hai lượt ghép:    X X Y Y Z Z
Kiểm tra còn lại:     không còn 0, 1, 2 chưa ghép → chấp nhận
~~~

**Vai trò của băng:** `X`, `Y`, `Z` là các dấu vết “đã ghép cặp”, cho phép máy nhớ kết quả nhiều lượt xử lý mà **không cần thêm vô hạn trạng thái**. Một cài đặt cụ thể có thể dùng các trạng thái như `check_order`, `find_zero`, `find_one`, `find_two`, `return_left`, `verify_done`, `accept`, `reject`, với các quy tắc cho từng ký hiệu.

Với cách quét đi quét lại sơ đẳng, độ dài n nhóm tăng sẽ khiến thời gian có thể là **O(N²)** với N là tổng độ dài chuỗi; số ô băng dữ liệu được sử dụng là **O(N)**. Đây là nhận xét cho **chiến lược minh họa**, không phải khẳng định đây là cận tối ưu của ngôn ngữ.

Ngôn ngữ \(\{0^n1^n2^n\mid n\ge0\}\) **không phải ngôn ngữ phi ngữ cảnh (context-free)**, nên không thể nhận biết bằng một pushdown automaton một ngăn xếp theo mô hình chuẩn; tuy vậy máy Turing vẫn **quyết định được** nó. Đó là một dấu mốc minh họa sức mạnh biểu đạt của băng đọc/ghi.

### 6.2. Dữ liệu, bộ nhớ làm việc và điều khiển

Một máy Turing có **tập lệnh hữu hạn** và **bộ nhớ làm việc có thể phát triển**. Đây là sự tách biệt quan trọng:

- Bộ điều khiển quyết định bước kế tiếp dựa trên trạng thái hữu hạn và ký hiệu hiện tại.
- Băng lưu dữ liệu đầu vào, ký hiệu đánh dấu, kết quả trung gian và đầu ra.
- Đầu đọc/ghi giúp truy cập tuần tự và sửa dữ liệu, tạo thành một dạng bộ nhớ tổng quát.

Trong chương trình thật, biến, mảng, ngăn xếp lời gọi và heap đều phục vụ vai trò lưu trạng thái tính toán. Chúng không có cấu trúc vật lý giống băng của máy Turing; điểm tương đồng là **có thể mã hóa trạng thái và thực hiện một chuỗi bước hữu hạn theo quy tắc**.

## 7. Mô phỏng một máy Turing bằng chương trình

Không nhất thiết chế tạo một thiết bị có băng thật để học máy Turing. Ta có thể viết **bộ mô phỏng (simulator)**: dùng một cấu trúc dữ liệu để lưu những ô đã ghi, một biến giữ vị trí đầu đọc và một bảng ánh xạ từ `(trạng thái, ký hiệu)` đến quy tắc.

### 7.1. Bộ mô phỏng tối giản trong Python

Chương trình dưới đây dùng **dictionary** để lưu ô khác trống; những vị trí không có trong dictionary được hiểu là `□`. Vị trí có thể là số nguyên âm hoặc dương, nên nó mô phỏng băng hai phía mà không cần cấp phát vô hạn ô từ đầu.

~~~python
BLANK = "□"


def simulate_tm(word: str, rules: dict, start: str, limit: int = 1000):
    """Mô phỏng một máy Turing xác định theo bảng quy tắc đã cho.

    rules[(state, symbol)] = (next_state, written_symbol, step)
    step = -1 (sang trái) hoặc +1 (sang phải).
    """
    if limit < 1:
        raise ValueError("limit phải dương")

    tape = {index: symbol for index, symbol in enumerate(word)}
    head = 0
    state = start

    for used_steps in range(limit + 1):
        if state in {"accept", "reject"}:
            return state, tape, head, used_steps
        if used_steps == limit:
            break

        symbol = tape.get(head, BLANK)
        rule = rules.get((state, symbol))
        if rule is None:
            raise ValueError(f"Thiếu quy tắc cho {(state, symbol)!r}")

        new_state, new_symbol, direction = rule
        if direction not in (-1, 1):
            raise ValueError("Bước dịch đầu đọc phải là -1 hoặc 1")

        if new_symbol == BLANK:
            tape.pop(head, None)
        else:
            tape[head] = new_symbol

        state = new_state
        head += direction

    raise TimeoutError("Đã hết giới hạn bước mô phỏng")


increment_rules = {
    ("scan", "1"): ("scan", "1", +1),
    ("scan", BLANK): ("accept", "1", +1),
}

input_word = "111"
state, tape, head, steps = simulate_tm(
    input_word, increment_rules, start="scan"
)
output_word = "".join(tape[i] for i in range(len(input_word) + 1))

assert state == "accept"
assert output_word == "1111"
assert steps == 4
~~~

Phần mã này là **bộ thông dịch quy tắc minh họa**, không phải một triển khai đầy đủ của mọi dạng máy Turing hoặc một **máy Turing phổ quát hình thức**. Nó dùng tên `accept`/`reject` cố định, giả định bảng quy tắc và ký hiệu nhất quán, chưa kiểm tra toàn bộ định nghĩa hình thức. Dù vậy, nó thể hiện ý tưởng cốt lõi: **quy tắc máy trở thành dữ liệu**, còn cùng một vòng lặp thực thi chúng.

### 7.2. Tại sao cần giới hạn bước khi mô phỏng?

Một máy Turing có thể **không dừng**. Nếu mô phỏng không có giới hạn tài nguyên, chương trình có thể chạy mãi hoặc dùng hết bộ nhớ. Vì thế bộ mô phỏng dùng `limit` như một **giới hạn vận hành**.

Quan trọng: **vượt giới hạn không chứng minh máy không bao giờ dừng**. Nó chỉ chứng minh máy **chưa dừng trong số bước được cấp**. Một máy có thể dừng ở bước kế tiếp. Phân biệt “timeout” với “câu trả lời toán học rằng chương trình không dừng” là trọng tâm khi nghiên cứu bài toán dừng ở phần sau.

### 7.3. Phân biệt băng lý tưởng và cấu trúc dữ liệu máy thật

Dictionary Python dùng RAM hữu hạn; khi số ô đã ghi tăng vượt dung lượng, trình mô phỏng có thể báo lỗi hoặc bị hệ thống dừng. Máy Turing hình thức không giả định có giới hạn cố định như vậy. **Mô phỏng được một số lượng bước hữu hạn cụ thể** khác với **bảo đảm có tài nguyên cho mọi đầu vào và mọi thời điểm**.

Trong phân tích độ phức tạp, thao tác đọc/ghi một ô trên máy Turing là một **bước sơ cấp**. Trên Python, đọc dictionary có chi phí phụ thuộc cài đặt và phần cứng. Không nên lấy phép đo thời gian chương trình mô phỏng làm kết luận trực tiếp về số bước của mô hình toán học.

## 8. Máy Turing phổ quát: chương trình có thể là dữ liệu

### 8.1. Bước ý tưởng quan trọng

Máy Turing trong những ví dụ trước có bảng quy tắc **cố định**. Nếu muốn mô phỏng một máy khác, có vẻ ta phải viết một bộ điều khiển khác. Nhưng bảng quy tắc của một máy Turing có **mô tả hữu hạn**, nên có thể **mã hóa mô tả ấy thành một chuỗi hữu hạn**.

Gọi \(\langle M\rangle\) là cách mã hóa một máy Turing \(M\), và \(w\) là đầu vào dành cho \(M\). Một **máy Turing phổ quát (universal Turing machine)**, ký hiệu \(U\), nhận:

\[
U(\langle M\rangle,w)
\]

rồi diễn giải mô tả của \(M\) và **mô phỏng hành vi của \(M\) trên \(w\)**.

~~~mermaid
flowchart LR
    A["Mô tả hữu hạn của máy M"] --> C["Máy Turing phổ quát U"]
    B["Dữ liệu đầu vào w"] --> C
    C --> D["Mô phỏng từng bước M trên w"]
    D --> E{"M dừng?"}
    E -->|"Chấp nhận"| F["U chấp nhận"]
    E -->|"Từ chối"| G["U từ chối"]
    E -->|"Chưa dừng"| H["U tiếp tục mô phỏng"]
    H --> D
~~~

Nếu \(M(w)\) chấp nhận thì \(U(\langle M\rangle,w)\) chấp nhận; nếu \(M(w)\) từ chối thì U từ chối; nếu \(M(w)\) chạy mãi thì U cũng mô phỏng mãi. Mục tiêu của U là **giữ đúng hành vi**, chứ không phải biết trước M có dừng hay không.

### 8.2. Mã hóa máy và đầu vào

Để U hiểu một máy bất kỳ, cần một quy tắc mã hóa hiệu quả và không mơ hồ:

1. Đánh số trạng thái và ký hiệu của M bằng các số tự nhiên.
2. Mã hóa từng quy tắc chuyển thành một chuỗi trên bảng chữ cái cố định, có dấu phân cách hoặc cách tự phân định độ dài.
3. Mã hóa trạng thái bắt đầu, trạng thái dừng, bảng chữ cái và đầu vào w.
4. Cho U đọc chuỗi mã hóa, tạo biểu diễn cấu hình của M và lần lượt cập nhật theo quy tắc.

Không có một định dạng chuỗi duy nhất bắt buộc. Điều kiện quan trọng là **quy tắc biểu diễn hữu hạn, giải mã được một cách có thuật toán và phân biệt chính xác những máy/đầu vào hợp lệ**.

Về mặt khái niệm, U có thể giữ trên băng mã của M, băng được mô phỏng của M, vị trí đầu đọc/ghi ảo và trạng thái ảo. Khi muốn mô phỏng một bước, U tìm quy tắc tương ứng, ghi ký hiệu mới vào mô hình băng và cập nhật vị trí/trạng thái. Quá trình này chậm hơn việc chạy trực tiếp một bước của M nhưng không thay đổi **đáp án cuối cùng khi M dừng**.

### 8.3. Vì sao ý tưởng phổ quát quan trọng?

Máy Turing phổ quát đưa ra mô hình về **thiết bị lập trình được**: thay vì chế tạo phần cứng khác nhau cho mỗi bài toán, ta có một bộ máy chung và thay đổi **mô tả chương trình**.

Có liên hệ ý tưởng với:

- **Trình thông dịch:** chương trình thông dịch đọc cú pháp/bytecode và thực hiện hành vi mô tả bởi đầu vào.
- **Máy ảo:** mô phỏng một tập lệnh và trạng thái thực thi khác trên phần cứng nền.
- **Trình biên dịch:** chuyển mô tả chương trình sang biểu diễn khác giữ nguyên hành vi mong muốn trong phạm vi ngữ nghĩa.
- **Máy tính lưu trữ chương trình:** lệnh có thể được biểu diễn thành dữ liệu trong bộ nhớ, cho phép cùng phần cứng chạy nhiều chương trình.

Các hệ thống thực tế có bộ nhớ hữu hạn, ngoại lệ, quyền truy cập và nhiều chi tiết kiến trúc; chúng **không phải bản sao vật lý của U**. Điểm cốt lõi chung là **cùng một bộ máy thực thi có thể xử lý những mô tả chương trình khác nhau**.

### 8.4. Phổ quát không có nghĩa là giải được mọi câu hỏi

Máy U có thể **mô phỏng mọi máy Turing** nếu được cấp mô tả hợp lệ và tài nguyên lý tưởng, nhưng không phải vì thế nó **quyết định được mọi tính chất của mọi chương trình**. Nếu một chương trình mô phỏng không dừng, U cũng không có quyền năng mặc định để xác định thời điểm vô hạn ấy từ trước. Đây chính là cầu nối sang giới hạn tính toán.

## 9. Luận đề Church–Turing và khái niệm Turing-complete

### 9.1. Luận đề Church–Turing phát biểu gì?

**Luận đề Church–Turing** phát biểu, ở cách hiểu thông dụng: mọi hàm tính được bằng một **phương pháp cơ học/thuật toán hiệu quả theo nghĩa hình thức hóa trực giác** đều có thể tính được bằng máy Turing.

Thuật ngữ *hiệu quả* ở đây có nghĩa là quy trình gồm các bước cơ học hữu hạn, xác định, chứ **không** có nghĩa là chạy nhanh với tài nguyên thực tế. Vì vậy không nên diễn dịch luận đề thành “mọi phép tính đều làm được trong một giây”.

Đây là một **luận đề nối khái niệm trực giác “thuật toán” với một mô hình toán học**, không phải định lý được chứng minh từ các tiên đề hình thức về chính khái niệm trực giác đó. Lý do luận đề được chấp nhận rộng rãi là nhiều mô hình hình thức độc lập — như **lambda calculus**, **hàm đệ quy** và **máy Turing** — đều mô tả cùng lớp hàm tính được khi được định nghĩa phù hợp.

### 9.2. Điều gì là định lý, điều gì là luận đề?

- Có thể **chứng minh bằng toán học** rằng những mô hình đã được xác định hình thức, ví dụ máy Turing và một hệ lambda calculus phù hợp, có cùng khả năng biểu diễn các hàm tính được.
- Không thể coi sự tương đương hình thức ấy tự động là chứng minh toán học rằng mọi ý tưởng “phép tính cơ học” trong trực giác đều đã được bao trùm; đó là phần nội dung của luận đề.
- Không nên nhầm luận đề về **khả năng tính được** với những phát biểu mạnh hơn về **hiệu quả đa thức** của mô phỏng. Các phát biểu về hiệu quả phụ thuộc mô hình chi phí và có thể bị thách thức bởi những mô hình tính toán như lượng tử.

**Máy tính lượng tử theo mô hình chuẩn** có thể khác máy cổ điển về **chi phí tính toán** đối với một số bài toán, nhưng không vì thế mà tự động cho khả năng giải chính xác những bài toán không tính được theo mô hình Turing thông thường. Cần phân biệt tranh luận về **tốc độ** và về **khả năng quyết định**.

### 9.3. Turing-complete nghĩa là gì?

Một ngôn ngữ hoặc mô hình được gọi là **Turing-complete** nếu, dưới các giả định lý tưởng phù hợp như **bộ nhớ không bị giới hạn cố định**, nó có thể mô phỏng mọi phép tính của máy Turing. Ví dụ, một ngôn ngữ lập trình tổng quát có điều kiện, vòng lặp và cơ chế lưu trữ đủ linh hoạt thường có thể diễn đạt mô hình Turing.

Không nên suy từ nhãn này ra các khẳng định khác:

- **Turing-complete không có nghĩa mọi chương trình trong ngôn ngữ đều dừng.**
- **Không có nghĩa mọi bài toán đều quyết định được.**
- **Không có nghĩa mọi chương trình chạy nhanh hoặc luôn có đủ RAM.**
- **Không có nghĩa không thể có ngôn ngữ hạn chế ít biểu đạt hơn nhưng an toàn hơn cho một mục tiêu cụ thể.**

Một **máy Turing phổ quát** là đối tượng cụ thể thực hiện mô phỏng chương trình; **Turing-complete** là tính chất về khả năng biểu đạt/mô phỏng của một hệ hình thức. Hai khái niệm gần nhau nhưng không đồng nghĩa từng chữ.

## 10. Tính được, nhận biết được và quyết định được

### 10.1. Ngôn ngữ và bài toán quyết định

Trong lý thuyết tính toán, một **ngôn ngữ hình thức** là một tập các chuỗi trên bảng chữ cái hữu hạn. Nhiều bài toán *có/không* có thể chuyển thành:

> Với chuỗi đầu vào w, hãy quyết định \(w\in L\) hay \(w\notin L\).

Ví dụ, \(L_{\text{even}}\) là tập chuỗi nhị phân chứa số lượng `1` chẵn. Máy ở mục 5 luôn đọc hết chuỗi rồi chấp nhận hoặc từ chối, nên nó **quyết định** ngôn ngữ ấy.

Trong mô hình chuẩn:

- **Máy nhận biết (recognizer)** ngôn ngữ L: chấp nhận mọi \(w\in L\); với \(w\notin L\), có thể **từ chối** hoặc **chạy mãi**.
- **Máy quyết định (decider)** ngôn ngữ L: **dừng trên mọi đầu vào** và chấp nhận chính xác khi \(w\in L\), từ chối khi \(w\notin L\).

Một ngôn ngữ có recognizer được gọi là **Turing-nhận biết được (Turing-recognizable)**, còn có tên *recursively enumerable* trong văn liệu cổ điển. Một ngôn ngữ có decider được gọi là **quyết định được (decidable)**, hay *recursive* theo thuật ngữ lịch sử.

| Tình huống | Recognizer | Decider |
| --- | --- | --- |
| Đầu vào **thuộc** L | Phải có lúc chấp nhận | Phải dừng và chấp nhận |
| Đầu vào **không thuộc** L | Có thể từ chối hoặc chạy mãi | Phải dừng và từ chối |
| Có bảo đảm dừng cho **mọi** đầu vào? | Không | Có |
| Có thể dùng làm dịch vụ trả lời yes/no trong mọi trường hợp? | Không tự bảo đảm | Về nguyên lý có, dù có thể rất chậm |

Mọi ngôn ngữ quyết định được cũng nhận biết được, nhưng **không phải ngôn ngữ nhận biết được nào cũng quyết định được**. Sự khác biệt nằm ở việc xử lý **đầu vào không thuộc tập**: một recognizer có thể không bao giờ trả câu trả lời âm.

### 10.2. Hàm tính được và trường hợp không dừng

Với bài toán tính hàm, không chỉ hỏi chấp nhận hay từ chối. Ta có thể dùng vùng băng quy ước làm đầu ra, và gọi hàm **tính được** nếu có máy Turing tạo đúng đầu ra theo đặc tả.

Hai khái niệm cần tách:

- **Hàm toàn phần (total function):** được xác định trên mọi đầu vào trong miền; máy tính hàm phải dừng với đúng kết quả ở mọi đầu vào ấy.
- **Hàm từng phần (partial function):** có thể không được xác định trên một số đầu vào; máy biểu diễn hàm có thể chạy mãi ở những đầu vào đó.

Trong lập trình thực tế, hàm có kiểu trả về `int` vẫn có thể gặp vòng lặp vô hạn, lỗi hệ thống hoặc bị hủy bởi giới hạn tài nguyên. **Khai báo kiểu không tự chứng minh tính kết thúc**. Với một chương trình lý tưởng hóa, câu hỏi “có dừng với đầu vào này không?” dẫn tới bài toán dừng.

### 10.3. Ví dụ một bài toán nhận biết được nhưng không quyết định được

Định nghĩa:

\[
\operatorname{HALT}=
\{\langle M,w\rangle\mid
M\text{ dừng khi chạy với đầu vào }w\}.
\]

Có thể xây recognizer cho HALT: nhận mô tả M và w, **mô phỏng M trên w**. Nếu M chấp nhận hoặc từ chối (cả hai đều là dừng), recognizer chấp nhận rằng cặp đó thuộc HALT. Nếu M không dừng, recognizer cũng chạy mãi.

Vì vậy **HALT nhận biết được**. Nhưng không tồn tại thuật toán tổng quát **luôn dừng và quyết định đúng** mọi cặp máy–đầu vào có thuộc HALT không. Ta sẽ thấy trực giác chứng minh dưới đây.

## 11. Bài toán dừng (Halting Problem): giới hạn của tính toán tổng quát

### 11.1. Câu hỏi tưởng như đơn giản

Giả sử muốn xây một chương trình `halts(program, input)` có bảo đảm:

1. Nhận mô tả của **bất kỳ chương trình hợp lệ** và dữ liệu đầu vào.
2. **Luôn kết thúc** sau hữu hạn bước.
3. Trả `True` nếu chương trình đó cuối cùng dừng trên đầu vào đã cho; trả `False` nếu nó chạy mãi.
4. **Không bao giờ trả sai**.

Nếu có công cụ như vậy, ta có thể biết trước mọi vòng lặp vô hạn. Nhưng chính các yêu cầu “mọi chương trình”, “mọi đầu vào”, “luôn dừng” và “luôn đúng” khiến nhiệm vụ bất khả thi trong mô hình Turing.

### 11.2. Chứng minh phản chứng bằng tự tham chiếu

Giả sử tồn tại bộ quyết định \(H(P,x)\) đáp ứng các điều kiện trên. Ta dùng H để xây một chương trình mới **D**, nhận một mã chương trình `p`:

~~~text
D(p):
    nếu H(p, p) trả True:
        lặp mãi, không dừng
    ngược lại:
        dừng ngay
~~~

Vì H được giả định áp dụng cho **mọi** chương trình và đầu vào hợp lệ, có thể hỏi điều gì xảy ra khi chạy **D với chính mã của D**:

\[
D(\langle D\rangle).
\]

Phân tích hai trường hợp:

| H dự đoán về D với đầu vào là mã D | Theo định nghĩa D sẽ làm gì? | Mâu thuẫn |
| --- | --- | --- |
| H nói **D sẽ dừng** | D chọn nhánh **lặp mãi** | H đã dự đoán sai |
| H nói **D sẽ không dừng** | D chọn nhánh **dừng ngay** | H đã dự đoán sai |

Cả hai trường hợp đều trái giả định H luôn trả lời đúng. Vì vậy **không tồn tại H tổng quát như đã giả sử**. Đây là cách trình bày trực giác của phép **đường chéo hóa (diagonalization)**; nó dựa trên khả năng biểu diễn chương trình như dữ liệu và cho một chương trình nhận mã chương trình khác làm đầu vào.

### 11.3. Những điều chứng minh *không* nói

Kết quả bất khả quyết của bài toán dừng **không** có nghĩa:

- Không thể chứng minh bất kỳ chương trình cụ thể nào sẽ dừng. Ví dụ một vòng lặp có biến đếm giảm về 0 với cận hữu hạn có thể được chứng minh kết thúc.
- Trình biên dịch hoặc công cụ phân tích tĩnh đều vô ích. Chúng có thể phát hiện nhiều lỗi, chứng minh tính chất cho **một lớp chương trình hạn chế**, hoặc trả “chưa biết”.
- Không thể chạy thử và xem chương trình có dừng trong 1.000 bước. Có thể làm được; nhưng **quá 1.000 bước mà chưa dừng không chứng minh nó chạy mãi**.
- Máy mạnh hơn, nhiều RAM hơn hoặc chạy lâu hơn có thể tạo bộ quyết định tổng quát đúng cho mọi chương trình trong mô hình chuẩn.

Thực tế, công cụ phân tích cần đưa ra lựa chọn: giới hạn lớp đầu vào, dùng bảo đảm một phía, trả trạng thái **unknown**, hoặc chấp nhận có thể có cảnh báo sai/bỏ sót tùy mục đích. Những lựa chọn này thuộc **đặc tả công cụ**, không phải “bản sửa lỗi” cho định lý.

### 11.4. Liên hệ với việc xác minh phần mềm

Những công cụ như **static analyzer**, **model checker**, bộ kiểm tra termination, prover hoặc trình tối ưu mã đều thực hiện công việc quan trọng bằng cách tận dụng cấu trúc, giả định và phạm vi cụ thể:

- Nếu chương trình chỉ gồm vòng lặp có biến đếm với miền hữu hạn và không có tác động bên ngoài, có thể phân tích được tính kết thúc theo quy tắc phù hợp.
- Nếu trạng thái hệ thống hữu hạn và có thể duyệt đầy đủ, model checking có thể xác minh những tính chất đã được đặc tả trong mô hình.
- Nếu không thể kết luận, công cụ nghiêm túc có thể báo **không đủ thông tin**, dùng timeout hoặc yêu cầu giả định bổ sung.

Điều quan trọng là phân biệt **một chứng minh áp dụng dưới tiền điều kiện rõ ràng** với lời khẳng định không thể có một bộ kiểm tra tuyệt đối cho mọi phần mềm.

## 12. Khả năng tính được khác với độ phức tạp

### 12.1. Đếm bước và số ô băng

Với đầu vào có độ dài n, ta thường xét:

- **Thời gian \(T(n)\):** số bước chuyển mà máy thực hiện, có thể xét trường hợp xấu nhất, trung bình hoặc kỳ vọng theo mô hình rõ ràng.
- **Không gian \(S(n)\):** số ô băng được dùng/thăm theo quy ước phân tích, có thể tách bộ nhớ đầu vào và bộ nhớ làm việc.

Trong mô hình chuẩn, một lần đọc ký hiệu, viết ký hiệu và dịch đầu một ô được tính như một **bước**. Không nên đồng nhất một bước máy Turing với một lệnh máy CPU hoặc một thao tác Python có cùng thời gian vật lý.

Ví dụ máy cộng một unary ở mục 4 có \(T(n)=\Theta(n+1)\), vì phải đi qua n ô rồi ghi thêm một ô. Nếu **giá trị số** là N, biểu diễn unary dài N ký hiệu, nhưng biểu diễn nhị phân của cùng số dương thường chỉ dài \(\Theta(\log N)\) bit. Vì thế một thuật toán tuyến tính theo **độ dài chuỗi unary** có thể cần thời gian rất khác so với thao tác trên biểu diễn nhị phân. Muốn so sánh công bằng phải nói rõ n là **số ký hiệu đầu vào**, không chỉ là giá trị toán học.

### 12.2. Một bài toán có thuật toán nhưng chi phí quá lớn

Giả sử một bài toán có thuật toán tổng quát chạy trong \(O(2^n)\) bước. Với n = 10, giá trị \(2^{10}=1024\) còn dễ hình dung; với n = 100, giá trị \(2^{100}\) đã khổng lồ. Đây chỉ là so sánh **tốc độ tăng**, không phải dự báo chính xác số giây. Hằng số ẩn và máy thật còn tác động đến thời gian, nhưng tốc độ tăng theo hàm mũ là trở ngại căn bản khi kích thước n lớn.

**Quyết định được** không bảo đảm **giải được trong ngân sách thực tế**. Một bài toán không quyết định được thì ngay cả mục tiêu luôn trả lời đúng cho mọi đầu vào cũng không có thuật toán, bất kể hiệu năng. Hai kiểu giới hạn phải được đặt ở hai lớp khác nhau:

| Loại giới hạn | Câu hỏi | Khi gặp khó khăn |
| --- | --- | --- |
| **Tính được / quyết định được** | Có thuật toán đúng cho mọi đầu vào hợp lệ không? | Phân tích lý thuyết, chứng minh bất khả quyết hoặc thu hẹp phạm vi |
| **Độ phức tạp** | Thuật toán cần tăng bao nhiêu bước/bộ nhớ? | Tối ưu thuật toán, dữ liệu, xấp xỉ, tham số hóa, cải tiến mô hình |
| **Tài nguyên vận hành** | Có chạy đủ nhanh và an toàn trên hệ thống thật không? | Đo CPU, RAM, I/O, mạng, đặt quota và kiểm soát lỗi |

### 12.3. Một băng, nhiều băng và các mô hình chi phí

Máy Turing **nhiều băng** có nhiều đầu đọc/ghi trên những băng khác nhau; điều đó giúp mô tả thuật toán thuận tiện và có thể làm giảm số bước. Nhưng với một số hữu hạn băng, mô hình nhiều băng **không tính được hàm mới** so với máy Turing một băng: có thể mã hóa và mô phỏng dữ liệu của các băng trên một băng.

Về độ phức tạp, phép mô phỏng có thể làm tăng thời gian. Một kết quả tiêu chuẩn cho máy nhiều băng xác định chạy t bước là có thể mô phỏng bằng một máy một băng với mức thời gian **O(t²)** theo cách xây dựng thông thường (với những điều kiện biểu diễn thích hợp). Như vậy:

> **Tương đương về khả năng tính được** không có nghĩa **số bước hoặc hằng số hiệu năng bằng nhau**.

Mô hình **RAM (Random Access Machine)** giống cách lập trình trên máy thật hơn ở khả năng truy cập ô nhớ theo địa chỉ. Với mô hình thao tác cơ bản và giả định chi phí hợp lý, RAM và máy Turing biểu diễn cùng lớp hàm tính được; tuy vậy cách đếm thời gian có thể khác nhiều. Nếu cho phép một phép toán “một bước” xử lý số nguyên lớn tùy ý mà không tính độ dài bit, mô hình chi phí có thể tạo những so sánh hiệu năng thiếu thực tế.

### 12.4. Tính phổ quát và vấn đề \(P\) so với \(NP\)

Máy Turing còn là nền tảng hình thức cho các lớp độ phức tạp, ví dụ **P** (bài toán quyết định giải được trong thời gian đa thức bằng máy Turing xác định) và **NP** (có chứng nhận có thể kiểm tra trong thời gian đa thức, theo định nghĩa thích hợp). Câu hỏi \(P=NP?\) là vấn đề **hiệu quả tính toán**, không phải câu hỏi máy Turing có thể biểu diễn phép tính hay không.

Trong phạm vi nhập môn, điều cần nhớ là: **một bài toán có thể quyết định được nhưng không biết có thuật toán thời gian đa thức hay không**, và việc đặt tên một lớp độ phức tạp không tự chứng minh thuật toán cụ thể đã tối ưu.

## 13. Máy Turing đặt cạnh những mô hình tính toán khác

### 13.1. So sánh sức mạnh biểu đạt

| Mô hình | Bộ nhớ trừu tượng | Loại bài toán/ngôn ngữ điển hình | Hạn chế/đặc trưng |
| --- | --- | --- | --- |
| **Ôtômát hữu hạn xác định (DFA)** | Hữu hạn trạng thái, không có bộ nhớ làm việc tăng theo đầu vào | Ngôn ngữ **chính quy (regular)**, ví dụ số lượng `1` chẵn | Không đếm chính xác tùy ý số lượng 0 phải bằng số lượng 1 |
| **Ôtômát ngăn xếp (PDA)** | Hữu hạn trạng thái + một ngăn xếp không bị chặn | PDA **không xác định** nhận biết ngôn ngữ **phi ngữ cảnh**, ví dụ ngoặc cân bằng | Một ngăn xếp chuẩn không đủ nhận mọi ngôn ngữ Turing-quyết định được |
| **Máy Turing** | Băng đọc/ghi không bị chặn sẵn | Có thể quyết định nhiều ngôn ngữ hơn, ví dụ \(\{0^n1^n2^n\}\) | Không giải được mọi bài toán: có những tập không quyết định được |
| **Lambda calculus** | Biểu thức và phép rút gọn có cấu trúc đệ quy | Diễn tả phép tính và hàm | Cách biểu diễn và bước tính khác máy băng |
| **Mô hình RAM** | Bộ nhớ địa chỉ hóa và thao tác cơ bản | Gần với phân tích chương trình tổng quát | Chi phí phụ thuộc quy ước kích thước từ, phép toán và truy cập |

Nói “PDA nhận biết ngôn ngữ phi ngữ cảnh” ở đây chỉ đúng cho **PDA không xác định** theo định nghĩa chuẩn. PDA xác định nhận một lớp hẹp hơn. Điều này minh họa vì sao từ “xác định/không xác định” và các giả định của mô hình không nên bỏ qua.

### 13.2. Không xác định (nondeterministic) không có nghĩa là máy gieo xúc xắc

Một **máy Turing không xác định (nondeterministic Turing machine)** có thể có nhiều bước chuyển khả dĩ từ cùng một cấu hình. Phép tính tạo thành cây nhánh, và trong cách định nghĩa nhận biết phổ biến, một đầu vào được **chấp nhận nếu có ít nhất một nhánh chấp nhận**.

Đây là **mô hình toán học về các lựa chọn khả dĩ**, không phải khẳng định máy thật có thể tùy ý đoán đúng đường đi hoặc thuật toán chọn ngẫu nhiên tự động đạt cùng bảo đảm. Máy Turing xác định có thể duyệt các nhánh của máy không xác định theo chiến lược phù hợp để mô phỏng khả năng nhận biết/quyết định, tuy chi phí có thể tăng đáng kể.

Máy Turing xác định và không xác định **tương đương về lớp ngôn ngữ quyết định được**, nhưng quan hệ về **độ phức tạp thời gian** dẫn đến những câu hỏi chưa giải quyết như \(P\) so với \(NP\).

### 13.3. Chọn mô hình phù hợp thay vì luôn dùng mô hình mạnh nhất

Nếu chỉ cần kiểm tra chuỗi có kết thúc bằng `.csv`, một mô hình máy trạng thái hữu hạn thường đã đủ. Nếu cần kiểm tra một cấu trúc ngoặc lồng nhau không bị giới hạn sẵn, ngăn xếp là mô hình tự nhiên. Nếu cần thao tác trên cấu trúc dữ liệu tùy ý, mô phỏng các phép tính tổng quát hoặc nghiên cứu giới hạn thuật toán, mô hình Turing phù hợp hơn.

Trong thiết kế phần mềm, **giới hạn khả năng biểu đạt** cũng có thể là lợi thế: một ngôn ngữ truy vấn, cấu hình hoặc biểu thức chính sách bị hạn chế có thể dễ phân tích, dễ kiểm soát tài nguyên và dễ kiểm chứng hơn một ngôn ngữ cho phép vòng lặp tùy ý.

## 14. Liên hệ với chương trình và hệ thống hiện đại

### 14.1. Từ mô tả chương trình đến thực thi

Ở mức trừu tượng, một máy Turing phổ quát nhận **mã chương trình + dữ liệu**, rồi diễn giải từng bước. Một môi trường thực thi hiện đại có thể làm điều tương tự theo kiến trúc khác:

~~~mermaid
flowchart TD
    A["Mã nguồn của ứng dụng"] --> B["Biên dịch / dịch ra bytecode"]
    B --> C["Runtime, máy ảo hoặc CPU"]
    D["Dữ liệu đầu vào"] --> C
    C --> E["Các bước cập nhật trạng thái"]
    E --> F["Kết quả, I/O hoặc trạng thái lỗi"]
    E --> G{"Đã kết thúc?"}
    G -->|"Chưa"| E
    G -->|"Rồi"| F
~~~

Sơ đồ chỉ nhằm làm nổi bật **chương trình như dữ liệu** và **chuỗi bước xử lý trạng thái**. Trình biên dịch không nhất thiết thực hiện giống máy Turing phổ quát; CPU và hệ điều hành cũng có nhiều cơ chế song song, ngắt, quyền truy cập và ngoại lệ mà mô hình băng một đầu đọc không diễn tả trực tiếp. Các chi tiết ấy có thể được **mã hóa và mô phỏng** khi cần nghiên cứu khả năng tính được, nhưng mô phỏng có thể không phản ánh hiệu năng thực tế.

### 14.2. Hệ điều hành không thể “tiên tri” mọi vòng lặp vô hạn

Hệ điều hành có thể cấp CPU theo lượt, giới hạn bộ nhớ, dừng tiến trình, theo dõi file và socket hoặc đặt **timeout**. Nó không phải một bộ quyết định tổng quát cho bài toán dừng. Nếu tiến trình đã dùng hết ngân sách CPU mà chưa kết thúc, hệ điều hành có thể **dừng nó theo chính sách**, không thể suy từ đó rằng tiến trình ấy **không thể kết thúc với thêm thời gian**.

Đây là lý do các môi trường chạy mã không đáng tin thường phải kết hợp:

- **Giới hạn thời gian/CPU** và bộ nhớ.
- **Cô lập tiến trình, sandbox hoặc cơ chế tương ứng** để hạn chế tài nguyên và quyền.
- **Giới hạn I/O, truy cập tệp và mạng** theo mô hình an toàn.
- **Phát hiện và xử lý lỗi** thay vì tin chương trình bất kỳ sẽ tự dừng hợp lệ.

Các cơ chế đó quản lý **rủi ro vận hành**, không phủ định kết quả lý thuyết về tính không quyết định được.

### 14.3. Mạng và hệ thống phân tán: thêm nguồn bất định

Máy Turing xác định trừu tượng chỉ có một quy tắc chuyển cho mỗi cấu hình; hệ thống phân tán gồm nhiều tiến trình và thông điệp có thể đến trễ, mất hoặc được xử lý theo những lịch xen kẽ khác nhau. Khi thiết kế một dịch vụ, ngoài bài toán tính được còn có vấn đề:

- Trạng thái của từng nút có nhất quán không?
- Có thể xác định yêu cầu đã được thực hiện dù phản hồi thất lạc không?
- Khi mạng đứt, nên thử lại, chờ hay trả lỗi?
- Một vòng lặp chờ phản hồi đang **thực sự không dừng** hay chỉ gặp độ trễ dài?

Không thể thay toàn bộ phân tích phân tán bằng một mô hình máy Turing một băng, nhưng mô hình tính toán giúp ta phân biệt **thuật toán xử lý dữ liệu**, **đặc tả tính đúng** và **giả định về môi trường thực thi**.

### 14.4. Cơ sở dữ liệu và chương trình giới hạn

Một câu SQL đơn giản như:

~~~sql
SELECT id, title
FROM books
WHERE available = TRUE;
~~~

diễn tả một yêu cầu truy vấn dữ liệu, chứ không trực tiếp đưa ra một bảng chuyển trạng thái kiểu máy Turing. Hệ quản trị cơ sở dữ liệu có thể dùng thuật toán chỉ mục, sắp xếp, tối ưu kế hoạch và thực thi giao dịch để trả kết quả.

Một số hệ ngôn ngữ cơ sở dữ liệu hoặc phần mở rộng thủ tục cho phép lập trình tổng quát với vòng lặp và cập nhật trạng thái; những hệ khác cố ý **hạn chế khả năng biểu đạt** để dễ phân tích và tối ưu. Không nên nói “mọi câu SQL đều Turing-complete”, cũng không nên suy rằng cứ là câu truy vấn thì **chắc chắn chạy nhanh**. Tính đúng kết quả, khả năng dừng, tài nguyên và thời gian thực thi phải được xét theo ngữ nghĩa và giới hạn cụ thể.

### 14.5. Trình biên dịch và phân tích tĩnh

Trình biên dịch có thể chứng minh những tính chất **cục bộ** như biến đã được khai báo, kiểu dữ liệu phù hợp, hoặc một phép truy cập nằm trong giới hạn trong những tình huống nhất định. Nhưng nếu cho phép chương trình tùy ý, không thể có một bộ kiểm tra luôn dừng và phán đoán chính xác **mọi tính chất ngữ nghĩa không tầm thường** của chương trình, trong những điều kiện hình thức tương ứng.

Đó là lý do phân tích phần mềm thực tế dựa trên **giả định, xấp xỉ, giới hạn phạm vi** và bằng chứng cụ thể. Một bộ phân tích có thể ưu tiên không bỏ sót nguy cơ nhưng tạo cảnh báo giả; một bộ khác ưu tiên ít cảnh báo nhưng không bao phủ mọi tình huống. Cần đọc rõ bảo đảm của công cụ thay vì coi “không thấy cảnh báo” là chứng minh chương trình đúng trên mọi đầu vào.

## 15. Những nhầm lẫn thường gặp về máy Turing

| Ngộ nhận | Cách hiểu đúng hơn |
| --- | --- |
| “Máy Turing là một chiếc máy có băng từ đang được bán.” | Đây là **mô hình toán học**, không phải thiết bị thương mại cụ thể. |
| “Tập trạng thái hữu hạn khiến máy chỉ xử lý được đầu vào ngắn.” | Máy có **băng làm việc không bị chặn sẵn**; trạng thái chỉ là bộ điều khiển. |
| “Có băng vô hạn nghĩa là máy thực sự dùng vô hạn ô trong mỗi phép tính.” | Một phép tính dừng sau hữu hạn bước chỉ truy cập hữu hạn ô. |
| “Máy Turing chỉ làm việc với chữ `0` và `1`.” | Có thể dùng bảng chữ cái hữu hạn khác; thông tin có thể mã hóa về một bảng chữ cái cố định. |
| “Universal nghĩa là giải được mọi bài toán.” | Nó **mô phỏng được mọi máy Turing**, không giải được mọi bài toán quyết định. |
| “Turing-complete thì mọi chương trình đều kết thúc.” | Mô hình đủ mạnh để diễn đạt cả chương trình không dừng. |
| “Nếu công cụ timeout thì đã chứng minh chương trình lặp vô hạn.” | Chỉ biết **chưa dừng trong ngân sách** đã cấp. |
| “Có thể chạy thử đủ lâu để quyết định bài toán dừng.” | Không tồn tại một mốc hữu hạn tổng quát đúng cho mọi cặp chương trình–đầu vào. |
| “Luận đề Church–Turing là một định lý toán học đã chứng minh đầy đủ.” | Luận đề kết nối khái niệm trực giác với mô hình hình thức; sự tương đương giữa mô hình hình thức có thể chứng minh. |
| “Tương đương khả năng tính được nghĩa là nhanh như nhau.” | Các mô hình có thể khác rất nhiều về **số bước và chi phí**. |
| “Thêm băng hoặc cho chọn ngẫu nhiên tạo khả năng quyết định mọi tập.” | Những biến thể chuẩn không vượt lớp bài toán quyết định được theo nghĩa Turing. |
| “Không quyết định được nghĩa là mọi trường hợp cụ thể đều bó tay.” | Có thể giải nhiều trường hợp riêng, lớp đầu vào hạn chế hoặc chứng minh kết thúc khi có giả định phù hợp. |
| “Cứ là mô hình lý thuyết thì không liên quan phần mềm.” | Mô hình giúp nhận ra giới hạn của kiểm tra tự động, ý nghĩa của trình thông dịch và cách đánh giá tài nguyên. |

## 16. Bài tập thực hành với lời giải định hướng

### Bài 1. Tự chạy bảng quy tắc unary

**Đề:** Với máy ở mục 4, hãy ghi trạng thái và vị trí đầu đọc/ghi cho ba đầu vào:

- Chuỗi rỗng \(\varepsilon\).
- Chuỗi `11`.
- Chuỗi `11111`.

**Gợi ý đáp án:** máy đọc lần lượt n ký hiệu `1`, gặp ô trống và ghi thêm một ký hiệu `1`. Kết quả tương ứng là `1`, `111`, `111111`; số bước chuyển lần lượt là 1, 3 và 6. Hãy giải thích vì sao **đầu vào rỗng là số 0 trong unary**, không phải dữ liệu lỗi.

### Bài 2. Mở rộng bảng chuyển cho bài toán chẵn/lẻ

**Đề:** Đặt `even` và `odd` là hai trạng thái điều khiển. Hãy viết đầy đủ \(\delta\) cho các ký hiệu `0`, `1`, \(\square\), sao cho máy chấp nhận chuỗi có số lượng `1` chẵn.

**Gợi ý đáp án:** đọc `0` giữ trạng thái; đọc `1` đổi `even` ↔ `odd`; đọc ô trống thì `even` chuyển `accept`, `odd` chuyển `reject`. Mọi phép chuyển đọc ký hiệu đầu vào có thể ghi lại chính ký hiệu ấy và dịch sang phải. Bất biến: trạng thái phản ánh tính chẵn/lẻ của số `1` trong tiền tố đã đọc.

**Câu hỏi sâu hơn:** tại sao máy này không cần ghi băng? Nó chỉ cần nhớ tính chẵn/lẻ, nên **ôtômát hữu hạn** đủ mạnh cho yêu cầu.

### Bài 3. Chỉ ra lỗi của một máy tính \(\{0^n1^n2^n\}\)

**Đề:** Một học viên dùng thuật toán “mỗi lần đánh dấu một `0`, một `1`, một `2`”, nhưng **không kiểm tra thứ tự các nhóm**. Hãy đưa phản ví dụ.

**Gợi ý:** một chuỗi có cùng số lượng `0`, `1`, `2` nhưng **không** có dạng `0*1*2*`, ví dụ `021` hoặc `010212`, không thuộc ngôn ngữ. Nếu thuật toán chỉ so số lượng, nó có thể chấp nhận sai. Tính đúng cần cả **cân bằng số lượng** và **đúng thứ tự**.

### Bài 4. Tập trạng thái và băng có vai trò gì?

**Đề:** Vì sao một máy có hữu hạn trạng thái vẫn có thể xử lý đầu vào dài tùy ý? Nó có thể đếm n ký hiệu mà không có n trạng thái không?

**Gợi ý:** thông tin có thể được **ghi lại trên băng** dưới dạng dấu và ký hiệu, sau đó truy cập bằng nhiều bước. Bộ điều khiển giữ chiến lược hữu hạn; băng lưu dữ liệu có thể mở rộng theo đầu vào. Không được nhầm “máy có số trạng thái hữu hạn” với “toàn bộ cấu hình của máy là hữu hạn”.

### Bài 5. Máy Turing phổ quát làm gì với chương trình không dừng?

**Đề:** Một máy M có đầu vào w và không bao giờ vào trạng thái dừng. Máy phổ quát U mô phỏng M trên w cần trả về gì?

**Gợi ý:** U **tiếp tục mô phỏng**; nó không bắt buộc phải có lời đáp “không dừng” sau hữu hạn bước. Nếu áp dụng timeout trong trình mô phỏng máy thật, trả về **hết ngân sách** chứ không phải kết luận toán học.

### Bài 6. Nhận biết được có giống quyết định được?

**Đề:** Giải thích tại sao tập HALT nhận biết được nhưng không quyết định được.

**Gợi ý:** có thể mô phỏng M(w); nếu M dừng thì sẽ phát hiện sau hữu hạn bước. Nhưng với trường hợp M chạy mãi, việc chờ mô phỏng không thể đưa ra câu trả lời âm sau một thời gian hữu hạn được bảo đảm. Chứng minh đường chéo hóa ở mục 11 bác bỏ mọi bộ quyết định tổng quát được giả sử.

### Bài 7. Tại sao biểu diễn đầu vào quan trọng khi phân tích chi phí?

**Đề:** So sánh việc đọc số N dưới dạng unary và nhị phân; lấy N = 1024.

**Gợi ý:** unary cần 1024 ký hiệu `1`; nhị phân của 1024 là `10000000000`, dài 11 bit. Một thuật toán quét toàn bộ đầu vào có độ phức tạp tuyến tính theo **độ dài biểu diễn**, nhưng lượng dữ liệu phải quét khác nhau. Khi phát biểu Big-O, cần nêu n là **độ dài đầu vào trong mô hình đã chọn**.

### Bài 8. Thiết kế bộ mô phỏng an toàn hơn

**Đề:** Từ bộ mô phỏng mục 7, đề xuất cách xử lý:

1. Trạng thái hoặc ký hiệu không thuộc bảng chữ cái đã khai báo.
2. Quy tắc chuyển bị thiếu.
3. Máy chạy vượt quá `limit` bước.
4. Chương trình dùng nhiều ô băng hơn giới hạn bộ nhớ của máy thật.

**Gợi ý:** xác minh định nghĩa máy trước khi mô phỏng; dùng lỗi đầu vào/định dạng cho quy tắc thiếu; phân biệt trạng thái `accept`, `reject`, `timeout`, `resource_limit`; công bố giới hạn tài nguyên và không diễn dịch timeout thành chứng minh không dừng.

### Bài 9. Lý giải thuật ngữ Turing-complete

**Đề:** Một ngôn ngữ cấu hình chỉ cho phép khai báo các trường tĩnh và không có cơ chế lặp/đệ quy hay lưu trữ làm việc tùy ý. Ngôn ngữ này có bắt buộc Turing-complete để hữu ích không?

**Gợi ý:** không. Hạn chế khả năng biểu đạt có thể giúp dễ kiểm tra, dễ đảm bảo kết thúc và dễ tối ưu. Muốn kết luận một hệ **không** Turing-complete phải phân tích chính xác ngữ nghĩa; việc “không thấy từ khóa `while`” không tự chứng minh không có cách mã hóa phép lặp bằng cơ chế khác.

## 17. Câu hỏi tự kiểm tra và đáp án ngắn

**1. Một máy Turing có thể có vô hạn trạng thái không?**  
Theo định nghĩa chuẩn đang dùng, **không**: tập trạng thái Q hữu hạn. Chính **băng** cho khả năng lưu dữ liệu làm việc không bị chặn sẵn.

**2. Nếu máy đi vào `q_reject`, có nghĩa nó đã chạy mãi không?**  
Không. `q_reject` là trạng thái **dừng** với câu trả lời âm; chạy mãi nghĩa là **không bao giờ** đạt trạng thái dừng.

**3. Trạng thái có đủ xác định cấu hình không?**  
Không. Còn cần nội dung băng và vị trí đầu đọc/ghi.

**4. Máy Turing phổ quát nhận dữ liệu gì?**  
Một **mã mô tả máy M** và **đầu vào w** dành cho M; sau đó U mô phỏng M(w).

**5. Tại sao máy U không quyết định được bài toán dừng?**  
U có thể mô phỏng, nhưng không thể luôn xác định sau hữu hạn bước rằng một phép tính đang chạy sẽ không bao giờ dừng; giả định có bộ quyết định hoàn hảo dẫn tới mâu thuẫn đường chéo hóa.

**6. Có thể chứng minh một chương trình cụ thể luôn dừng không?**  
Có, với lập luận và giả định thích hợp (ví dụ biến đếm giảm hữu hạn). Bất khả quyết chỉ bác bỏ **thuật toán tổng quát** đúng cho mọi chương trình và đầu vào.

**7. Luận đề Church–Turing có nói rằng mọi bài toán thực tế đều chạy nhanh không?**  
Không. Luận đề bàn về **khả năng tính được theo phương pháp cơ học**, không bảo đảm thời gian hay bộ nhớ khả thi.

**8. DFA và máy Turing khác biệt quan trọng nhất ở đâu?**  
DFA chỉ có trạng thái hữu hạn; máy Turing có băng đọc/ghi không bị chặn sẵn, nên có thể lưu trạng thái làm việc phát triển theo đầu vào.

**9. Máy nhiều băng có tính được những hàm mà máy một băng không thể tính không?**  
Trong mô hình chuẩn với hữu hạn băng, **không**. Chúng tương đương về tính được, nhưng có thể khác chi phí thời gian mô phỏng.

**10. Timeout của một dịch vụ chạy mã nguồn chứng minh điều gì?**  
Chỉ chứng minh rằng chương trình chưa kết thúc **trong ngân sách thời gian/tài nguyên đã cấp**; không chứng minh chương trình không bao giờ dừng.

## 18. Kết luận: ý nghĩa của một mô hình tính toán tổng quát

Máy Turing cho thấy **một cơ chế có quy tắc hữu hạn**, sử dụng bộ nhớ làm việc có khả năng mở rộng theo mô hình lý tưởng, có thể biểu diễn những phép tính phức tạp. **Máy Turing phổ quát** bổ sung bước quan trọng: **mô tả chương trình cũng là dữ liệu**, để một bộ máy chung mô phỏng nhiều chương trình khác nhau. Đó là nền tảng khái niệm của tính toán lập trình được và là cách suy nghĩ hữu ích khi tìm hiểu trình thông dịch, máy ảo và kiến trúc máy tính.

Mô hình cũng giúp xác định **giới hạn**. Có bài toán quyết định được, có bài toán nhận biết được nhưng không quyết định được, và có những chương trình không dừng. Bài toán dừng cho thấy không thể có bộ phân tích tổng quát luôn dừng và luôn dự đoán chính xác hành vi kết thúc của mọi chương trình. Giới hạn về **tính được** khác với những khó khăn về **độ phức tạp**, và cả hai lại khác với giới hạn **CPU, RAM, mạng, lưu trữ** của phần mềm thực tế.

Khi học thuật toán, cấu trúc dữ liệu hoặc xây hệ thống, hãy hỏi theo thứ tự: **bài toán được đặc tả ra sao**, **có thuật toán tổng quát đáp ứng hay không**, **thuật toán cần bao nhiêu thời gian/bộ nhớ theo mô hình nào**, và **điều gì xảy ra khi chạy trên môi trường hữu hạn, có lỗi và có đồng thời**. Tư duy ấy kết nối máy Turing với toàn bộ nền tảng khoa học máy tính, từ logic và biểu diễn thông tin đến chương trình thực thi, hệ điều hành, mạng và cơ sở dữ liệu.
