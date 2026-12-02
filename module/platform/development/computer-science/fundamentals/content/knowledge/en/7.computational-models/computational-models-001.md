# Mô hình tính toán và lý do cần tách cách tính khỏi thiết bị thực hiện

Một chương trình có thể tính tổng các số trên máy tính xách tay, máy chủ, điện thoại hoặc một thiết bị nhúng. Các thiết bị này dùng bộ xử lý, hệ điều hành, bộ nhớ và cơ chế nhập/xuất khác nhau, nhưng ta vẫn có thể mô tả chung: **đọc lần lượt các số, cộng chúng vào biến tổng và trả kết quả**. Sự mô tả độc lập với thiết bị chính là một bước tiến quan trọng của khoa học máy tính.

**Mô hình tính toán** (*model of computation*) là một hệ thống trừu tượng quy định cách biểu diễn trạng thái, các thao tác được phép thực hiện và cách một quá trình tính toán chuyển từ trạng thái này sang trạng thái khác. Nó giúp ta nghiên cứu *máy có thể làm được gì*, *thuật toán hoạt động ra sao* và *cần bao nhiêu tài nguyên* trước khi quan tâm đến chip, hệ điều hành hay ngôn ngữ cụ thể.

Không phải mọi mô hình đều có cùng khả năng biểu đạt: **máy trạng thái hữu hạn** xử lý tốt quy tắc với số trạng thái cố định; **máy dùng ngăn xếp** phù hợp cho cấu trúc lồng nhau; **máy Turing** thường dùng để khảo sát khả năng tính toán nói chung; còn **mô hình RAM** gần cách lập trình với biến và mảng, thuận tiện phân tích thuật toán. Bài học này xây dựng trực giác để chọn đúng mô hình và hiểu rõ giới hạn của nó.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **đề bài**, **mô hình tính toán**, **thuật toán**, **chương trình** và **thiết bị thực thi**.
2. Nhận diện trong một mô hình các thành phần: trạng thái, dữ liệu đầu vào, quy tắc chuyển trạng thái, điều kiện dừng và đầu ra.
3. Mô tả một bài toán kiểm tra dãy bit bằng máy trạng thái hữu hạn và cài đặt quy tắc tương ứng trong Python.
4. So sánh khả năng biểu đạt của máy hữu hạn, máy có ngăn xếp, máy Turing và mô hình RAM.
5. Giải thích sự khác nhau giữa **tính được**, **tính đúng** và **tính hiệu quả**; hiểu vai trò của độ phức tạp và giới hạn vật lý.
6. Nêu lý do việc tách cách tính khỏi phần cứng giúp chứng minh, kiểm thử, tối ưu, chuyển nền tảng và thiết kế các hệ thống thực.

## 1. Ba câu hỏi khác nhau về một phép tính

Giả sử cần xét một dãy bit có **số bit 1 chẵn hay lẻ**. Ta có thể đặt ba câu hỏi:

| Câu hỏi | Đối tượng cần nghiên cứu | Ví dụ |
| --- | --- | --- |
| **Bài toán là gì?** | Đầu vào, đầu ra và tiêu chuẩn đúng | Nhận dãy bit; trả `true` khi số lượng `1` là số chẵn |
| **Giải bằng cách nào?** | Quy tắc và các bước tính toán | Mỗi lần gặp `1` thì đổi giữa hai trạng thái chẵn/lẻ |
| **Chạy trên thiết bị nào?** | Cách cài đặt và tài nguyên vật lý | Python chạy trên CPU; mạch số cập nhật một bit trạng thái |

Đề bài không buộc phải dùng Python, mạch điện hay máy Turing. Thuật toán không buộc phải phụ thuộc vào hệ điều hành. Thiết bị có thể khác nhau nhưng vẫn hiện thực cùng một quy tắc tính toán.

### Sơ đồ các tầng

```mermaid
flowchart TD
    A["Bài toán / đặc tả\nInput, Output, yêu cầu đúng"] --> B["Chọn mô hình tính toán\nTrạng thái và thao tác cho phép"]
    B --> C["Thiết kế thuật toán\nQuy tắc chuyển và điều kiện dừng"]
    C --> D["Hiện thực chương trình / mạch\nKiểu dữ liệu, lệnh, API"]
    D --> E["Thiết bị và môi trường thực\nCPU, RAM, OS, mạng"]
    E --> F["Kết quả quan sát được"]
    F -. "Kiểm chứng so với đặc tả" .-> A
```

Sơ đồ là một luồng thiết kế phổ biến; thực tế các tầng có thể được điều chỉnh qua lại. Ví dụ, một thuật toán rất phù hợp với mô hình xử lý tuần tự có thể cần thay đổi để tận dụng GPU song song; tuy nhiên **yêu cầu đầu vào/đầu ra** của bài toán có thể được giữ ổn định.

## 2. Một mô hình tính toán cần định nghĩa những gì?

Ở mức khái quát, mô hình tính toán nêu:

1. **Dữ liệu và biểu diễn:** các ký hiệu, giá trị hoặc cấu trúc mà hệ thống có thể đọc và lưu.
2. **Trạng thái:** thông tin cần để mô tả tình hình tại một bước, chẳng hạn vị trí đọc, biến đếm hoặc nội dung bộ nhớ.
3. **Phép chuyển:** từ trạng thái hiện tại và dữ liệu đang xét, hệ thống có thể tạo trạng thái tiếp theo như thế nào.
4. **Điều kiện bắt đầu:** chương trình nhận đầu vào và được khởi tạo ở trạng thái nào.
5. **Điều kiện dừng/chấp nhận:** khi nào hoàn tất, khi nào chấp nhận hoặc từ chối đầu vào.
6. **Cách xác định đầu ra:** trạng thái hay dữ liệu cuối cùng được diễn giải thành kết quả ra sao.

Ta có thể hình dung một bước tính toán dưới dạng:

```text
(trạng thái hiện tại, dữ liệu đang xử lý)
                 |
            quy tắc chuyển
                 v
(trạng thái tiếp theo, dữ liệu/đầu ra được cập nhật)
```

Không phải mô hình nào cũng tổ chức từng thành phần giống nhau. Chẳng hạn, máy hữu hạn chỉ có **một số trạng thái hữu hạn**; máy Turing có thể đọc/ghi trên một băng nhớ lý tưởng không bị chặn trước; chương trình trên mô hình RAM dùng các thao tác với ô nhớ và thanh ghi. Điều chung là ta có **quy tắc đủ rõ để mô tả phép tính** mà không cần nhắc tới một thiết bị vật lý cụ thể.

