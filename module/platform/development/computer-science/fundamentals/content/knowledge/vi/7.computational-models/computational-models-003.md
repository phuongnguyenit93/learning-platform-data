# Máy trạng thái hữu hạn và những giới hạn về bộ nhớ

Một hệ thống đăng nhập có thể chuyển qua các trạng thái **chưa xác thực → đã xác thực → hết phiên**. Một bộ đọc dữ liệu có thể lần lượt nhận các ký tự rồi quyết định chuỗi có đúng định dạng hay không. Một giao thức mạng cần biết thông điệp nào được phép đến tiếp theo. Những bài toán này có thể được mô hình hóa bằng **máy trạng thái hữu hạn** (*finite-state machine*, FSM): hệ thống có một số hữu hạn trạng thái và thay đổi trạng thái khi nhận sự kiện hoặc ký hiệu.

Điều thú vị nằm ở giới hạn của mô hình. FSM có thể đọc một chuỗi rất dài mà chỉ cần nhớ **một trạng thái trong tập cố định**, nhưng không thể ghi nhớ chính xác một lượng thông tin tăng mãi theo độ dài đầu vào. Tại sao việc kiểm tra “số bit 1 là chẵn” làm được với hai trạng thái, trong khi kiểm tra “số ký tự 0 bằng số ký tự 1 theo đúng thứ tự” lại không thể làm với số trạng thái cố định? Câu trả lời kết nối **logic, thuật toán, ngôn ngữ hình thức, cấu trúc dữ liệu, độ phức tạp và tổ chức bộ nhớ**.

## 1. Tư duy trạng thái: giữ lại đúng thông tin cần thiết

Giả sử chương trình đọc lần lượt từng ký tự của một chuỗi nhị phân và cần trả lời:

> Tổng số lần xuất hiện ký tự `1` là **chẵn** hay **lẻ**?

Ta không nhất thiết phải nhớ từng ký tự đã đọc hoặc đếm chính xác số lượng `1`. Chỉ cần biết **tính chẵn lẻ** của số lượng đó:

- Trạng thái `EVEN`: đã thấy số lượng `1` chẵn.
- Trạng thái `ODD`: đã thấy số lượng `1` lẻ.

Gặp `0` không làm thay đổi trạng thái. Gặp `1` sẽ đổi từ `EVEN` sang `ODD` hoặc ngược lại. Khởi đầu ở `EVEN` vì chưa thấy ký tự `1` nào, tức số lượng bằng 0 (là số chẵn).

~~~text
                  đọc 1
              +------------+
              v            |
         [EVEN]          [ODD]
           ^  |            ^ |
           |  +------------+ |
           |       đọc 1     |
           +-----------------+

Đọc 0: ở nguyên trạng thái hiện tại.
Trạng thái đầu: EVEN.
Chấp nhận chuỗi: khi kết thúc ở EVEN.
~~~

Đây là ví dụ cho một nguyên tắc mạnh: **trạng thái không cần lưu lịch sử đầy đủ; nó chỉ cần giữ thông tin từ quá khứ có thể ảnh hưởng đến quyết định trong tương lai**.

### 1.1. Trạng thái khác dữ liệu đầu vào và hành động

Khi mô hình hóa hệ thống, nên tách:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Trạng thái** | Tóm tắt thông tin liên quan từ những sự kiện trước đó | `EVEN` hoặc `ODD`. |
| **Đầu vào/sự kiện** | Tác nhân có thể làm trạng thái thay đổi | Ký tự `0`, `1`; sự kiện “đăng nhập thành công”. |
| **Hàm chuyển** | Quy tắc xác định trạng thái tiếp theo | Khi ở `EVEN` và đọc `1`, chuyển sang `ODD`. |
| **Trạng thái đầu** | Điểm bắt đầu khi chưa xử lý đầu vào | `EVEN`. |
| **Điều kiện chấp nhận/đầu ra** | Cách diễn giải kết quả | Chấp nhận nếu số lượng `1` chẵn. |

Một hình vẽ có các hộp và mũi tên là cách biểu diễn thuận tiện. Nội dung toán học nằm ở **tập trạng thái, tập đầu vào và quy tắc chuyển**.

### 1.2. “Hữu hạn” là hữu hạn điều gì?

Từ *hữu hạn* nói về **số trạng thái của máy được định nghĩa trước**, không có nghĩa chuỗi đầu vào phải ngắn hoặc số bước xử lý phải bị giới hạn bởi một hằng số. Một DFA hai trạng thái có thể đọc 10, 1.000 hoặc một triệu ký tự; sau mỗi ký tự nó vẫn ở một trong hai trạng thái.

Vì vậy, cần phân biệt:

- **Độ dài đầu vào** \(n\): có thể tăng không giới hạn trong mô hình lý thuyết.
- **Số trạng thái** \(|Q|\): là hằng số được ấn định khi thiết kế một máy cụ thể.
- **Bộ nhớ trạng thái hoạt động**: chỉ cần đủ để biểu diễn một trong \(|Q|\) trạng thái, không tăng theo \(n\).

Trong chương trình thật, bảng chuyển, bộ đệm đầu vào, bản ghi sự kiện hoặc kết quả xuất ra vẫn có thể cần bộ nhớ. Kết luận về bộ nhớ **hằng số** áp dụng cho **trạng thái điều khiển** của DFA khi xử lý đầu vào theo dòng, chứ không có nghĩa toàn bộ ứng dụng tuyệt đối chỉ dùng vài bit.

## 2. Mô hình hình thức: ôtômát hữu hạn xác định (DFA)

Một **ôtômát hữu hạn xác định** (*deterministic finite automaton*, DFA) được mô tả bằng bộ năm:

\[
M=(Q,\Sigma,\delta,q_0,F),
\]

trong đó:

- \(Q\) là **tập hữu hạn** các trạng thái.
- \(\Sigma\) là **bảng chữ cái đầu vào hữu hạn**; mỗi phần tử gọi là một ký hiệu.
- \(\delta:Q\times\Sigma\to Q\) là **hàm chuyển trạng thái**.
- \(q_0\in Q\) là **trạng thái bắt đầu**.
- \(F\subseteq Q\) là **tập trạng thái chấp nhận**.

Trong DFA chuẩn, \(\delta\) xác định **đúng một** trạng thái tiếp theo cho mỗi cặp (trạng thái, ký hiệu). Nếu sơ đồ vẽ chưa có cạnh tương ứng với một ký hiệu, có thể bổ sung **trạng thái bẫy** (*sink/dead state*) để hoàn chỉnh hàm chuyển.

### 2.1. Một chuỗi được xử lý như thế nào?

Với chuỗi \(w=a_1a_2\ldots a_n\), máy bắt đầu từ \(q_0\) và áp dụng lần lượt:

\[
q_1=\delta(q_0,a_1),\quad
q_2=\delta(q_1,a_2),\quad\ldots,\quad
q_n=\delta(q_{n-1},a_n).
\]