### Tính xác định và tính không xác định

Nếu mỗi trạng thái và ký hiệu đầu vào chỉ cho phép **một** bước chuyển tiếp, ta đang nói về một quá trình **xác định** (*deterministic*) theo định nghĩa thích hợp của mô hình. Trong một mô hình **không xác định** (*nondeterministic*), có thể tồn tại nhiều bước chuyển hợp lệ từ cùng trạng thái.

Không xác định trong lý thuyết tính toán là công cụ toán học để mô tả các nhánh khả dĩ; nó **không đồng nghĩa** với việc một máy vật lý ngẫu nhiên «đoán đúng» nhánh thành công. Khi hiện thực, cần một cơ chế tìm kiếm, mô phỏng hoặc quy tắc xử lý cụ thể.

## 3. Ví dụ xuyên suốt: máy hai trạng thái kiểm tra số bit 1 chẵn

**Đề bài:** nhận chuỗi chỉ gồm `0` và `1`; trả về `true` nếu chuỗi chứa **số lượng bit 1 chẵn**, ngược lại trả về `false`. Chuỗi rỗng có 0 bit 1 nên được xem là chẵn.

Ví dụ:

| Đầu vào | Số bit 1 | Kết quả |
| --- | ---: | --- |
| `""` | 0 | `true` |
| `"0"` | 0 | `true` |
| `"1"` | 1 | `false` |
| `"11"` | 2 | `true` |
| `"101101"` | 4 | `true` |
| `"10110"` | 3 | `false` |

Ta **không cần nhớ toàn bộ chuỗi hay số bit 1 chính xác**. Để quyết định chẵn/lẻ tại một thời điểm, chỉ cần biết số bit 1 đã đọc có tính chẵn hay lẻ. Đây là ví dụ của **trừu tượng hóa trạng thái**: giữ đúng thông tin đủ để giải bài toán.

### 3.1. Xây dựng máy trạng thái hữu hạn

Định nghĩa hai trạng thái:

- `E` (*even*): đã đọc một số lượng bit 1 chẵn.
- `O` (*odd*): đã đọc một số lượng bit 1 lẻ.

Máy bắt đầu ở `E` vì chưa đọc bit nào, tức đã thấy 0 bit 1. Mỗi lần đọc `0`, tính chẵn/lẻ giữ nguyên; mỗi lần đọc `1`, trạng thái đảo ngược.

| Trạng thái hiện tại | Đọc `0` | Đọc `1` |
| --- | --- | --- |
| `E` | `E` | `O` |
| `O` | `O` | `E` |

```mermaid
stateDiagram-v2
    [*] --> E
    E --> E: 0
    E --> O: 1
    O --> O: 0
    O --> E: 1
```

Khi đọc hết chuỗi, **chấp nhận** nếu đang ở `E`; **từ chối** nếu ở `O`. Sơ đồ chỉ mô tả quy tắc máy; không yêu cầu biết thông số bộ xử lý, địa chỉ ô nhớ hay thời gian vật lý giữa các lần chuyển.

### 3.2. Mô tả hình thức bằng bộ năm thành phần

Một **máy hữu hạn xác định** (*deterministic finite automaton*, DFA) thường được ký hiệu:

$$
M=(Q,\Sigma,\delta,q_0,F),
$$

trong đó:

| Thành phần | Ý nghĩa | Máy kiểm tra chẵn/lẻ |
| --- | --- | --- |
| `Q` | Tập trạng thái hữu hạn | `{E,O}` |
| `Σ` | Bảng chữ cái đầu vào | `{0,1}` |
| `δ` | Hàm chuyển trạng thái | Bảng ở phần 3.1 |
| `q₀` | Trạng thái bắt đầu | `E` |
| `F` | Tập trạng thái chấp nhận | `{E}` |

Hàm chuyển có kiểu toán học `δ: Q × Σ → Q`. Với ví dụ này, `δ(E,1)=O` và `δ(O,1)=E`. Sau khi đọc hết một chuỗi, ta nhìn trạng thái cuối để quyết định chuỗi có được chấp nhận hay không.

Tập các chuỗi mà máy chấp nhận được gọi là **ngôn ngữ** của máy:

$$
L=\{w\in\{0,1\}^{*}\mid \text{số ký hiệu 1 trong }w\text{ là chẵn}\}.
$$

Ký hiệu `{0,1}*` ở đây có nghĩa là mọi chuỗi **hữu hạn** trên bảng chữ cái `{0,1}`, kể cả chuỗi rỗng. Ta đang mô tả một **tập hợp các chuỗi**, chứ không phải chỉ một ví dụ đầu vào.

### 3.3. Lần theo một phép tính

Xét chuỗi `"101101"`. Trạng thái ban đầu là `E`:

| Bước | Ký hiệu vừa đọc | Trạng thái sau bước | Số bit 1 đã gặp |
| ---: | --- | --- | ---: |
| 0 | Chưa đọc | `E` | 0 |
| 1 | `1` | `O` | 1 |
| 2 | `0` | `O` | 1 |
| 3 | `1` | `E` | 2 |
| 4 | `1` | `O` | 3 |
| 5 | `0` | `O` | 3 |
| 6 | `1` | `E` | 4 |

Máy kết thúc tại `E` nên trả về **chẵn**. Bảng đếm số bit 1 chỉ dùng để giải thích và kiểm chứng; **bản thân DFA không cần giữ bộ đếm số nguyên**.

### 3.4. Cài đặt cùng quy tắc bằng Python

```python
def so_bit_mot_chan(bits: str) -> bool:
    """Trả True khi chuỗi bit hợp lệ chứa số lượng '1' chẵn."""
    if not isinstance(bits, str):
        raise TypeError("Đầu vào phải là chuỗi")

    chan = True  # Ban đầu có 0 bit '1'.
    for vi_tri, ky_tu in enumerate(bits):
        if ky_tu == "1":
            chan = not chan
        elif ky_tu != "0":
            raise ValueError(
                f"Ký tự tại vị trí {vi_tri} không phải '0' hoặc '1'"
            )
    return chan


print(so_bit_mot_chan("101101"))  # True
print(so_bit_mot_chan("10110"))   # False
print(so_bit_mot_chan(""))        # True
```

Biến Boolean `chan` biểu diễn `E` khi `True` và `O` khi `False`. Vòng lặp mô phỏng quá trình đọc dãy ký hiệu. Lớp xác thực đầu vào phân biệt **chuỗi bit hợp lệ nhưng có số bit 1 lẻ** với **chuỗi không hợp lệ**, ví dụ `"10x1"`; trong thiết kế dịch vụ, không nên gộp hai trường hợp thành cùng một kết quả `False`.

Hàm không tự đọc tệp, nhận gói mạng hay cập nhật cơ sở dữ liệu; nó xử lý một chuỗi theo quy tắc xác định. Một ứng dụng web, công cụ dòng lệnh hoặc chương trình nhúng có thể gọi phần logic tương đương thông qua cách nhận và biểu diễn đầu vào phù hợp.

### 3.5. Chứng minh tính đúng đắn bằng bất biến

**Bất biến vòng lặp:** sau khi đọc xong một tiền tố của chuỗi, biến `chan` bằng `True` **khi và chỉ khi** số ký hiệu `1` trong tiền tố đó là số chẵn.

1. **Khởi tạo:** tiền tố rỗng có 0 ký hiệu `1` nên `chan=True` là đúng.
2. **Duy trì:** đọc `0` không làm thay đổi số lượng `1`, và mã giữ nguyên `chan`. Đọc `1` làm thay đổi tính chẵn/lẻ, và mã đảo `chan`.
3. **Kết thúc:** sau khi đã đọc hết chuỗi hợp lệ, bất biến cho biết `chan` đúng chính xác khi tổng số bit `1` là chẵn.

Do đó thuật toán thỏa đặc tả. Với chuỗi độ dài `n`, nó xét mỗi ký tự một lần, nên thời gian **`O(n)`**; chỉ lưu một biến trạng thái và biến vòng lặp nên sử dụng **`O(1)` bộ nhớ phụ** trong mô hình coi truy cập từng ký tự là chi phí hằng số. Bộ nhớ chứa chuỗi đầu vào không được tính vào bộ nhớ phụ đó.

Nếu cần phân biệt hàng triệu khả năng về **số lượng cụ thể**, hai trạng thái không còn đủ; mô hình phải bổ sung khả năng ghi nhớ thích hợp. Điều đó cho thấy sức mạnh và giới hạn của phép trừu tượng hóa: giữ ít thông tin thì đơn giản, nhưng không được bỏ mất thông tin quyết định kết quả.

## 4. Khi nào máy trạng thái hữu hạn không đủ?

DFA chỉ có **một số hữu hạn trạng thái**. Nó nhận biết được các **ngôn ngữ chính quy** (*regular languages*) nhưng không thể ghi nhớ một lượng thông tin tăng không giới hạn theo độ dài đầu vào.

### 4.1. Ví dụ dấu ngoặc lồng nhau

Xét bài toán: một chuỗi gồm `(` và `)` có phải một dãy ngoặc cân bằng hợp lệ không?

```text
""       hợp lệ
"()"     hợp lệ
"(())"   hợp lệ
"()()"   hợp lệ
"(()"    không hợp lệ
")("     không hợp lệ
```

Muốn biết một dấu `)` có dấu `(` chưa đóng tương ứng hay không, phải theo dõi **độ sâu lồng**. Độ sâu có thể lớn tùy ý nếu không đặt giới hạn đầu vào, nên một máy chỉ có số trạng thái hữu hạn **không thể nhận biết mọi chuỗi ngoặc cân bằng với độ sâu không bị chặn**.

Trong trường hợp **chỉ có một loại ngoặc**, một bộ đếm không âm là đủ để kiểm tra khi duyệt: gặp `(` thì tăng, gặp `)` thì giảm; không cho độ sâu âm và cuối chuỗi độ sâu phải bằng 0. Nhưng bộ đếm ấy phải có khả năng tăng tùy độ dài đầu vào. Nếu có nhiều loại ngoặc `()`, `[]`, `{}` và yêu cầu ghép đúng loại tại các mức lồng nhau, một **ngăn xếp** giúp nhớ thứ tự các dấu đang mở.

### 4.2. Máy tự động ngăn xếp (pushdown automaton)

**Máy tự động ngăn xếp** (*pushdown automaton*, PDA) mở rộng máy hữu hạn bằng một **ngăn xếp**:

- Đọc dấu mở: đẩy loại dấu vào ngăn xếp (*push*).
- Đọc dấu đóng: kiểm tra phần tử trên đỉnh ngăn xếp; nếu cùng loại thì lấy ra (*pop*), nếu không khớp thì từ chối.
- Đọc hết chuỗi: chấp nhận nếu không có lỗi và ngăn xếp đã trở về trạng thái kết thúc hợp lệ.

Ví dụ đối với `"([{}])"`, các dấu mở được đẩy lần lượt vào ngăn xếp; các dấu đóng phải lấy ra theo **thứ tự ngược lại**. Đó là lý do cấu trúc **LIFO** (vào sau, ra trước) thích hợp.

PDA dùng để mô hình hóa cấu trúc lồng nhau, liên quan đến **cú pháp ngôn ngữ lập trình**, phân tích biểu thức và bộ phân tích cú pháp. Tuy nhiên, xử lý mọi đặc tính ngữ nghĩa của một ngôn ngữ lập trình hiện đại còn cần những cơ chế khác ngoài việc nhận biết ngoặc hay văn phạm.

## 5. Máy Turing: mô hình nền tảng để hỏi điều gì tính được

**Máy Turing** là mô hình toán học gồm:

- Một **bộ điều khiển hữu hạn** với các trạng thái.
- Một **băng ô nhớ** lý tưởng, có thể mở rộng không bị chặn trước theo mô hình, trên mỗi ô chứa ký hiệu thuộc bảng chữ cái hữu hạn.
- Một **đầu đọc/ghi** đứng tại một ô trên băng.
- Một **hàm chuyển** dựa trên trạng thái và ký hiệu đang đọc: ghi ký hiệu, đổi trạng thái và dịch đầu đọc/ghi theo quy định.

```mermaid
flowchart TD
    T["Băng: … | 0 | 1 | 1 | □ | □ | …"] --> H["Đầu đọc/ghi tại một ô"]
    H --> Q["Trạng thái hữu hạn"]
    Q --> R["Tra quy tắc chuyển:\nghi, đổi trạng thái, di chuyển"]
    R --> T
```

Trong các cách định nghĩa thông dụng, mỗi bước tính toán là một thao tác rất đơn giản. Nhưng nhờ khả năng ghi nhớ trên băng lý tưởng, máy có thể mô phỏng những phép tính phức tạp hơn nhiều so với một DFA.