Chuỗi được **chấp nhận** nếu và chỉ nếu \(q_n\in F\). Với chuỗi rỗng \(\varepsilon\), máy không đọc ký hiệu nào; kết quả phụ thuộc việc \(q_0\in F\) hay không.

Hàm chuyển mở rộng lên cả chuỗi, ký hiệu \(\delta^*\), được định nghĩa:

\[
\delta^*(q,\varepsilon)=q,
\]

\[
\delta^*(q,wa)=\delta(\delta^*(q,w),a),
\]

với \(w\in\Sigma^*\), \(a\in\Sigma\). Khi đó ngôn ngữ mà máy nhận diện là:

\[
L(M)=\{w\in\Sigma^*\mid\delta^*(q_0,w)\in F\}.
\]

Ký hiệu \(\Sigma^*\) chỉ tập **mọi chuỗi hữu hạn** tạo từ bảng chữ cái \(\Sigma\), bao gồm chuỗi rỗng. Đây là cách liên kết máy trạng thái với một **ngôn ngữ hình thức**: tập các chuỗi thỏa một điều kiện rõ ràng.

### 2.2. DFA hai trạng thái kiểm tra tính chẵn lẻ

Ta chọn:

\[
Q=\{E,O\},\quad \Sigma=\{0,1\},\quad q_0=E,\quad F=\{E\}.
\]

Bảng chuyển:

| Trạng thái hiện tại | Đọc `0` | Đọc `1` | Có chấp nhận nếu kết thúc tại đây? |
| --- | --- | --- | --- |
| `E` (chẵn) | `E` | `O` | Có |
| `O` (lẻ) | `O` | `E` | Không |

Đọc chuỗi `10110`:

~~~text
Ban đầu      E  (0 ký tự 1)
đọc 1        O  (1 ký tự 1)
đọc 0        O  (1 ký tự 1)
đọc 1        E  (2 ký tự 1)
đọc 1        O  (3 ký tự 1)
đọc 0        O  (3 ký tự 1)

Kết thúc ở O => không chấp nhận.
~~~

Ngược lại, chuỗi `1010` có đúng hai ký tự `1` nên kết thúc ở `E`, được chấp nhận.

### 2.3. Cài đặt một DFA bằng Python

~~~python
TRANSITIONS = {
    "E": {"0": "E", "1": "O"},
    "O": {"0": "O", "1": "E"},
}


def has_even_ones(bits: str) -> bool:
    state = "E"
    for char in bits:
        if char not in ("0", "1"):
            raise ValueError("Đầu vào chỉ được chứa 0 hoặc 1")
        state = TRANSITIONS[state][char]
    return state == "E"


assert has_even_ones("") is True
assert has_even_ones("0") is True
assert has_even_ones("1") is False
assert has_even_ones("1010") is True
assert has_even_ones("10110") is False
~~~

Hàm chỉ giữ một biến `state` và đọc mỗi ký tự một lần. Với \(n\) ký tự, thời gian \(O(n)\) trong mô hình tra bảng chuyển \(O(1)\); bộ nhớ **phụ để theo dõi trạng thái** là \(O(1)\). Bảng chuyển có kích thước cố định với máy này. Nếu tính cả việc lưu chuỗi `bits` đã có sẵn, tổng bộ nhớ của chương trình phụ thuộc cách cung cấp đầu vào.

## 3. Chứng minh tính đúng: trạng thái phải có ý nghĩa chính xác

Đặt \(P(k)\) là phát biểu: *Sau khi đọc \(k\) ký tự đầu tiên, trạng thái của máy là `E` khi và chỉ khi số ký tự `1` đã gặp là chẵn; còn là `O` khi và chỉ khi số đó là lẻ.*

Ta chứng minh \(P(k)\) với mọi \(k\ge0\) bằng **quy nạp toán học**.

**Bước cơ sở:** \(k=0\). Chưa đọc ký tự nào nên số lần gặp `1` là 0, một số chẵn. Máy bắt đầu ở `E`. Do đó \(P(0)\) đúng.

**Bước quy nạp:** giả sử \(P(k)\) đúng. Ký tự tiếp theo có hai khả năng:

- Nếu là `0`, số ký tự `1` không đổi, máy giữ nguyên trạng thái. Tính chẵn lẻ được bảo toàn.
- Nếu là `1`, số ký tự `1` tăng một, tính chẵn lẻ đổi. Máy chuyển `E↔O` đúng theo sự thay đổi đó.

Trong cả hai trường hợp, \(P(k+1)\) đúng. Vì thế \(P(k)\) đúng cho mọi tiền tố của chuỗi. Khi kết thúc, máy ở `E` đúng khi số ký tự `1` là chẵn; tập trạng thái chấp nhận `F={E}` thực hiện đúng đặc tả.

Chứng minh này minh họa cách liên hệ **ngữ nghĩa của trạng thái** với **bất biến vòng lặp**. Việc chọn tên `EVEN` và `ODD` tự nó chưa chứng minh điều gì; cần chứng minh rằng các chuyển trạng thái giữ đúng ý nghĩa ấy.

## 4. Thiết kế máy nhận diện một mẫu: “chuỗi có chứa 101”

Trong một bộ đọc dòng dữ liệu, đôi khi ta chỉ quan tâm **đã gặp một mẫu con hay chưa**. Ví dụ: kiểm tra trong chuỗi nhị phân có xuất hiện đoạn `101` ở bất kỳ vị trí nào.

Ta có thể xây DFA bốn trạng thái:

- `S0`: chưa tìm thấy `101` và phần đuôi đã đọc không khớp tiền tố nào khác rỗng của `101`.
- `S1`: chưa tìm thấy, phần đuôi dài nhất khớp tiền tố là `1`.
- `S2`: chưa tìm thấy, phần đuôi dài nhất khớp tiền tố là `10`.
- `FOUND`: đã tìm thấy `101`; trạng thái chấp nhận, đọc thêm gì vẫn giữ nguyên.

Bảng chuyển:

| Trạng thái | Đọc `0` | Đọc `1` | Chấp nhận? |
| --- | --- | --- | --- |
| `S0` | `S0` | `S1` | Không |
| `S1` | `S2` | `S1` | Không |
| `S2` | `S0` | `FOUND` | Không |
| `FOUND` | `FOUND` | `FOUND` | Có |

Tại sao từ `S1` gặp thêm `1` vẫn ở `S1`? Vì chuỗi vừa đọc kết thúc bằng `11`, mà **hậu tố dài nhất** đồng thời là tiền tố của mẫu `101` chỉ còn `1`. Bảng chuyển phải ghi nhớ đúng **khả năng khớp trong tương lai**, kể cả khi mẫu có các tiền tố/hậu tố chồng lên nhau.

~~~python
CONTAINS_101 = {
    "S0": {"0": "S0", "1": "S1"},
    "S1": {"0": "S2", "1": "S1"},
    "S2": {"0": "S0", "1": "FOUND"},
    "FOUND": {"0": "FOUND", "1": "FOUND"},
}


def contains_101(bits: str) -> bool:
    state = "S0"
    for char in bits:
        if char not in ("0", "1"):
            raise ValueError("Chuỗi chỉ được gồm bit 0 và 1")
        state = CONTAINS_101[state][char]
    return state == "FOUND"


assert contains_101("101") is True
assert contains_101("11011") is True
assert contains_101("1010") is True
assert contains_101("111000") is False
assert contains_101("") is False
~~~

Số trạng thái phụ thuộc vào **mẫu cần nhận diện**, nhưng khi mẫu đã được cố định thì máy vẫn chỉ dùng lượng bộ nhớ trạng thái cố định khi đọc đầu vào dài tùy ý.

### 4.1. Thực hành chọn trạng thái từ một câu hỏi

Thay vì lập tức liệt kê mọi ký tự đã thấy, hãy tự hỏi:

> “Hai lịch sử đầu vào có thể được gộp thành một trạng thái khi nào?”

Chúng có thể dùng chung trạng thái nếu **mọi phần tiếp theo có thể đọc** đều dẫn đến cùng kết quả chấp nhận hoặc từ chối. Với tìm mẫu `101`, ta không cần biết toàn bộ lịch sử; chỉ cần phần đuôi có khả năng tiếp tục khớp mẫu và cờ “đã tìm thấy”.

Ý tưởng này cũng là nền tảng để **tối thiểu hóa DFA**: gộp những trạng thái không thể phân biệt qua bất kỳ chuỗi ký hiệu bổ sung nào.

## 5. Máy trạng thái trong giao thức và luồng công việc

Ngoài việc nhận diện chuỗi, máy trạng thái còn là công cụ thiết kế **giao thức**, **UI** và **logic ứng dụng**. Xét một phiên đăng nhập đơn giản:

~~~text
LOGGED_OUT --login_success--> LOGGED_IN
LOGGED_OUT --login_failure--> LOGGED_OUT
LOGGED_IN  --logout---------> LOGGED_OUT
LOGGED_IN  --session_expired-> LOGGED_OUT
~~~

Trạng thái hiện tại quyết định sự kiện nào được chấp nhận và tác vụ nào được phép thực hiện. Ví dụ, yêu cầu `view_private_content` ở `LOGGED_OUT` phải bị từ chối theo quy tắc phân quyền, còn ở `LOGGED_IN` có thể được xem xét tiếp theo quyền thực tế.

### 5.1. Bảng chuyển giúp kiểm tra tính đầy đủ

| Trạng thái | Sự kiện | Trạng thái tiếp theo | Hành vi minh họa |
| --- | --- | --- | --- |
| Chưa đăng nhập | Đăng nhập thành công | Đã đăng nhập | Thiết lập phiên theo chính sách. |
| Chưa đăng nhập | Đăng nhập thất bại | Chưa đăng nhập | Báo lỗi phù hợp, không cấp quyền. |
| Đã đăng nhập | Đăng xuất | Chưa đăng nhập | Vô hiệu hóa phiên. |
| Đã đăng nhập | Phiên hết hạn | Chưa đăng nhập | Yêu cầu xác thực lại. |
| Chưa đăng nhập | Truy cập nội dung riêng | Chưa đăng nhập | Từ chối truy cập. |

Trong ứng dụng thật, xác thực và phân quyền cần được **kiểm tra phía máy chủ** dựa trên thông tin đáng tin cậy. Một biến trạng thái UI ở trình duyệt chỉ hỗ trợ hiển thị, không đủ để chứng minh người dùng thật sự được phép truy cập.

### 5.2. DFA nhận ngôn ngữ và FSM tạo hành động không giống hệt nhau

DFA tiêu chuẩn đọc một chuỗi, rồi quyết định **chấp nhận/từ chối**. Các mô hình FSM dùng trong phần mềm có thể gắn **hành động và đầu ra** vào trạng thái hoặc chuyển trạng thái:

- **Máy Moore:** đầu ra gắn với trạng thái hiện tại.
- **Máy Mealy:** đầu ra gắn với cặp (trạng thái hiện tại, đầu vào).

Ví dụ, trạng thái `LOGGED_OUT` có thể hiển thị nút “Đăng nhập” (đầu ra kiểu Moore), trong khi sự kiện `login_failure` sinh thông báo lỗi ngay khi chuyển trạng thái (đầu ra kiểu Mealy).

Không nên mặc định rằng các biến thể này có đúng cùng một bộ quy tắc như DFA nhận diện ngôn ngữ; chúng cùng sử dụng **trạng thái hữu hạn**, nhưng mục đích đầu ra và cách mô hình hóa khác nhau.

### 5.3. Sự kiện thời gian và dữ liệu nằm ngoài mô hình DFA cơ bản

Sự kiện `session_expired` có thể được cung cấp từ **bộ hẹn giờ** hoặc hệ thống quản lý phiên. Một DFA chỉ thấy sự kiện đã được chuyển thành ký hiệu đầu vào; nó **không tự đo thời gian thực liên tục**. Mô hình giao thức có đồng hồ chính xác có thể cần **timed automata** hoặc thành phần thời gian bên ngoài.

Tương tự, `LOGGED_IN` không thể tự ghi nhớ mọi mã người dùng, token, lịch sử đăng nhập và cấu hình quyền. Những dữ liệu đó nằm trong **bộ nhớ hoặc kho lưu trữ khác**. FSM mô tả **pha điều khiển**, còn trạng thái thực tế của ứng dụng có thể lớn hơn rất nhiều.

## 6. Máy hữu hạn không xác định (NFA) và quan hệ với DFA

Một **ôtômát hữu hạn không xác định** (*nondeterministic finite automaton*, NFA) cho phép tại một trạng thái và một ký hiệu có **nhiều** trạng thái tiếp theo hoặc **không có** trạng thái nào. Trong phiên bản có chuyển rỗng \(\varepsilon\), máy còn có thể chuyển trạng thái mà không tiêu thụ ký hiệu đầu vào.

Với NFA không có chuyển rỗng, hàm chuyển thường có dạng:

\[
\delta:Q\times\Sigma\to\mathcal P(Q),
\]

trong đó \(\mathcal P(Q)\) là tập tất cả tập con của \(Q\).

Một chuỗi được NFA chấp nhận nếu **tồn tại ít nhất một đường chạy hợp lệ** từ trạng thái đầu đến trạng thái chấp nhận sau khi đọc hết chuỗi. “Không xác định” ở đây là **mô hình toán học cho nhiều khả năng**, không mặc nhiên nói rằng máy tính thực tế sẽ chọn ngẫu nhiên một nhánh rồi hy vọng đúng.

### 6.1. Ví dụ NFA nhận chuỗi kết thúc bằng 01

Chọn \(\Sigma=\{0,1\}\), ba trạng thái `q0`, `q1`, `q2`:

| Trạng thái | Đọc `0` | Đọc `1` |
| --- | --- | --- |
| `q0` | {`q0`, `q1`} | {`q0`} |
| `q1` | ∅ | {`q2`} |
| `q2` | ∅ | ∅ |