Máy Turing **không phải bản thiết kế chế tạo phần cứng** theo nghĩa một máy thật cần có băng vô hạn. Băng không bị chặn là giả định toán học để nghiên cứu khả năng tính toán **không gắn vào một mức RAM cố định**. Một thiết bị thật luôn có bộ nhớ, thời gian, năng lượng và độ chính xác hữu hạn.

### 5.1. Máy Turing phổ dụng

Một **máy Turing phổ dụng** (*universal Turing machine*) có thể nhận **mô tả của một máy Turing khác** cùng dữ liệu đầu vào, rồi mô phỏng các bước tính của máy đó.

Ý tưởng này giúp làm rõ sự khác nhau giữa:

- **Chương trình:** mô tả các quy tắc phải thực hiện.
- **Dữ liệu:** đầu vào mà chương trình xử lý.
- **Máy thực thi chung:** một cơ chế có thể đọc mô tả chương trình để thực hiện nhiều bài toán.

Đó là nền tảng khái niệm cho việc dùng một thiết bị đa dụng để chạy nhiều chương trình, dù cách hiện thực thực tế của CPU, trình biên dịch và hệ điều hành phức tạp hơn nhiều.

### 5.2. Khả năng tính toán và luận đề Church–Turing

Nhiều mô hình hình thức như **máy Turing**, **lambda calculus** và một số hệ hàm đệ quy đã được chứng minh có cùng lớp các hàm tính được khi diễn giải đúng. **Luận đề Church–Turing** phát biểu, ở mức phi hình thức, rằng những gì được xem là *có thể tính bằng quy trình hiệu quả/thuật toán* có thể được tính bởi máy Turing.

Luận đề này **không phải định lý suy ra chỉ từ một định nghĩa toán học về «thuật toán» trong đời thực**; nó liên hệ một khái niệm trực giác với một mô hình hình thức. Còn các kết quả nói rằng **những mô hình hình thức cụ thể mô phỏng được lẫn nhau** là các mệnh đề toán học có thể chứng minh.

Việc hai mô hình có **khả năng tính toán tương đương** không khẳng định chúng luôn dùng **cùng số bước**, cùng bộ nhớ hay có hiệu năng như nhau trên phần cứng cụ thể.

## 6. Mô hình RAM: gần cách phân tích thuật toán trong chương trình

Trong lập trình thường ngày, ta thao tác với **biến, mảng, chỉ số, phép toán số học và truy cập bộ nhớ**. **Mô hình RAM** (*Random Access Machine*) trừu tượng hóa cách làm việc này bằng các ô nhớ có thể truy cập theo địa chỉ và một bộ thao tác cơ bản.

Trong một biến thể RAM đơn giản, ta thường **quy ước** mỗi thao tác cơ bản như đọc ô nhớ, gán, so sánh và cộng hai giá trị có kích thước phù hợp mất một đơn vị chi phí. Nhờ đó có thể phân tích thuật toán mà không phải tính số chu kỳ CPU thật cho từng lệnh.

Ví dụ:

```python
def tong_day(so: list[int]) -> int:
    tong = 0
    for gia_tri in so:
        tong += gia_tri
    return tong
```

Với `n` phần tử, vòng lặp thực hiện `n` phép cộng nên được đánh giá là **`O(n)` thời gian** trong mô hình chi phí thích hợp; bộ nhớ phụ `O(1)` nếu không tính bộ nhớ chứa danh sách đầu vào và xem biến tích lũy là một ô nhớ có kích thước phù hợp.

### 6.1. Giả định đơn vị chi phí có giới hạn

Một mô hình RAM **đơn giá** nếu cho phép mỗi ô chứa số nguyên lớn tùy ý mà vẫn tính phép nhân/cộng là `O(1)` thì có thể **đánh giá quá lạc quan**. Trên máy thật, số nguyên đủ lớn cần nhiều từ máy để lưu; phép toán cũng tốn thời gian tùy số bit.

Vì vậy, khi dùng `O(1)` cho thao tác RAM, cần nêu **giới hạn kích thước từ máy** và lớp phép toán được tính là cơ bản. Trong phân tích thuật toán hiện đại, một lựa chọn quen thuộc là **word-RAM**, nơi một từ máy có đủ bit để đánh địa chỉ vùng nhớ đang xét (thường biểu diễn bằng `w = Θ(log n)` theo quy mô `n` trong bối cảnh phù hợp). Với số nguyên có kích thước vượt từ máy, phải sử dụng **phân tích độ phức tạp theo bit** hoặc mô hình chi phí phù hợp hơn.

### 6.2. Một thuật toán, nhiều cách hiện thực

Để tính tổng dãy số, ta có thể:

- Dùng vòng lặp tuần tự trên CPU.
- Dùng các phép cộng theo cây để cộng nhiều phần tử song song khi phù hợp.
- Đưa dữ liệu vào GPU và thực hiện phép **reduction**.
- Chia dữ liệu thành các phần rồi tổng hợp từ nhiều máy.

Mục tiêu «tính tổng» vẫn có thể giống nhau, nhưng **thứ tự phép toán, cách chia việc, chi phí di chuyển dữ liệu và xử lý lỗi** sẽ khác. Đặc biệt với **số thực dấu phẩy động**, thay đổi thứ tự cộng có thể làm **sai khác kết quả do làm tròn**; do đó muốn tuyên bố «cùng kết quả», phải xác định hợp đồng về độ chính xác và cách so sánh.

## 7. Các mô hình khác và cách chọn mô hình phù hợp