Trạng thái đầu là `q0`, trạng thái chấp nhận là `q2`. Khi ở `q0` và gặp `0`, NFA có thể **tiếp tục chờ** hoặc **đoán rằng `0` này mở đầu cho hai ký tự cuối `01`**. Nếu ký tự tiếp theo là `1` và chuỗi kết thúc, đường qua `q1→q2` chấp nhận.

Ví dụ: `1101` được chấp nhận; `1010` bị từ chối. Chỉ có đường chạy hoàn thành đúng khi **tất cả đầu vào đã được tiêu thụ** mới được tính là chấp nhận.

### 6.2. NFA có “mạnh hơn” DFA không?

Về **những tập chuỗi có thể nhận diện**, NFA và DFA **có cùng khả năng biểu đạt**: cả hai nhận diện đúng **các ngôn ngữ chính quy** (*regular languages*).

Một NFA với \(m\) trạng thái có thể chuyển thành DFA bằng cách coi **mỗi tập trạng thái NFA đang có thể hoạt động** là một trạng thái của DFA. Cách này gọi là **xây dựng tập con** (*subset construction*).

Số tập con tiềm năng có thể lên đến \(2^m\), nên DFA tương đương có thể cần số trạng thái lớn hơn rất nhiều. Điều này tạo ra đánh đổi giữa **biểu diễn ngắn gọn của máy** và **quy mô bảng trạng thái khi triển khai**.

## 7. Ngôn ngữ chính quy và biểu thức chính quy

Những tập chuỗi được DFA/NFA nhận diện gọi là **ngôn ngữ chính quy**. Chúng cũng có thể được mô tả bằng **biểu thức chính quy theo nghĩa hình thức** (*formal regular expressions*) sử dụng các phép cơ bản:

- **Hợp:** chuỗi thuộc một trong hai ngôn ngữ.
- **Nối:** ghép một chuỗi của ngôn ngữ thứ nhất với một chuỗi của ngôn ngữ thứ hai.
- **Lặp Kleene:** lặp một chuỗi của ngôn ngữ từ 0 lần trở lên.

Ví dụ trên bảng chữ cái \(\{0,1\}\):

| Mục tiêu | Một biểu thức mô tả | Có thể tạo DFA? |
| --- | --- | --- |
| Mọi chuỗi nhị phân | `(0|1)*` | Có |
| Chuỗi kết thúc bằng `01` | `(0|1)*01` | Có |
| Chuỗi chứa `101` | `(0|1)*101(0|1)*` | Có |
| Chuỗi có số lượng `1` chẵn | Có biểu thức chính quy, hoặc dùng DFA hai trạng thái rõ hơn | Có |

**Lưu ý về công cụ thực tế:** thư viện “regex” trong các ngôn ngữ lập trình có thể bổ sung tính năng vượt quá biểu thức chính quy cổ điển. Ví dụ, **backreference** trong một số công cụ cho phép yêu cầu một đoạn văn bản lặp lại y hệt đoạn đã bắt trước đó, vượt quá khả năng của DFA đối với độ dài tùy ý. Vì vậy, không thể từ việc “công cụ regex làm được” mà kết luận một DFA thuần túy cũng làm được.

### 7.1. Khi nào máy trạng thái là lựa chọn tốt?

FSM đặc biệt phù hợp khi điều kiện cần kiểm tra chỉ phụ thuộc vào **một số hữu hạn kiểu lịch sử**, như:

- Phát hiện một mẫu ký tự cố định hoặc nhóm từ khóa.
- Kiểm tra ký tự đầu, ký tự cuối, trạng thái escape của một đoạn văn bản.
- Theo dõi số sự kiện theo **phần dư modulo** một số cố định.
- Kiểm tra trình tự thao tác của một giao thức có số pha cố định.
- Phân tích một số loại token của ngôn ngữ lập trình (*lexical analysis*).

Khả năng nhận diện **token** không có nghĩa toàn bộ cú pháp của mọi ngôn ngữ lập trình đều chính quy. Cấu trúc dấu ngoặc lồng nhau tùy ý thường cần mô hình có bộ nhớ dạng ngăn xếp.

## 8. Bộ nhớ hữu hạn: giới hạn có thể định lượng

Nếu DFA có \(|Q|=S\) trạng thái, việc mã hóa một trạng thái cần ít nhất:

\[
b=\lceil\log_2 S\rceil
\]

bit để phân biệt các trạng thái (với \(S\ge1\)). Chẳng hạn, máy hai trạng thái cần 1 bit về mặt thông tin; máy có 8 trạng thái cần 3 bit. Đây là **số bit lý thuyết tối thiểu để mã hóa danh tính trạng thái**, không phải tổng RAM một chương trình dùng để chạy máy.

Vì \(S\) cố định khi thiết kế máy, lượng thông tin mà máy lưu về **lịch sử đầu vào** luôn bị chặn bởi một hằng số. Dù đã đọc một hay một triệu ký tự, máy chỉ có thể phân biệt tối đa \(S\) “kiểu quá khứ”.

### 8.1. Đếm phần dư: làm được bằng bộ nhớ hữu hạn

Muốn biết số ký tự `1` đã đọc có chia hết cho 3 hay không, ta dùng ba trạng thái:

\[
Q=\{R_0,R_1,R_2\},
\]

trong đó \(R_r\) nghĩa là số lượng `1` có phần dư \(r\) khi chia 3.

- Đọc `0`: giữ nguyên \(R_r\).
- Đọc `1`: chuyển \(R_r\to R_{(r+1)\bmod3}\).
- Chấp nhận nếu kết thúc ở \(R_0\).

Không cần biết số lượng `1` thực sự là 3, 300 hay 3.000.003: nếu yêu cầu chỉ là **chia hết cho 3**, cả ba trường hợp tương đương về thông tin cần giữ.

Tổng quát, muốn theo dõi số lượng theo phần dư modulo \(m\), máy có thể dùng \(m\) trạng thái và cần khoảng \(\lceil\log_2m\rceil\) bit trạng thái. Nhưng nếu \(m\) **không cố định** mà là một tham số đầu vào có thể tăng, thiết kế “một DFA cố định với \(m\) trạng thái” không còn là một máy duy nhất độc lập với đầu vào.

### 8.2. Đếm chính xác không giới hạn: không làm được bằng DFA cố định

Ngược lại, muốn biết chính xác **đã thấy bao nhiêu** ký tự `1` với số lượng không có giới hạn trên, một tập trạng thái cố định không thể phân biệt tất cả các số đếm \(0,1,2,\ldots\).

Khi chỉ kiểm tra **một ngưỡng cố định** như “đã thấy ít nhất 5 ký tự `1` chưa?”, có thể dùng các trạng thái tương ứng 0, 1, 2, 3, 4 và “5 trở lên”. Bài toán khác nhau ở chỗ ta **không cần nhớ thêm thông tin sau khi vượt ngưỡng**.

## 9. Một ngôn ngữ DFA không thể nhận diện: \(0^n1^n\)

Xét ngôn ngữ:

\[
L=\{0^n1^n\mid n\ge0\}.
\]

Nó gồm các chuỗi có **\(n\) ký tự `0` liên tiếp, sau đó đúng \(n\) ký tự `1`**, chẳng hạn chuỗi rỗng, `01`, `0011`, `000111`. Chuỗi `00111` và `0101` không thuộc ngôn ngữ.

Máy phải nhớ **chính xác số `0` đã thấy** để về sau kiểm tra số `1` có bằng nó hay không. Với \(n\) tùy ý lớn, số khả năng cần phân biệt tăng mãi.

### 9.1. Chứng minh bằng nguyên lý chuồng bồ câu

Giả sử tồn tại một DFA \(M\) có đúng \(S\) trạng thái nhận diện \(L\). Xét \(S+1\) tiền tố:

\[
\varepsilon,\ 0,\ 00,\ \ldots,\ 0^S.
\]

Vì có \(S+1\) tiền tố nhưng chỉ \(S\) trạng thái, phải tồn tại hai chỉ số \(i,j\) với \(0\le i<j\le S\) sao cho máy rơi vào **cùng một trạng thái** sau khi đọc \(0^i\) và \(0^j\):

\[
\delta^*(q_0,0^i)=\delta^*(q_0,0^j).
\]

Bây giờ nối **cùng một hậu tố** \(1^i\) vào cả hai tiền tố.

- \(0^i1^i\in L\), nên DFA phải **chấp nhận** chuỗi này.
- \(0^j1^i\notin L\), vì \(j>i\), nên DFA phải **từ chối** chuỗi này.

Nhưng hai tiền tố đã đưa máy đến **cùng trạng thái**; đọc cùng hậu tố \(1^i\) từ cùng trạng thái buộc máy đi qua các trạng thái tiếp theo giống hệt nhau và cho **cùng kết quả**. Đây là mâu thuẫn.

Vậy **không có DFA hữu hạn nào nhận diện đúng \(L\) với mọi \(n\ge0\)**.

Điểm then chốt là: hai lịch sử \(0^i\) và \(0^j\) **không thể gộp làm một trạng thái**, vì tồn tại một hậu tố phân biệt được chúng. Khi \(i\) chạy qua vô hạn giá trị, có vô hạn loại lịch sử cần phân biệt.

### 9.2. Điều gì sẽ thay đổi nếu có giới hạn?

Nếu đặc tả chỉ cho phép \(0\le n\le K\), với \(K\) cố định, ngôn ngữ tương ứng là **hữu hạn** và có thể được nhận diện bằng một DFA đủ nhiều trạng thái. Máy có thể đếm số `0` đến \(K\), sau đó đếm số `1` và kiểm tra khớp.

Do đó, kết luận “DFA không thể nhận diện \(0^n1^n\)” gắn với **độ dài không bị chặn trước**. Với một giới hạn kinh doanh hoặc kỹ thuật cố định, có thể tạo FSM, dù số trạng thái có thể trở nên lớn và bất tiện.

## 10. Cần thêm bộ nhớ kiểu gì để xử lý lồng nhau?

Một ví dụ khác là kiểm tra chuỗi dấu ngoặc đúng:

~~~text
()          hợp lệ
(())        hợp lệ
()()        hợp lệ
(()         không hợp lệ
())(        không hợp lệ
~~~

Với **một loại dấu ngoặc** và độ sâu không giới hạn, ta cần nhớ số dấu `(` chưa được đóng. Khi đọc `(`, tăng bộ đếm; khi đọc `)`, giảm, nhưng không được để bộ đếm âm; cuối chuỗi phải bằng 0. Vì độ sâu có thể lớn tùy ý, bộ đếm có thể cần số bit tăng theo độ sâu.

Với **nhiều loại ngoặc** như `()`, `[]`, `{}`, chỉ ghi nhớ số lượng là chưa đủ: phải biết **loại dấu mở gần nhất chưa được đóng**, rồi loại tiếp theo, v.v. Cấu trúc phù hợp là **ngăn xếp (stack)**.

### 10.1. Máy tự động đẩy xuống (PDA)

Một **pushdown automaton** (PDA) bổ sung **ngăn xếp** cho bộ điều khiển hữu hạn. PDA có thể:

- **Push:** đưa ký hiệu lên đỉnh stack.
- **Pop:** lấy ký hiệu ở đỉnh stack ra.
- Kiểm tra đỉnh stack để quyết định một bước chuyển.

Với \(0^n1^n\), một PDA có thể đẩy một dấu lên stack cho mỗi `0`, rồi lấy một dấu ra cho mỗi `1`, từ chối nếu gặp `0` sau khi đã sang pha `1` hoặc không còn dấu để lấy, và chấp nhận nếu hết đầu vào đồng thời stack trở lại vị trí đáy. Bộ nhớ stack tăng theo \(n\), vì vậy mô hình **không còn bị giới hạn ở một tập trạng thái điều khiển cố định đơn thuần**.

### 10.2. Ví dụ kiểm tra ngoặc bằng Python

~~~python
PAIRS = {")": "(", "]": "[", "}": "{"}
OPENERS = set(PAIRS.values())


def balanced_brackets(text: str) -> bool:
    stack = []
    for char in text:
        if char in OPENERS:
            stack.append(char)
        elif char in PAIRS:
            if not stack or stack[-1] != PAIRS[char]:
                return False
            stack.pop()
        else:
            raise ValueError("Chỉ chấp nhận ký tự ngoặc")
    return not stack


assert balanced_brackets("({[]})") is True
assert balanced_brackets("([)]") is False
assert balanced_brackets("(()") is False
assert balanced_brackets("") is True
~~~

Với \(n\) ký tự đầu vào, thuật toán duyệt một lần nên thời gian \(O(n)\); stack có thể giữ đến \(O(n)\) ký tự trong trường hợp xấu nhất. Nếu hệ thống giới hạn độ sâu ngoặc tối đa \(D\), có thể **kiểm tra và từ chối đầu vào vượt giới hạn**. Đó là một quyết định đặc tả và thiết kế bộ nhớ khác với bài toán lồng nhau không giới hạn.

### 10.3. Thang năng lực của một số mô hình

| Mô hình | Bộ nhớ trừu tượng | Ví dụ khả năng | Giới hạn nổi bật |
| --- | --- | --- | --- |
| DFA/NFA | Tập trạng thái hữu hạn | Tìm mẫu cố định, tính chẵn lẻ, giao thức pha cố định | Không nhớ được số đếm chính xác không bị chặn. |
| PDA | Trạng thái hữu hạn + stack có thể dài tùy ý | Ngoặc lồng nhau, các ngôn ngữ phi ngữ cảnh | Một stack không đủ nhận diện mọi ngôn ngữ có thể quyết định bằng thuật toán. |
| Máy Turing (mô hình lý thuyết) | Băng làm việc có thể mở rộng tùy ý | Mô hình hóa những thuật toán tính toán tổng quát | Không phải mọi bài toán đều quyết định được, dù có tài nguyên lý tưởng không giới hạn. |

Các máy trên là **mô hình toán học**, không phải khẳng định phần cứng thực sự có bộ nhớ vô hạn. Một máy tính thật chỉ có bộ nhớ hữu hạn tại một thời điểm, nhưng các mô hình mở rộng bộ nhớ hữu ích để phân tích khả năng của thuật toán **trên mọi kích thước đầu vào**.

## 11. Tối thiểu hóa trạng thái và hiện tượng bùng nổ số trạng thái

Một máy có ít trạng thái thường **dễ hiểu, dễ kiểm thử và tốn ít thông tin điều khiển** hơn. Tuy nhiên, quá ít trạng thái có thể khiến những lịch sử thực sự khác nhau bị gộp sai.

### 11.1. Khi nào hai trạng thái tương đương?

Trong một DFA, hai trạng thái \(p,q\) được coi là **không thể phân biệt đối với việc chấp nhận** nếu với **mọi** chuỗi hậu tố \(w\):

\[
\delta^*(p,w)\in F\iff\delta^*(q,w)\in F.
\]

Khi đó có thể gộp chúng mà không làm thay đổi ngôn ngữ được nhận diện. Nếu tồn tại **ít nhất một** hậu tố khiến một trạng thái chấp nhận và trạng thái còn lại từ chối, hai trạng thái **không được gộp**.

Điều kiện này là cốt lõi của lý thuyết tương đương trạng thái và **tối thiểu hóa DFA**. Nó cũng giải thích chứng minh ở phần 9: các tiền tố \(0^i\) có thể được phân biệt bởi những hậu tố phù hợp, nên không thể biểu diễn bằng hữu hạn trạng thái.

### 11.2. Khi kết hợp nhiều đặc tính độc lập

Giả sử một dịch vụ theo dõi:

- 4 giai đoạn xử lý yêu cầu;
- 3 trạng thái thanh toán;
- 2 trạng thái đã/ chưa gửi thông báo.

Nếu mô hình hóa **mọi tổ hợp**, có tới:

\[
4\times3\times2=24
\]

trạng thái kết hợp. Thêm một cờ 2 giá trị có thể tăng số tổ hợp tiềm năng lên 48. Không phải tất cả tổ hợp đều nhất thiết **có thể đạt được**, nhưng số tổ hợp nhanh chóng trở nên lớn.

Hiện tượng này gọi là **state explosion**. Nó xuất hiện khi phân tích giao thức, kiểm chứng mô hình và mô hình hóa hệ thống có nhiều thành phần đồng thời.

Các cách giảm độ phức tạp gồm:

- Loại các trạng thái không thể đạt tới và gộp trạng thái tương đương khi hợp lệ.
- Tách các khía cạnh độc lập thành các FSM nhỏ có giao tiếp rõ ràng.
- Chỉ lưu các sự kiện hoặc dữ liệu có ảnh hưởng đến quyết định ở cấp đang xét.
- Dùng mô hình trạng thái phân cấp hoặc mô hình có biến mở rộng khi phù hợp.

Một **extended state machine** có thể thêm biến dữ liệu như `retry_count`, `user_id` vào tập pha điều khiển. Nếu những biến đó có miền giá trị vô hạn trong mô hình toán học, **toàn bộ trạng thái hệ thống không còn là FSM hữu hạn thuần túy**. Việc đặt tên “state machine” trong code không làm mất giới hạn lý thuyết của DFA.

## 12. Bộ nhớ, thời gian và đánh đổi khi triển khai

### 12.1. Chi phí xử lý từng ký tự

Với một DFA cố định và bảng chuyển có thể truy cập trong thời gian hằng số:

\[
T(n)=O(n)
\]

khi đọc \(n\) ký tự. Máy thực hiện một phép chuyển cho mỗi ký tự; không có cơ chế “đọc cả chuỗi trong một bước”.

Độ phức tạp bộ nhớ **phụ theo độ dài chuỗi** là \(O(1)\) cho biến trạng thái. Tuy nhiên, bảng chuyển của một DFA với \(|Q|\) trạng thái và \(|\Sigma|\) ký hiệu có thể dùng khoảng \(O(|Q||\Sigma|)\) ô khi lưu dày, chưa tính cách biểu diễn con trỏ và tối ưu bộ nhớ.

Nếu cố định DFA, \(|Q|\) và \(|\Sigma|\) là hằng số theo \(n\). Nếu **mẫu tìm kiếm hoặc máy là một phần đầu vào của bài toán**, cần phân tích thêm độ lớn của chính mô hình thay vì mặc định nó là hằng số.

### 12.2. NFA và các chiến lược mô phỏng

NFA có thể được mô phỏng bằng cách giữ **tập các trạng thái hiện còn có thể đạt tới** sau mỗi ký hiệu. Điều này khác với DFA, vốn chỉ giữ một trạng thái. Vì số trạng thái NFA là hữu hạn, tập hiện hành cũng nằm trong một miền hữu hạn; vẫn không cần lưu lịch sử đầu vào vô hạn.

Chi phí mô phỏng phụ thuộc cách lưu tập trạng thái, số cạnh chuyển và cách xử lý \(\varepsilon\)-closure. Có thể chuyển NFA sang DFA trước khi chạy, nhưng đánh đổi là nguy cơ số trạng thái DFA tăng đến cấp số mũ trong kích thước NFA.

Trong thư viện regex thực tế, một số bộ máy dùng **quay lui (backtracking)** và có thể gặp thời gian chạy rất lớn với mẫu/đầu vào nhất định. Đó là đặc điểm **chiến lược triển khai**; không nên kết luận rằng mọi thuật toán nhận diện một ngôn ngữ chính quy đều phải chậm như vậy.

### 12.3. Khi nào bộ nhớ \(O(1)\) thật sự đủ?

Muốn đọc một dòng dữ liệu vô hạn về mặt lý thuyết và chỉ báo **chẵn/lẻ của số bit `1`**, FSM dùng bộ nhớ trạng thái cố định là đủ. Nhưng muốn:

- **Lưu toàn bộ đầu vào** để phát lại;
- **Xuất ra danh sách tất cả vị trí** đã thấy mẫu;
- **Đếm chính xác** số sự kiện lớn không giới hạn;
- **Kiểm tra mọi định danh đã từng xuất hiện** để không trùng;

thì bản thân yêu cầu có thể đòi hỏi bộ nhớ hoặc đầu ra tăng theo dữ liệu. Không nên gán nhãn \(O(1)\) cho toàn bộ ứng dụng chỉ vì một phần kiểm tra được biểu diễn bằng máy trạng thái hữu hạn.

## 13. Liên hệ với hệ điều hành, mạng và cơ sở dữ liệu

### 13.1. Giao thức mạng

Một kết nối có thể trải qua các pha như **chưa thiết lập**, **đang thiết lập**, **đã thiết lập**, **đang đóng**. Vẽ sơ đồ FSM giúp phát hiện:

- Thông điệp đến sai pha.
- Chuyển trạng thái thiếu quy tắc xử lý.
- Đường đi không có trạng thái kết thúc.
- Thao tác lặp khi mạng gửi lại thông điệp.

Tuy nhiên, giao thức thật còn có **số thứ tự gói**, bộ đệm, timer, bộ đếm thử lại, khóa phiên và nhiều giá trị dữ liệu. Chúng có thể được lưu bên ngoài trạng thái điều khiển. FSM hữu hạn mô tả **khung điều phối**; toàn bộ tiến trình mạng có thể cần thêm bộ nhớ tùy khối lượng dữ liệu.

### 13.2. Trạng thái phiên và quản lý nhiều kết nối

Một phiên có thể có chỉ vài trạng thái như `NEW`, `AUTHENTICATED`, `EXPIRED`. Nếu máy chủ có hàng chục nghìn phiên đồng thời, nó cần **lưu thông tin riêng cho từng phiên**. Số trạng thái **mỗi phiên** là cố định, nhưng tổng bộ nhớ có thể tăng theo **số phiên đang hoạt động**.

Đây là ví dụ điển hình cho việc một mô hình hữu hạn ở cấp **một đối tượng** không suy ra rằng hệ thống nhiều đối tượng có tổng bộ nhớ cố định.

### 13.3. Giao dịch cơ sở dữ liệu

Một giao dịch có thể được mô tả bằng các pha `ACTIVE`, `COMMITTED`, `ABORTED`. Mô hình này giúp ràng buộc những chuyển trạng thái được phép, chẳng hạn một giao dịch đã kết thúc không thể tiếp tục ghi dữ liệu theo cùng ngữ cảnh.

Nhưng FSM không tự giải quyết **đồng thời**: hai yêu cầu cùng đăng ký chỗ cuối của lớp vẫn có thể gây lỗi nếu chỉ dựa vào biến trạng thái ứng dụng. Để bảo vệ bất biến dữ liệu, cần giao dịch, ràng buộc duy nhất, cập nhật nguyên tử và cơ chế phối hợp phù hợp với cơ sở dữ liệu đã chọn.

### 13.4. Trình phân tích ngôn ngữ và dữ liệu

Phần **phân tích từ vựng** (*lexing*) thường thuận tiện với automata hữu hạn: nhận dạng token định danh, số, từ khóa hoặc một số mẫu chuỗi. Phần **phân tích cú pháp** (*parsing*) có cấu trúc lồng nhau như ngoặc, khối lệnh và biểu thức có thể cần **ngăn xếp** hoặc thuật toán dành cho ngữ pháp mạnh hơn.

Khi xử lý JSON hoặc mã nguồn có độ sâu lồng nhau không giới hạn, chỉ nhận diện các ký tự ngoặc bằng DFA là **chưa đủ** để kiểm tra mọi cặp ngoặc đúng thứ tự và mọi cấu trúc hợp lệ.

## 14. Kiểm thử một máy trạng thái

Đối với FSM thực tế, kiểm thử chỉ dựa vào vài luồng “thành công” là chưa đủ. Ta cần kiểm tra **trạng thái, sự kiện, chuyển trạng thái, dữ liệu biên và điều kiện lỗi**.

| Mục tiêu kiểm thử | Ví dụ |
| --- | --- |
| Trạng thái bắt đầu | Chuỗi rỗng có được chấp nhận theo đặc tả không? |
| Mỗi cặp trạng thái/ký hiệu | `E` + `1` phải sang `O`; `O` + `1` phải sang `E`. |
| Chuỗi ngắn và biên | `""`, `"0"`, `"1"`, `"01"`. |
| Chuỗi dài | Một triệu bit vẫn cho kết quả đúng mà bộ nhớ điều khiển không tăng theo độ dài. |
| Đầu vào ngoài bảng chữ cái | Ký tự `2` hoặc dấu cách được từ chối hoặc xử lý theo chính sách rõ ràng. |
| Sự kiện không hợp lệ ở một pha | Đăng xuất khi chưa đăng nhập được xử lý ra sao? |
| Trạng thái không thể đạt | Có trạng thái được vẽ ra nhưng không đường nào đi đến không? |
| Chuyển trạng thái cuối | Sau khi `FOUND` đã đạt, đọc thêm gì thì còn chấp nhận không? |

### 14.1. Kiểm thử thuộc tính thay vì chỉ liệt kê ví dụ

Với máy kiểm tra số `1` chẵn, một thuộc tính đúng là:

> Nếu thêm đúng một ký tự `1` vào cuối bất kỳ chuỗi nhị phân hợp lệ nào, kết quả chấp nhận phải đảo lại.

~~~python
for bits in ("", "0", "1", "101", "001100"):
    assert has_even_ones(bits + "1") != has_even_ones(bits)
    assert has_even_ones(bits + "0") == has_even_ones(bits)
~~~

Đây là **kiểm thử thuộc tính** trên vài mẫu đại diện; chứng minh quy nạp ở phần 3 giải thích vì sao thuộc tính đúng cho **mọi** chuỗi hợp lệ. Kiểm thử thực nghiệm vẫn hữu ích để phát hiện lỗi cài đặt bảng chuyển, nhưng không thay thế chứng minh toán học về mô hình.

### 14.2. Xác minh mô hình khác kiểm thử sản phẩm

Trong một hệ thống đăng nhập thực, bảng chuyển có thể đúng nhưng sản phẩm vẫn sai nếu token bị giả mạo, đồng hồ hết hạn có lỗi hoặc quyền truy cập không được kiểm tra phía máy chủ. Cần phân biệt:

- **Mô hình FSM có đúng với đặc tả?**
- **Mã chương trình có thực hiện đúng mô hình?**
- **Toàn bộ hệ thống có bảo vệ được yêu cầu nghiệp vụ dưới lỗi và tải thực tế?**

Mỗi câu hỏi có phạm vi kiểm chứng khác nhau.

## 15. Bài tập thực hành có hướng dẫn giải

### Bài 1 — Tạo DFA cho số lượng `1` chia hết cho 3

**Đề:** Đọc chuỗi nhị phân và chấp nhận khi số ký tự `1` chia hết cho 3. Cần mấy trạng thái, trạng thái đầu và trạng thái chấp nhận là gì?

**Gợi ý giải:** dùng ba trạng thái \(R_0,R_1,R_2\) biểu diễn phần dư 0, 1, 2. Bắt đầu ở \(R_0\), chấp nhận ở \(R_0\). Gặp `0` giữ nguyên; gặp `1` tăng chỉ số phần dư modulo 3. Chuỗi `111` chấp nhận, `11` bị từ chối.

### Bài 2 — Tính chuỗi rỗng

**Đề:** Tại sao máy kiểm tra “số `1` chẵn” chấp nhận chuỗi rỗng, nhưng máy kiểm tra “chứa mẫu `101`” không chấp nhận?

**Gợi ý giải:** trong máy thứ nhất, số ký tự `1` của chuỗi rỗng bằng 0, là chẵn; trạng thái đầu đồng thời thuộc tập chấp nhận. Máy thứ hai chưa tìm thấy mẫu khi chưa đọc ký tự; trạng thái đầu `S0` không thuộc tập chấp nhận.

### Bài 3 — Đầu vào dài hơn số trạng thái

**Đề:** DFA có ba trạng thái thì có thể đọc chuỗi dài một triệu ký tự không?

**Gợi ý giải:** có. Máy có thể đi qua các trạng thái nhiều lần. Giới hạn nằm ở **số loại thông tin lịch sử** nó phân biệt, không phải số ký tự được phép đọc. Một bản triển khai thực tế vẫn bị giới hạn bởi thời gian, nguồn dữ liệu và tài nguyên phần cứng.

### Bài 4 — Phân biệt hai lịch sử

**Đề:** Trong ngôn ngữ \(L=\{0^n1^n:n\ge0\}\), hai tiền tố `00` và `000` có thể coi là cùng trạng thái của DFA nhận đúng \(L\) không?

**Gợi ý giải:** không. Nối cùng hậu tố `11`: `0011` thuộc \(L\), còn `00011` không thuộc \(L\). Cùng một trạng thái không thể phản ứng khác nhau trước cùng hậu tố, nên hai lịch sử phải phân biệt.

### Bài 5 — Giới hạn độ sâu ngoặc

**Đề:** Nếu quy định chuỗi chỉ gồm một loại dấu ngoặc `()` và độ sâu tối đa là 3, bài toán còn cần bộ nhớ tăng vô hạn theo đầu vào không?

**Gợi ý giải:** không. Có thể lưu số dấu mở chưa đóng bằng 4 trạng thái độ sâu 0, 1, 2, 3 và một trạng thái lỗi để từ chối âm hoặc lớn hơn 3. Kết thúc chấp nhận ở độ sâu 0. Với nhiều loại ngoặc và độ sâu có giới hạn, vẫn có thể mã hóa bằng FSM hữu hạn, nhưng số trạng thái tiềm năng có thể tăng nhanh.

### Bài 6 — Tính số bit trạng thái

**Đề:** Một FSM có 10 trạng thái điều khiển. Cần ít nhất bao nhiêu bit để mã hóa danh tính trạng thái? Điều đó có nghĩa toàn ứng dụng chỉ dùng chừng ấy bit không?

**Gợi ý giải:** \(\lceil\log_2 10\rceil=4\) bit vì 3 bit chỉ có 8 mã. Đây là cận dưới cho **mã trạng thái**, không bao gồm bảng chuyển, chương trình, đối tượng người dùng, buffer hay dữ liệu lưu trữ.

### Bài 7 — Chọn mô hình cho bài toán

**Đề:** Phân loại các bài toán: (a) kiểm tra kết thúc bằng `01`, (b) kiểm tra ngoặc nhiều loại lồng nhau không giới hạn, (c) tìm kiếm một mã khóa học theo bảng mã cố định hữu hạn, (d) nhớ tất cả mã người dùng đã từng xuất hiện để không chấp nhận mã trùng trong miền không giới hạn.

**Gợi ý giải:** (a) DFA đủ; (b) PDA/stack phù hợp; (c) có thể dùng DFA về lý thuyết nếu bảng mã hữu hạn cố định, nhưng trong phần mềm thường dùng bảng tra cứu/cơ sở dữ liệu; (d) cần cấu trúc lưu trữ có khả năng tăng theo số mã khác nhau, không thể là DFA cố định thuần túy cho mọi đầu vào dài tùy ý.

### Bài 8 — Phân biệt NFA và DFA

**Đề:** NFA ba trạng thái nhận chuỗi kết thúc bằng `01` có nghĩa DFA không thể nhận diện loại chuỗi này?

**Gợi ý giải:** không. NFA và DFA có cùng năng lực nhận diện ngôn ngữ chính quy. Có thể chuyển NFA thành DFA bằng xây dựng tập con; một DFA trực tiếp cũng có thể ghi nhớ đủ thông tin về các ký tự cuối để kiểm tra hậu tố cố định.

### Bài 9 — Mô hình hóa phiên đăng nhập

**Đề:** Một ứng dụng có `LOGGED_OUT` và `LOGGED_IN`. Vì sao lưu hai trạng thái ấy trong trình duyệt chưa đủ để bảo vệ dữ liệu riêng?

**Gợi ý giải:** biến trạng thái ở trình duyệt có thể bị thay đổi và không chứng minh phiên thực sự hợp lệ. Máy chủ phải xác thực token/phiên và kiểm tra quyền trên mỗi thao tác có yêu cầu bảo vệ, đồng thời xử lý hết hạn, đăng xuất, thu hồi và lỗi mạng theo đặc tả.

## 16. Khung tư duy dùng lại khi thiết kế máy trạng thái

~~~text
1. Bài toán thực sự cần quyết định hoặc phát ra điều gì?
2. Bảng chữ cái đầu vào / tập sự kiện gồm những gì?
3. Thông tin nào từ quá khứ ảnh hưởng đến tương lai?
4. Có thể gom lịch sử thành BAO NHIÊU loại hữu hạn?
5. Trạng thái đầu, các trạng thái chấp nhận là gì?
6. Mọi cặp trạng thái – đầu vào đã có chuyển hợp lệ chưa?
7. Cần kiểm tra bất biến nào ở từng bước?
8. Có cần nhớ số đếm, danh sách, độ sâu hay định danh không giới hạn?
9. Nếu cần, chọn stack, bảng băm, CSDL hay mô hình khác ra sao?
10. Đo chi phí: số trạng thái, thời gian, bộ nhớ, lỗi và đồng thời.
~~~

Một **DFA** xử lý từng ký hiệu bằng một trong hữu hạn trạng thái, nhận diện chính xác các **ngôn ngữ chính quy** và thường có thể chạy với bộ nhớ điều khiển cố định. **NFA** là cách mô tả khác của cùng lớp ngôn ngữ, có thể gọn hơn nhưng cần chuyển đổi hoặc mô phỏng các nhánh. Khi bài toán yêu cầu ghi nhớ một lượng thông tin **không bị chặn** như độ sâu lồng nhau hay số lượng đối tượng khác nhau, mô hình hữu hạn không còn đủ; cần bộ nhớ mở rộng như stack, bộ đếm, tập hợp hoặc các cơ chế lưu trữ khác.

Giá trị lớn nhất của máy trạng thái hữu hạn nằm ở việc **tách phần điều khiển có thể mô hình hóa hữu hạn khỏi dữ liệu cần lưu giữ**. Nhờ đó, ta có thể chứng minh quy tắc chuyển bằng logic, triển khai chúng bằng thuật toán đơn giản, đánh giá tài nguyên bộ nhớ và sử dụng mô hình phù hợp trong trình phân tích cú pháp, giao thức mạng, hệ điều hành, giao dịch và những ứng dụng thực tế.