| Mô hình | Bộ nhớ và thao tác đặc trưng | Phù hợp để nghiên cứu | Giới hạn/điều cần chú ý |
| --- | --- | --- | --- |
| **Máy trạng thái hữu hạn (DFA)** | Số trạng thái hữu hạn, đọc ký hiệu và chuyển trạng thái | Quy tắc chuỗi chính quy, giao thức đơn giản, máy trạng thái điều khiển | Không ghi nhớ độ sâu lồng nhau không bị chặn |
| **Máy tự động ngăn xếp (PDA)** | Trạng thái hữu hạn cộng ngăn xếp | Cấu trúc lồng nhau, văn phạm phi ngữ cảnh | Không thể giải mọi bài toán mà máy Turing có thể tính |
| **Máy Turing** | Bộ điều khiển, đầu đọc/ghi, băng nhớ lý tưởng | Tính được/không tính được, giới hạn thuật toán | Mô hình lý tưởng; phân tích số bước có thể khác mô hình khác |
| **RAM / word-RAM** | Thanh ghi, ô nhớ địa chỉ trực tiếp, thao tác cơ bản | Thuật toán mảng, cấu trúc dữ liệu, độ phức tạp thực dụng | Cần rõ giả định về chi phí thao tác và kích thước từ |
| **Lambda calculus** | Biến, hàm trừu tượng và áp dụng hàm | Bản chất của hàm và đánh giá biểu thức, nền tảng lập trình hàm | Chưa mô tả trực tiếp toàn bộ chi phí chạy trên CPU |
| **Mạch Boolean** | Cổng logic liên kết thành mạch; độ lớn và độ sâu | Phần cứng số, tính toán song song, độ phức tạp mạch | Chi phí gắn với số cổng, độ sâu và mô hình mạch |
| **Mô hình tính toán phân tán** | Nhiều nút, thông điệp và quy tắc phối hợp | Đồng thuận, chịu lỗi, tính nhất quán, giao tiếp mạng | Phải nêu giả định về thời gian, lỗi nút, độ tin cậy mạng |

**Không có một mô hình duy nhất là «đúng nhất» cho mọi câu hỏi.** Để xét một bộ kiểm tra chuỗi ngắn, DFA thường đơn giản và đủ mạnh. Để phân tích bộ phân tích cú pháp lồng nhau, PDA cho cấu trúc trực quan. Để hỏi «mọi chương trình có thể được xác định là dừng hay không?», máy Turing hoặc mô hình đủ mạnh tương đương là thích hợp. Để đánh giá thuật toán trên mảng, word-RAM thường gần cách đếm thao tác mà người lập trình quan tâm.

### 7.1. Chọn mức trừu tượng thích hợp

Nếu mô hình quá yếu, ta không thể biểu diễn bài toán đầy đủ. Nếu mô hình quá nhiều chi tiết, ta dễ bị phân tán bởi các vấn đề không ảnh hưởng đến yêu cầu cốt lõi.

Ví dụ, kiểm tra chuỗi bit có số bit 1 chẵn có thể dùng một biến trạng thái; dùng cấu trúc dữ liệu lớn hoặc mô phỏng cả băng máy Turing là không cần thiết để giải thích **ý tưởng**. Nhưng nếu yêu cầu đổi sang «trả **chính xác tổng số bit 1** cho chuỗi dài tùy ý», phải cho phép trạng thái lưu lượng thông tin tăng theo đầu vào.

## 8. Tính được khác với tính đúng và tính nhanh

Ba câu hỏi thường bị trộn lẫn:

| Câu hỏi | Ý nghĩa | Cách kiểm tra điển hình |
| --- | --- | --- |
| **Có thể tính được không?** | Có tồn tại thuật toán kết thúc và trả lời đúng trên mọi đầu vào trong phạm vi yêu cầu không? | Lý thuyết khả tính, xây dựng thuật toán hoặc chứng minh bất khả |
| **Thuật toán này đúng không?** | Với mọi đầu vào hợp lệ, thuật toán có thực hiện đúng đặc tả không? | Bất biến, chứng minh, kiểm thử và phản ví dụ |
| **Có đủ hiệu quả không?** | Thời gian, bộ nhớ, truyền thông và chi phí có phù hợp quy mô không? | Phân tích độ phức tạp, đo hiệu năng và giới hạn tài nguyên |

Một bài toán có thể **tính được về mặt lý thuyết** nhưng không khả thi trong giới hạn thực tế. Thuật toán duyệt mọi tập con của `n` phần tử có thể cần xem tới `2^n` trường hợp; với `n=60`, số tập con là khoảng `1,15×10^18`, quá lớn để duyệt vét cạn trong nhiều bối cảnh thực tế.

Ngược lại, một chương trình chạy nhanh trên vài đầu vào kiểm thử vẫn có thể **sai** hoặc không bao giờ kết thúc ở các đầu vào khác. Kiểm thử hữu hạn giúp phát hiện lỗi, nhưng không tự chứng minh tính đúng đắn cho **mọi** đầu vào vô hạn.

### 8.1. Bài toán dừng (*halting problem*)

Giả sử muốn viết một chương trình tổng quát `HALT(P, x)` luôn kết thúc và dự đoán chính xác liệu **chương trình bất kỳ** `P` có dừng khi nhận đầu vào `x` hay không.

Đối với một mô hình đủ mạnh như máy Turing, **không tồn tại** một thuật toán tổng quát giải quyết đúng mọi trường hợp. Ý tưởng chứng minh phản chứng:

1. Giả sử có bộ dự đoán `HALT(P, x)` luôn trả lời đúng.
2. Xây dựng chương trình `D(P)`: nếu `HALT(P, P)` nói `P` sẽ dừng, thì `D` lặp vô hạn; nếu nói `P` không dừng, thì `D` kết thúc.
3. Xét `D(D)`: nếu bộ dự đoán nói dừng, `D` lại không dừng; nếu nói không dừng, `D` lại dừng.
4. Cả hai trường hợp đều mâu thuẫn với giả định bộ dự đoán luôn đúng.

Kết luận là **không thể có bộ quyết định dừng chính xác cho mọi chương trình và đầu vào** trong mô hình ấy. Điều đó **không có nghĩa** ta không bao giờ chứng minh được một chương trình cụ thể sẽ dừng, hoặc không thể phát hiện một số vòng lặp vô hạn. Nó chỉ nêu giới hạn của một **phương pháp quyết định phổ quát**.

### 8.2. Khả tính, khả thi và máy vật lý

Máy Turing lý tưởng có thể dùng số ô nhớ tùy lớn nếu phép tính cần, không bị áp đặt sẵn giới hạn vật lý. Máy thực có RAM hữu hạn, CPU hữu hạn, điện năng hữu hạn và thời gian chạy hữu hạn.

Vì thế:

- «Có thuật toán» **không bảo đảm** có máy hiện tại đủ tài nguyên để chạy.
- «Không giải được trong một cấu hình máy cụ thể» **không chứng minh** bài toán bất khả tính.
- «Hai ngôn ngữ/hệ thống đều có khả năng biểu diễn phép tính tổng quát» **không bảo đảm** cùng hiệu năng hoặc hành vi I/O.
- Muốn dự đoán chi phí thật, phải bổ sung thông số dữ liệu, cách hiện thực, giới hạn tài nguyên và môi trường vận hành.

## 9. Vì sao phải tách cách tính khỏi thiết bị thực hiện?

### 9.1. Mô tả và chứng minh thuật toán không phụ thuộc nhà sản xuất chip

Ta có thể chứng minh thuật toán kiểm tra chẵn/lẻ đúng bằng **bất biến trạng thái**, không cần biết CPU có bao nhiêu lõi hoặc máy chạy hệ điều hành gì. Khi thuật toán được hiện thực trên nền tảng mới, chứng minh về **ý tưởng** vẫn hữu ích, dù phần cài đặt mới vẫn cần được kiểm tra xem có thực sự tuân thủ mô hình và hợp đồng hay không.

### 9.2. Tái sử dụng cùng logic trên nhiều môi trường

Một quy tắc nghiệp vụ như «đơn hàng được giảm giá nếu thỏa ngưỡng» có thể xuất hiện ở web, điện thoại và dịch vụ nền. Nếu đầu vào, điều kiện và đầu ra được định nghĩa độc lập với giao diện, nhóm phát triển có thể tái sử dụng logic hoặc kiểm tra các hiện thực bằng cùng bộ ví dụ.

Điều này **không đòi hỏi mọi nền tảng dùng cùng mã nguồn**; điều cốt lõi là chúng thực hiện cùng một **đặc tả có thể đối chiếu**.

### 9.3. Hiểu độ phức tạp trước khi tối ưu phần cứng

Nếu thuật toán cần `O(2^n)` trường hợp, tăng tốc CPU một hệ số hằng số có thể giúp trong phạm vi nhỏ nhưng không loại bỏ tốc độ tăng theo hàm mũ khi `n` tăng. Ngược lại, nếu đổi thuật toán làm giảm bậc tăng thời gian, lợi ích có thể lớn hơn việc thay thiết bị.

**Big-O** mô tả xu hướng tăng của chi phí theo kích thước đầu vào trong một **mô hình chi phí đã nêu**, không phải cam kết «chạy trong bao nhiêu giây» trên một máy cụ thể. Một hiện thực `O(n)` có thể chậm hơn hiện thực `O(n log n)` ở miền kích thước nhỏ do hằng số, cách truy cập bộ nhớ hay tối ưu máy.

### 9.4. Phân lập lỗi giữa các tầng

Nếu kết quả sai, có thể đặt câu hỏi theo thứ tự:

1. **Đặc tả:** đầu vào/đầu ra đã đúng yêu cầu nghiệp vụ chưa?
2. **Thuật toán:** có áp dụng đúng điều kiện và đủ các trường hợp biên không?
3. **Hiện thực:** code có chuyển chính xác thuật toán thành phép toán trên kiểu dữ liệu thực không?
4. **Môi trường:** có lỗi đọc tệp, mất mạng, ghi dữ liệu cũ, tràn số hoặc cạnh tranh đồng thời không?

Phân tầng giúp khoanh vùng nguyên nhân. Một lỗi mạng không nhất thiết là lỗi thuật toán, và một thuật toán sai không thể sửa bằng cách thêm RAM.

## 10. Thiết bị thực thay đổi những gì?

Tách thuật toán khỏi thiết bị là cách **quản lý độ phức tạp**, không có nghĩa thiết bị chẳng ảnh hưởng gì. Khi đưa mô hình vào đời thực, cần kiểm tra các giả định đã dùng:

| Vấn đề thực tế | Mô hình đơn giản thường giả định | Điều cần bổ sung khi triển khai |
| --- | --- | --- |
| **Số nguyên** | Phép tính trên số nguyên chính xác | Giới hạn số bit, tràn số, chi phí số nguyên lớn |
| **Số thực** | Phép toán theo số thực toán học | Làm tròn, NaN, vô cực, thứ tự phép tính |
| **Bộ nhớ** | Truy cập giá trị theo quy tắc mô hình | Cache, phân trang, truy cập ổ đĩa, giới hạn RAM |
| **Song song** | Một chuỗi bước tính toán | Lịch thực thi, đồng bộ hóa, tranh chấp dữ liệu |
| **Mạng** | Thông điệp có thể gửi/nhận theo quy tắc đã nêu | Độ trễ, thất lạc, retry, thứ tự, timeout |
| **Cơ sở dữ liệu** | Đọc/ghi trạng thái lý tưởng | Giao dịch, nhất quán, khóa, cô lập giữa các truy vấn |
| **Hệ điều hành** | Chương trình có quyền truy cập tài nguyên | Phân quyền, tiến trình, lỗi I/O, giới hạn tài nguyên |

### 10.1. Ví dụ tràn số

Thuật toán cộng hai số nguyên về mặt toán học cho:

$$
2147483647+1=2147483648.
$$

Nhưng trong một kiểu **số nguyên có dấu 32 bit** thường có miền giá trị từ `−2^31` đến `2^31−1`, kết quả phía trên **không biểu diễn được**. Hành vi của phép cộng tràn phụ thuộc ngôn ngữ, kiểu dữ liệu và quy tắc thực thi: có môi trường báo lỗi, có môi trường quay vòng theo modulo, có môi trường xem tràn số có dấu là hành vi không xác định.

Ví dụ, Python `int` hỗ trợ số nguyên có độ lớn tùy ý trong giới hạn bộ nhớ, còn các kiểu số nguyên cố định trong ngôn ngữ và hệ thống khác có quy tắc riêng. Vì vậy, để kết quả vật lý khớp đặc tả toán học, **chọn kiểu dữ liệu và xử lý giới hạn** là một phần của hiện thực đúng.

### 10.2. Ví dụ chương trình phụ thuộc hệ điều hành và mạng

Xét dịch vụ kiểm tra quyền đăng ký khóa học:

```mermaid
flowchart LR
    A["Yêu cầu HTTP"] --> B["Giải mã và xác thực đầu vào"]
    B --> C["Đọc trạng thái học viên/lớp từ CSDL"]
    C --> D["Áp dụng quy tắc nghiệp vụ"]
    D --> E["Ghi đăng ký bằng giao dịch phù hợp"]
    E --> F["Phản hồi HTTP"]
```

Logic «còn chỗ và đủ điều kiện thì được đăng ký» có thể mô tả bằng phép toán Boolean và một thuật toán xét điều kiện. Nhưng **hai người cùng đăng ký chỗ cuối cùng** có thể làm quy tắc sai nếu hệ thống chỉ đọc số chỗ, rồi ghi độc lập mà không có cơ chế đồng bộ/giao dịch phù hợp.

Ở đây cần **mô hình tính toán có trạng thái và đồng thời** chứ không chỉ hàm thuần từ đầu vào sang đầu ra. Mô hình lý tưởng giúp xác định điều gì phải đúng; hệ điều hành, cơ sở dữ liệu và giao thức cung cấp cơ chế để hiện thực điều đó trong thế giới có lỗi và cạnh tranh.

### 10.3. Không nhầm thời gian lý thuyết với thời gian đo được

Chi phí lý thuyết đếm thao tác theo quy tắc mô hình; thời gian thật có thể chịu ảnh hưởng lớn bởi:

- Dữ liệu đã ở cache hay phải đọc ổ đĩa.
- CPU có tận dụng được vector hóa hoặc nhiều lõi không.
- Chương trình có phải chờ mạng hoặc thiết bị I/O không.
- Trình biên dịch/interpreter tối ưu những gì.
- Khối lượng công việc khác có đang chiếm tài nguyên không.

Vì vậy, phân tích độ phức tạp và **đo hiệu năng** bổ sung cho nhau. Đo trên một máy không thay thế chứng minh thuật toán; một chứng minh Big-O cũng chưa cho biết độ trễ thực tế trên thiết bị được dùng.

## 11. Tư duy mô hình hóa khi giải một bài toán mới

Một quy trình thực dụng gồm năm bước:

### Bước 1 — Xác định đầu vào, đầu ra và tiêu chí đúng

Ví dụ: cho chuỗi bit `w`, trả `true` khi số lượng `1` chẵn. Quy định chuỗi rỗng hợp lệ và ký tự ngoài `{0,1}` phải bị từ chối.

### Bước 2 — Chọn mức trạng thái cần ghi nhớ

Không cần lưu toàn bộ số đếm; chỉ cần `E/O`. Với bài toán ngoặc lồng nhiều loại, phải nhớ dấu mở chưa được đóng bằng ngăn xếp. Với chương trình tổng quát, có thể cần bộ nhớ đọc/ghi nhiều hơn.

### Bước 3 — Định nghĩa quy tắc chuyển và điều kiện kết thúc

Ví dụ `δ(E,0)=E`, `δ(E,1)=O`, `δ(O,0)=O`, `δ(O,1)=E`. Đọc hết chuỗi, chấp nhận nếu trạng thái cuối là `E`.

### Bước 4 — Chứng minh hoặc kiểm tra tính đúng đắn

Nêu bất biến: sau mỗi tiền tố, trạng thái phản ánh đúng tính chẵn/lẻ của số ký hiệu `1` đã đọc. Kiểm tra thêm đầu vào rỗng, một ký tự, chuỗi dài và dữ liệu không hợp lệ.

### Bước 5 — Hiện thực và kiểm tra ranh giới thiết bị

Chọn cách đọc dữ liệu (chuỗi, tệp, gói mạng), xử lý ký tự, giới hạn tài nguyên và trả kết quả. Đo thời gian, bộ nhớ trên môi trường đích nếu có yêu cầu hiệu năng. Nếu cài đặt song song hoặc trên thiết bị đặc thù, kiểm tra lại các giả định về thứ tự và độ chính xác.

### Mẫu mô tả ngắn cho một mô hình

```text
Tên bài toán:            Kiểm tra số ký hiệu 1 chẵn
Miền đầu vào:            Chuỗi hữu hạn trên {0,1}
Miền đầu ra:             Boolean
Trạng thái cần giữ:      E, O
Trạng thái ban đầu:      E
Quy tắc chuyển:         Đọc 0 -> giữ; đọc 1 -> đảo
Điều kiện kết thúc:     Đọc hết chuỗi
Điều kiện chấp nhận:    Trạng thái E
Giả định:               Đầu vào đã/được xác thực đúng bảng chữ cái
Độ phức tạp mô hình:    O(n) thời gian, O(1) bộ nhớ phụ
Điều cần kiểm chứng:    Kết quả đúng trên mọi chuỗi hợp lệ
```

Mẫu này đủ rõ để một người khác hiện thực bằng Python, JavaScript hoặc một máy trạng thái nhúng, rồi đối chiếu kết quả với cùng một đặc tả.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao không chính xác | Cách hiểu đúng |
| --- | --- | --- |
| «Mô hình tính toán là tên một loại CPU» | CPU là thiết bị vật lý, mô hình là hệ thống quy tắc trừu tượng | Một mô hình có thể được hiện thực trên nhiều thiết bị |
| «Thuật toán và chương trình là một» | Thuật toán là phương pháp tính; chương trình là cách hiện thực bằng ngôn ngữ và môi trường cụ thể | Cùng thuật toán có nhiều hiện thực |
| «Máy hữu hạn xử lý được mọi chuỗi» | Máy hữu hạn có số trạng thái bị chặn | Nó không nhận biết được mọi cấu trúc có độ sâu lồng không bị chặn |
| «Máy Turing phải có băng vô hạn thật» | Băng không bị chặn là lý tưởng toán học | Máy vật lý có tài nguyên hữu hạn |
| «Hai mô hình tính được như nhau thì chạy nhanh như nhau» | Cách biểu diễn và chi phí bước khác nhau | Phân biệt khả tính với độ phức tạp và hiệu năng |
| «O(1) nghĩa là chạy ngay lập tức» | O(1) chỉ nói bậc tăng theo tham số trong mô hình | Vẫn có hằng số, bộ nhớ và chi phí thiết bị |
| «Tăng CPU sẽ giải quyết mọi thuật toán chậm» | Tăng hệ số hằng số không đổi bậc tăng | Cần xem xét lại thuật toán và quy mô |
| «Chạy qua vài ví dụ là chứng minh đúng» | Có thể còn trường hợp biên hoặc đầu vào chưa thử | Dùng bất biến, chứng minh và kiểm thử phù hợp |
| «Logic đúng thì hệ thống đồng thời luôn đúng» | Trạng thái và thời điểm đọc/ghi có thể thay đổi | Cần mô hình tính đồng thời và giao dịch |
| «Mọi chương trình đều có thể kiểm tra trước xem có dừng không» | Bài toán dừng tổng quát là bất khả quyết trên mô hình đủ mạnh | Chỉ có thể giải những lớp trường hợp cụ thể |

## 13. Bài tập thực hành và gợi ý

### Bài 1 — Thiết kế máy hữu hạn

Hãy thiết kế một DFA trên bảng chữ cái `{0,1}` chấp nhận những chuỗi có **số bit 1 lẻ**. Chỉ rõ trạng thái, chuyển tiếp, trạng thái đầu và trạng thái chấp nhận.

**Gợi ý:** dùng chính hai trạng thái `E/O` của phần 3; quy tắc chuyển không đổi nhưng đổi tập trạng thái chấp nhận thành `{O}`. Chuỗi rỗng phải bị từ chối.

### Bài 2 — Thay đổi bài toán và bộ nhớ cần thiết

Một bộ kiểm tra phải trả **số lượng bit 1 chính xác** thay vì chỉ trả chẵn/lẻ cho chuỗi có độ dài không bị chặn. Hai trạng thái `E/O` có còn đủ không? Hãy nêu trạng thái hoặc cấu trúc dữ liệu cần thay thế.

**Gợi ý:** phải lưu bộ đếm có thể tăng theo số bit đã gặp, nghĩa là số trạng thái khác nhau cần phân biệt không còn bị chặn trước bởi một hằng số. Với giới hạn chuỗi tối đa `n`, có thể dùng `n+1` trạng thái đếm riêng, nhưng một máy hữu hạn cố định như vậy không xử lý được mọi độ dài không bị chặn.

### Bài 3 — Chọn mô hình

Chọn mô hình phù hợp nhất trong **DFA, PDA, Turing, RAM** và nêu lý do:

1. Xác định chuỗi nhị phân có số bit `1` chẵn.
2. Kiểm tra dấu ngoặc nhiều loại lồng nhau với độ sâu không giới hạn.
3. Phân tích thuật toán tìm phần tử trong mảng theo số lần truy cập ô nhớ.
4. Nghiên cứu liệu một thuật toán tổng quát có quyết định được sự dừng của mọi chương trình không.

**Đáp án gợi ý:** lần lượt **DFA, PDA, RAM, Turing**. Đây là lựa chọn về **mức diễn đạt thuận tiện**, không có nghĩa các mô hình mạnh hơn tuyệt đối không thể mô phỏng các bài toán đơn giản hơn.

### Bài 4 — Phân tích độ phức tạp

Một thuật toán duyệt mọi tập con của tập `n` phần tử. Có bao nhiêu tập con? Với `n=10` và `n=20`, số trường hợp khác nhau bao nhiêu lần?

**Đáp án:** `2^n`. Với `n=10` có `1024`; với `n=20` có `1.048.576`, tức gấp **1024 lần**. Một CPU nhanh hơn hai lần chỉ tác động thời gian theo hệ số, không làm số trường hợp giảm đi.

### Bài 5 — Phân biệt lỗi thuật toán và lỗi hiện thực

Một công thức dùng số nguyên toán học trả `2147483648`, nhưng chương trình dùng số nguyên có dấu 32 bit nhận kết quả sai hoặc báo lỗi. Thuật toán toán học có sai không? Cần kiểm tra phần nào?

**Gợi ý:** công thức `2147483647+1` là đúng trong số nguyên. Vấn đề nằm ở **giới hạn biểu diễn và quy tắc tràn** của kiểu dữ liệu thực; cần chọn kiểu đủ rộng hoặc xử lý trường hợp vượt giới hạn.

### Bài 6 — Tư duy hệ thống

Một dịch vụ đặt vé thực hiện: «Đọc số ghế trống; nếu dương, trừ một ghế rồi trả thành công». Hai yêu cầu đồng thời đều nhìn thấy còn một ghế và cùng trả thành công. Hãy chỉ ra vì sao mô hình tính toán tuần tự chưa đủ và yếu tố nào cần thêm.

**Gợi ý:** phải mô hình hóa **trạng thái chia sẻ và sự xen kẽ thao tác** giữa các yêu cầu. Một cơ chế cập nhật nguyên tử, giao dịch phù hợp hoặc kiểm soát tranh chấp giúp bảo đảm không bán cùng một ghế hai lần.

### Bài 7 — Chứng minh tính đúng của vòng lặp

Với hàm `so_bit_mot_chan`, hãy viết lại ba phần của chứng minh bất biến: **khởi tạo**, **duy trì** và **kết thúc**. Sau đó giải thích vì sao đầu vào `"10x"` được xem là lỗi hợp đồng thay vì «không chấp nhận do lẻ».

**Gợi ý:** bất biến áp dụng cho các tiền tố hợp lệ trên `{0,1}`. Ký tự `x` không thuộc bảng chữ cái của DFA; hàm xác thực cần từ chối để phân biệt «ngoài miền đầu vào» với «chuỗi hợp lệ không thuộc ngôn ngữ».

## 14. Bảng kiểm khi áp dụng mô hình tính toán

1. **Đề bài:** đầu vào, đầu ra, điều kiện chấp nhận và lỗi đầu vào đã xác định rõ chưa?
2. **Mức trừu tượng:** mô hình lưu đủ trạng thái để quyết định kết quả mà không gánh chi tiết thừa không?
3. **Quy tắc:** phép chuyển, thao tác được phép và điều kiện dừng có mô tả chính xác không?
4. **Tính đúng:** có bất biến, lập luận chứng minh hoặc ca kiểm thử phản ví dụ phù hợp không?
5. **Giới hạn mô hình:** có yêu cầu bộ nhớ, ngăn xếp, trạng thái hoặc khả năng xử lý mà mô hình hiện tại thiếu không?
6. **Độ phức tạp:** đang đếm thao tác và tài nguyên theo giả định chi phí nào; kích thước đầu vào là gì?
7. **Hiện thực:** kiểu dữ liệu, độ chính xác số, thứ tự thực hiện và ranh giới I/O có giữ đúng đặc tả không?
8. **Môi trường:** nếu có đồng thời, mạng hoặc cơ sở dữ liệu, đã xét lỗi và tính nhất quán chưa?
9. **Kiểm chứng:** kết quả trên thiết bị thật có được đối chiếu với đặc tả trừu tượng không?

**Ghi nhớ:** mô hình tính toán trả lời **phép tính có thể được biểu diễn và thực hiện theo những quy tắc nào**; thuật toán cho biết **cách giải** trên mô hình ấy; còn chương trình và phần cứng là **cách hiện thực**. Tách các lớp này cho phép nghiên cứu tính đúng đắn, khả tính và độ phức tạp độc lập với một thiết bị, rồi kiểm tra lại những giả định khi đưa lời giải vào hệ điều hành, mạng, cơ sở dữ liệu và phần cứng thực.
