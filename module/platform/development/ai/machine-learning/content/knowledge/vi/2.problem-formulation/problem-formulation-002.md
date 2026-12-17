# Xác định không gian trạng thái, hành động và điều kiện đạt mục tiêu

## 1. Vì sao cần mô hình hóa bài toán?

Một yêu cầu thực tế như “đưa robot từ cửa kho đến khu đóng gói”, “xếp lịch học để đạt đủ năng lực” hay “tìm quy trình xử lý đơn hàng hợp lệ” chưa đủ để thuật toán tìm kiếm hoặc suy luận xử lý trực tiếp. Ta cần mô tả rõ **hệ thống có thể ở những trạng thái nào, được phép thực hiện hành động nào, và khi nào công việc được coi là hoàn thành**.

Trong học phần **AI_MACHINE_LEARNING**, đây là bước chuyển một vấn đề thực tế thành bài toán có cấu trúc trước khi lựa chọn giải thuật tìm kiếm, suy luận hoặc mô hình học máy. Một biểu diễn sai có thể khiến thuật toán đưa ra lời giải “đúng theo chương trình” nhưng không khả thi trong đời thực; ngược lại, biểu diễn quá chi tiết làm không gian tìm kiếm lớn và tốn tài nguyên.

Sau bài này, người học có thể:

- Xác định biến trạng thái và phạm vi không gian trạng thái dựa trên mục tiêu, các ràng buộc và hành động.
- Đặc tả trạng thái ban đầu, hành động hợp lệ, điều kiện trước/sau và quy tắc chuyển trạng thái.
- Viết điều kiện đạt mục tiêu dưới dạng mệnh đề có thể kiểm tra.
- Phân biệt **đạt mục tiêu**, **đường đi hợp lệ**, **chi phí tối ưu** và **độ an toàn**.
- Nhận biết khi nào cần bổ sung thời gian, tài nguyên hoặc thông tin bất định vào trạng thái; khi nào bài toán cần học từ dữ liệu thay vì chỉ tìm kiếm.

## 2. Khung hình thức của một bài toán tìm kiếm

Một bài toán tìm kiếm trạng thái xác định, quan sát đầy đủ thường được biểu diễn bằng:

**P = (S, s₀, A, T, G, c)**

| Thành phần | Ý nghĩa | Câu hỏi cần trả lời |
| --- | --- | --- |
| **S** — không gian trạng thái | Tập hợp mọi cấu hình có thể được biểu diễn trong mô hình | Hệ thống cần nhớ những thông tin nào để quyết định bước tiếp theo? |
| **s₀** — trạng thái ban đầu | Cấu hình khi bắt đầu giải bài toán, s₀ ∈ S | Bắt đầu ở đâu, với những tài nguyên và điều kiện nào? |
| **A(s)** — hành động hợp lệ | Những hành động có thể thực hiện khi đang ở trạng thái s | Tại trạng thái này được phép làm gì? |
| **T(s, a)** — hàm chuyển trạng thái | Trạng thái sau khi thực hiện hành động a tại s | Hành động này làm điều gì thay đổi? |
| **G** — tập trạng thái đích | Các trạng thái thỏa điều kiện hoàn thành; G ⊆ S | Làm sao kiểm tra đã thành công? |
| **c(s, a, s′)** — chi phí | Giá phải trả để chuyển từ s sang s′ qua a | Cần giảm thời gian, số bước, tiền, năng lượng hay rủi ro? |

Hàm mục tiêu thường viết dưới dạng **goal(s) = true/false**, tương đương kiểm tra **s ∈ G**. Một **kế hoạch** hay **đường đi lời giải** là chuỗi:

**s₀ —a₁→ s₁ —a₂→ … —aₙ→ sₙ**, với mỗi hành động aᵢ hợp lệ tại trạng thái trước đó và **goal(sₙ) = true**.

Cần phân biệt hai câu hỏi: **“Có đến được đích không?”** là bài toán tìm lời giải khả thi; **“Đến đích bằng cách tốt nhất nào?”** là bài toán tối ưu theo hàm chi phí. Chỉ thêm mục tiêu mà không xác định chi phí thì chưa thể kết luận kế hoạch nào là ngắn nhất, rẻ nhất hoặc an toàn nhất.

> Trong các môi trường không chắc chắn, T có thể là phân phối xác suất P(s′ | s, a) thay vì một hàm cho kết quả duy nhất. Nếu không nhìn thấy toàn bộ trạng thái, tác nhân còn cần mô hình quan sát và có thể phải suy luận trên **trạng thái niềm tin** (belief state). Các trường hợp đó mở rộng khung trên, chứ không làm mất đi nhu cầu xác định trạng thái, hành động và mục tiêu.

## 3. Xác định đúng không gian trạng thái

### 3.1. Trạng thái cần chứa những gì?

**Trạng thái** là tập thông tin đủ để xác định hành động nào đang hợp lệ, hệ thống có thể chuyển đi đâu, mất bao nhiêu chi phí và đã đạt mục tiêu hay chưa. Nó không nhất thiết là toàn bộ thông tin mà ta có thể thu thập.

Ví dụ với robot trong kho:

- Nếu robot chỉ cần tìm đường trong bản đồ tĩnh, trạng thái có thể là **(x, y)**.
- Nếu robot có giới hạn năng lượng và cần sạc, phải cân nhắc **(x, y, mức pin)**.
- Nếu phải lấy kiện hàng trước khi giao, cần thêm **đang mang hàng hay chưa** hoặc **tình trạng kiện hàng**.
- Nếu cửa chỉ mở vào một số thời điểm, có thể cần thêm **thời gian** hoặc **pha hoạt động của cửa**.

Để xác định biến, hãy hỏi: **“Có thể tồn tại hai tình huống có cùng những biến đã chọn nhưng dẫn đến các hành động hợp lệ, chi phí, kết quả hoặc điều kiện thành công khác nhau không?”** Nếu có, biểu diễn trạng thái còn thiếu thông tin quan trọng.

Đây là trực giác của **tính Markov**: khi đã biết trạng thái hiện tại và hành động, lịch sử trước đó không cần thiết để xác định quy luật chuyển tiếp trong mô hình. Chẳng hạn, lưu vị trí mà bỏ qua mức pin không đủ nếu việc di chuyển tiếp phụ thuộc vào mức pin.

### 3.2. Chọn độ chi tiết phù hợp

Không gian trạng thái phải đủ chi tiết để đúng về mặt nghiệp vụ, nhưng tránh thêm biến không ảnh hưởng quyết định. Có ba mức thường gặp:

| Biểu diễn | Ví dụ | Hệ quả |
| --- | --- | --- |
| Quá thô | Chỉ lưu vị trí dù robot có thể hết pin | Có thể sinh kế hoạch không thực hiện được |
| Phù hợp | Lưu vị trí và pin khi pin quyết định bước di chuyển | Mô hình đúng các ràng buộc thiết yếu |
| Quá chi tiết | Lưu màu sơn robot, tên kỹ thuật viên dù không ảnh hưởng nhiệm vụ | Tăng số trạng thái hoặc độ phức tạp triển khai mà không cải thiện quyết định |

**Không gian trạng thái** và **tập trạng thái có thể đi tới** không đồng nghĩa. Ta có thể định nghĩa S là mọi tổ hợp hợp lệ về mặt cú pháp, nhưng từ s₀ chỉ tới được một phần của S vì các tiền điều kiện và vật cản. Khi tìm kiếm, thường chỉ cần sinh các trạng thái có thể đi tới theo hành động thay vì liệt kê toàn bộ S.

Với trạng thái liên tục (tọa độ thực, nhiệt độ, vận tốc), S có thể vô hạn. Khi đó có thể dùng rời rạc hóa, quy hoạch liên tục, tối ưu hóa hoặc mô hình động lực học phù hợp; không nên tự giả định rằng mọi bài toán đều là đồ thị hữu hạn.

## 4. Đặc tả hành động và phép chuyển trạng thái

Mỗi hành động nên được mô tả qua bốn phần:

1. **Tên và tham số**: ví dụ *di_chuyển(phải)*, *nhặt_hàng(kiện_12)*.
2. **Tiền điều kiện (precondition)**: điều gì phải đúng trước khi hành động được phép thực hiện.
3. **Hiệu ứng (effect)**: biến trạng thái nào thay đổi sau hành động.
4. **Chi phí và ràng buộc**: hành động tốn gì; điều gì bắt buộc vẫn phải đúng.

Ví dụ, khi có pin, hành động *di chuyển sang phải* có thể được quy định:

- Tiền điều kiện: ô bên phải nằm trong bản đồ, không bị chặn và pin ≥ 1.
- Hiệu ứng: x tăng 1; mức pin giảm 1; những biến khác giữ nguyên.
- Chi phí: 1 đơn vị năng lượng và/hoặc 1 bước.
- Bất biến: robot không ở ngoài bản đồ, không đi vào ô cấm, pin không âm.

Với một mô hình xác định, **T(s, a)** phải cho kết quả rõ ràng cho mọi hành động **a ∈ A(s)**. Có thể chọn quy ước “hành động không hợp lệ thì không được sinh” thay vì cho phép robot thử đi xuyên tường rồi đứng nguyên tại chỗ; điều quan trọng là chọn một quy ước nhất quán để thuật toán và chi phí không hiểu khác nhau.

Trong môi trường thực tế, hành động còn có thể **thất bại**: robot ra lệnh tiến lên nhưng bánh xe trượt. Khi đó kết quả có thể là một trong nhiều trạng thái với các xác suất khác nhau; mô hình cần phản ánh mức bất định đó nếu nó ảnh hưởng quyết định.

## 5. Ví dụ xuyên suốt: robot tìm đường trong kho

### 5.1. Chuyển yêu cầu tự nhiên thành dữ kiện

Giả sử nhà kho có bản đồ ô vuông gồm **4 cột × 3 hàng**. Robot đứng ở **(1, 1)**, cần đến **(4, 3)**. Ô **(2, 2)** là vật cản. Mỗi lần robot đi được đúng một ô theo bốn hướng, không đi chéo; mỗi lần di chuyển có chi phí bằng 1. Chưa xét pin, thời gian, đơn hàng hay vật cản chuyển động.

~~~text
         x=1  x=2  x=3  x=4
y=3       .    .    .    G
y=2       .    #    .    .
y=1       S    .    .    .

S: vị trí xuất phát; G: đích; #: ô cấm; .: ô được đi
~~~

Ta có biểu diễn sau:

| Thành phần | Giá trị của ví dụ |
| --- | --- |
| Không gian trạng thái S | Các tọa độ nguyên (x, y) thỏa 1 ≤ x ≤ 4, 1 ≤ y ≤ 3 và (x, y) ≠ (2, 2); tổng cộng **11 ô hợp lệ** |
| Trạng thái đầu s₀ | (1, 1) |
| Hành động | *phải* (+1, 0), *trái* (−1, 0), *lên* (0, +1), *xuống* (0, −1) |
| Điều kiện thực hiện | Ô mới phải nằm trong S |
| Chuyển trạng thái | T((x, y), (dx, dy)) = (x + dx, y + dy), khi ô mới hợp lệ |
| Điều kiện đích | **goal((x, y)) ⇔ (x, y) = (4, 3)** |
| Chi phí | c = 1 cho mỗi lần đi hợp lệ |

Một lời giải là:

**(1, 1) → (2, 1) → (3, 1) → (4, 1) → (4, 2) → (4, 3)**

Đường này có **5 bước**, không chạm vật cản và thỏa điều kiện đích. Vì khoảng cách Manhattan giữa đầu và đích là **|4 − 1| + |3 − 1| = 5**, không đường đi bốn hướng nào có thể ít hơn 5 bước. Ta đã tìm được một đường đi tối ưu theo **số bước**, với giả định mỗi bước có cùng chi phí.

### 5.2. Cài đặt tìm kiếm theo chiều rộng (BFS)

Khi các cạnh có chi phí bằng nhau và số trạng thái hữu hạn, **BFS** có thể tìm một đường đi ngắn nhất theo số bước. Mã Python sau thể hiện đúng mô hình vừa định nghĩa:

~~~python
from collections import deque

WIDTH, HEIGHT = 4, 3
BLOCKED = {(2, 2)}
START = (1, 1)
GOAL = (4, 3)

DIRECTIONS = (
    (1, 0),   # phải
    (0, 1),   # lên
    (-1, 0),  # trái
    (0, -1),  # xuống
)

def valid(position):
    x, y = position
    return (
        1 <= x <= WIDTH
        and 1 <= y <= HEIGHT
        and position not in BLOCKED
    )

def successors(state):
    x, y = state
    for dx, dy in DIRECTIONS:
        next_state = (x + dx, y + dy)
        if valid(next_state):
            yield next_state

def bfs(start, goal):
    if not valid(start) or not valid(goal):
        return None

    queue = deque([start])
    parent = {start: None}

    while queue:
        current = queue.popleft()
        if current == goal:
            path = []
            while current is not None:
                path.append(current)
                current = parent[current]
            return list(reversed(path))

        for next_state in successors(current):
            if next_state not in parent:
                parent[next_state] = current
                queue.append(next_state)

    return None  # Không có đường đi tới đích

path = bfs(START, GOAL)
print(path)
print("Số bước:", len(path) - 1 if path else None)
~~~

Với thứ tự xét hướng trong mã, đường đi thu được là:

~~~text
[(1, 1), (2, 1), (3, 1), (4, 1), (4, 2), (4, 3)]
Số bước: 5
~~~

Chú ý ba điểm:

- Hàm **valid** thực thi ràng buộc miền trạng thái; **successors** thực thi tập hành động hợp lệ và phép chuyển; phép so sánh với **GOAL** thực thi điều kiện đích.
- Tập **parent** đồng thời giúp khôi phục đường đi và tránh duyệt lặp vô hạn trong đồ thị có chu trình.
- Nếu mỗi hành động có chi phí khác nhau, BFS không còn bảo đảm tối ưu theo tổng chi phí; lúc đó cân nhắc **Dijkstra** hoặc **A*** với heuristic phù hợp.

### 5.3. Thay yêu cầu thì mô hình phải thay

Cùng bản đồ trên, xét ba thay đổi:

**Giới hạn pin:** Robot chỉ có 4 đơn vị pin, mỗi bước tốn 1 và không có chỗ sạc. Trạng thái nên là **(x, y, pin)**, hành động di chuyển đòi hỏi **pin ≥ 1**, trạng thái sau có **pin mới = pin cũ − 1**. Vì cần ít nhất 5 bước, **không tồn tại lời giải** với pin ban đầu bằng 4. Nếu chỉ giữ trạng thái (x, y), thuật toán có thể báo có đường đi dù robot thực tế không hoàn thành được.

**Cần giao một kiện hàng:** Robot phải nhặt kiện hàng trước khi đến đích. Khi đó chỉ kiểm tra vị trí đích là chưa đủ. Có thể dùng trạng thái **(x, y, đã_nhặt, đã_giao)**, với hành động *nhặt* và *giao* có tiền điều kiện thích hợp; mục tiêu là **đã_giao = true**. Những trạng thái có cùng tọa độ nhưng khác tình trạng hàng không thể xem là tương đương.

**Ô cấm thay đổi theo thời gian:** Nếu một lối đi đóng vào giờ nhất định, vị trí đơn thuần có thể không đủ. Cần bổ sung thời gian hoặc pha đóng/mở vào trạng thái, hoặc mô hình hóa lịch thay đổi thông qua quan sát khi ra quyết định.

Điểm cốt lõi: **trạng thái không được chọn theo thói quen; nó phải được suy ra từ mục tiêu, điều kiện hành động và những yếu tố có thể làm thay đổi kết quả.**

## 6. Viết điều kiện đạt mục tiêu chính xác

Một điều kiện đích tốt nên **cụ thể, đo được từ trạng thái, không mâu thuẫn với ràng buộc và không phụ thuộc vào phán đoán mơ hồ**.

| Yêu cầu đời thực | Điều kiện đích quá mơ hồ | Điều kiện đích có thể kiểm tra |
| --- | --- | --- |
| Robot đến điểm nhận hàng | “Đến gần nơi nhận” | tọa_độ = (4, 3) |
| Hoàn tất một đơn giao hàng | “Giao hàng xong” nhưng không định nghĩa “xong” | đơn_hàng.đã_giao = true **và** có xác nhận hợp lệ |
| Hoàn thành lộ trình học | “Đã học đủ” | mọi kỹ năng bắt buộc đạt ngưỡng đánh giá đã quy định |
| Hoàn thành lịch xử lý công việc | “Lịch tốt” | tất cả nhiệm vụ đã xếp, không trùng tài nguyên, trước hạn cuối |

Cần tách ba lớp:

- **Điều kiện đích:** Những điều kiện bắt buộc đúng ở trạng thái kết thúc. Ví dụ, đơn đã giao và được xác nhận.
- **Ràng buộc cứng:** Điều không được vi phạm trong **toàn bộ đường đi**. Ví dụ, không đi vào vùng cấm, không dùng tài nguyên quá khả năng.
- **Tiêu chí tối ưu:** Đại lượng cần giảm hoặc tăng giữa các lời giải hợp lệ. Ví dụ, thời gian ít nhất hoặc tỷ lệ thành công cao nhất.

Đạt đích không có nghĩa là mọi đường đến đích đều hợp lệ. Ví dụ, một robot đến đúng tọa độ nhưng đi xuyên qua vùng nguy hiểm thì không giải đúng bài toán có ràng buộc an toàn. Tương tự, một kế hoạch hợp lệ chưa chắc tối ưu theo chi phí.

Nếu có nhiều đích chấp nhận được, có thể định nghĩa **G bằng tập các trạng thái** thỏa mệnh đề, không bắt buộc chỉ có một tọa độ hoặc một cấu hình cuối. Với mục tiêu phức hợp, nên chỉ rõ toán tử **VÀ**, **HOẶC** và các ngưỡng: “hoàn thành A và B”, “chọn một trong C hoặc D”, “điểm năng lực ≥ 80/100”.

## 7. Liên hệ giữa tìm kiếm, suy luận và học máy

Phạm vi **AI_MACHINE_LEARNING** bao gồm chuyển bài toán thực tế thành bài toán **tìm kiếm, suy luận hoặc học máy**, sau đó chuẩn bị dữ liệu, xây dựng đặc trưng, so sánh mô hình và đánh giá khả năng khái quát hóa. Ba hướng tiếp cận có quan hệ với nhau nhưng không nên gán cùng một cấu trúc một cách máy móc.

| Dạng bài toán | Câu hỏi trung tâm | Biểu diễn thường dùng |
| --- | --- | --- |
| **Tìm kiếm/lập kế hoạch** | Phải làm chuỗi hành động nào để đến mục tiêu? | S, s₀, A, T, G, c |
| **Suy luận** | Điều gì đúng hoặc có khả năng đúng từ các sự kiện và quy tắc? | Sự kiện, luật, biến ẩn, ràng buộc hoặc xác suất |
| **Học có giám sát** | Từ dữ liệu đầu vào x, dự đoán nhãn/giá trị y thế nào? | Tập dữ liệu (x, y), đặc trưng, mô hình, hàm mất mát, cách đánh giá |
| **Học tăng cường** | Chính sách chọn hành động nào để tối ưu kết quả tích lũy? | Trạng thái/quan sát, hành động, chuyển trạng thái, phần thưởng, chính sách |

Ví dụ, **dự đoán đơn hàng có trễ hạn hay không** từ lịch sử đơn hàng là bài toán phân loại có giám sát: cần xác định biến mục tiêu (nhãn trễ hạn), thời điểm dự báo và những đặc trưng hợp lệ tại thời điểm đó. Ta **không cần** cố tạo bốn hành động đi lại trên đồ thị. Ngược lại, **quyết định thứ tự xử lý đơn hàng** với giới hạn nhân sự, thời gian và mức ưu tiên có thể là bài toán tìm kiếm/tối ưu với trạng thái thể hiện những việc đã làm và tài nguyên còn lại.

Có thể kết hợp hai phương pháp: mô hình học máy dự đoán **thời gian hoặc rủi ro** của từng hành động từ dữ liệu; bộ lập kế hoạch sau đó dùng những dự đoán ấy làm chi phí hoặc mô hình chuyển tiếp để chọn chuỗi hành động. Lúc này phải đánh giá **cả sai số dự đoán trên dữ liệu chưa thấy** lẫn **tính hợp lệ và chất lượng của kế hoạch** tạo ra. Không nên dùng dữ liệu tương lai làm đặc trưng tại thời điểm quyết định vì sẽ gây **rò rỉ dữ liệu (data leakage)**.

Trong bài toán học tăng cường, “đạt trạng thái đích” và “tối đa hóa tổng phần thưởng” cũng khác nhau: tác nhân có thể phải cân bằng tiến độ, năng lượng, an toàn và rủi ro qua nhiều bước. Nếu yêu cầu phải đạt đích bằng mọi giá, không nên chỉ dùng một phần thưởng mơ hồ rồi mặc nhiên coi mọi chính sách tối đa thưởng đều bảo đảm ràng buộc cứng.

## 8. Quy trình xây dựng một mô hình trạng thái

Khi nhận một yêu cầu mới, có thể làm theo trình tự sau:

1. **Phát biểu kết quả mong muốn.** Viết một câu về điều kiện hoàn tất và ai xác nhận kết quả. Tránh bắt đầu bằng tên thuật toán.
2. **Xác định phạm vi và giả định.** Hệ thống nào nằm trong mô hình; dữ liệu nào biết chắc; điều kiện nào thay đổi; thời điểm nào đang xét.
3. **Liệt kê biến trạng thái ứng viên.** Bắt đầu từ các yếu tố ảnh hưởng đến hành động, chuyển tiếp, chi phí, an toàn và mục tiêu. Loại biến không cần thiết, bổ sung biến còn thiếu.
4. **Ghi trạng thái đầu và miền giá trị.** Nêu kiểu dữ liệu, đơn vị, giới hạn, trạng thái chưa biết và những kết hợp bất hợp lệ.
5. **Đặc tả từng hành động.** Ghi tiền điều kiện, tác động, chi phí, kết quả thất bại và ràng buộc bất biến.
6. **Viết điều kiện đích dưới dạng phép kiểm tra.** Có thể dùng mệnh đề logic, ngưỡng số hoặc tập các trạng thái hợp lệ.
7. **Kiểm tra mô hình bằng tình huống nhỏ.** Tự thực hiện vài bước, thử hành động bất hợp lệ, thử trường hợp không có lời giải và xác minh thuật toán không tự “tạo” khả năng ngoài đời thực.
8. **Chọn phương pháp giải và thước đo.** BFS cho đồ thị hữu hạn cùng chi phí; Dijkstra/A* cho đường đi có chi phí; CSP/SAT cho ràng buộc; mô hình xác suất hoặc học máy khi cần suy luận/dự đoán từ dữ liệu. Chọn cách đánh giá đúng với bài toán.

Một mẫu ngắn có thể điền khi phân tích yêu cầu:

~~~text
Mô tả nghiệp vụ:
Trạng thái s = (...):
Miền giá trị / bất biến:
Trạng thái ban đầu s0 = (...):
Hành động a:
  - Tiền điều kiện:
  - Hiệu ứng / chuyển tiếp:
  - Chi phí hoặc độ bất định:
Điều kiện đích goal(s):
Ràng buộc cứng trên toàn đường đi:
Tiêu chí tối ưu:
Giả định và dữ liệu cần kiểm chứng:
Trường hợp thử: hợp lệ / bất hợp lệ / không thể đạt đích
~~~

## 9. Những lỗi thường gặp và cách phát hiện

| Lỗi | Dấu hiệu | Cách kiểm tra/sửa |
| --- | --- | --- |
| Thiếu biến trạng thái | Cùng một trạng thái được lưu nhưng có lúc hành động được, lúc không | So sánh hai lịch sử dẫn tới cùng trạng thái; thêm biến về pin, hàng, thời gian, tài nguyên nếu cần |
| Trạng thái quá lớn | Số tổ hợp tăng nhanh, nhiều biến không ảnh hưởng quyết định | Kiểm tra xem bỏ biến có thay đổi A, T, G hoặc c hay không |
| Định nghĩa hành động mơ hồ | Bước chuyển “tự động” vượt chướng ngại hay vi phạm tiền điều kiện | Viết rõ tiền điều kiện và hiệu ứng; thử ở biên |
| Điều kiện đích chưa đủ | Hệ thống tuyên bố thành công khi chưa giao hàng/xác nhận | Tách mục tiêu nghiệp vụ thành các mệnh đề kiểm tra được |
| Nhầm mục tiêu với chi phí | Chọn bất kỳ đường đi hợp lệ rồi kết luận “tối ưu” | Nêu hàm chi phí và dùng thuật toán phù hợp |
| Bỏ qua đường đi không hợp lệ | Kết quả cuối đạt yêu cầu nhưng có bước vi phạm an toàn | Kiểm tra bất biến tại mọi trạng thái, không chỉ trạng thái cuối |
| Giả định hoàn toàn xác định | Cùng hành động ngoài đời cho nhiều kết quả khác nhau | Xác minh quy luật chuyển; bổ sung bất định hoặc quan sát nếu cần |
| Đánh giá sai bài toán học máy | Chỉ báo độ chính xác trên tập huấn luyện | Dùng tập đánh giá độc lập và kiểm tra dữ liệu rò rỉ, phân phối thay đổi |

## 10. Bài tập tự luyện và phần tự đối chiếu

### Bài tập

**Bài 1 — Pin có giới hạn.** Dùng bản đồ 4 × 3 ở mục 5, robot có pin ban đầu 4, mỗi bước tiêu hao 1 đơn vị và không sạc. (a) Hãy đề xuất dạng trạng thái mới. (b) Viết tiền điều kiện của hành động di chuyển. (c) Có đường đi hợp lệ đến đích không? Giải thích.

**Bài 2 — Nhặt hàng rồi giao.** Robot phải đến ô (3, 1) để nhặt một kiện hàng trước khi giao tại (4, 3). Hãy bổ sung biến trạng thái, hành động *nhặt*, điều kiện cho phép giao và điều kiện đích. Chỉ dùng tọa độ (x, y) có đủ không?

**Bài 3 — Chọn dạng bài toán.** Một hệ thống có hai yêu cầu: (a) từ thông tin hiện tại dự đoán đơn hàng nào có nguy cơ trễ hạn; (b) dùng số nhân sự và các đơn cần xử lý để chọn lịch thực hiện không vi phạm thời hạn. Với mỗi yêu cầu, đề xuất cách mô hình hóa chính và nêu một tiêu chí đánh giá.

### Tự đối chiếu

**Bài 1:** Trạng thái phù hợp là **(x, y, pin)**, với pin nguyên không âm. Di chuyển được nếu ô kế hợp lệ **và pin ≥ 1**; sau bước đi pin giảm 1. Khoảng cách ít nhất từ (1, 1) đến (4, 3) là 5 bước, nên **không thể tới đích với 4 pin**, dù có thể tìm được một đường hình học trên bản đồ.

**Bài 2:** Có thể dùng **(x, y, đang_mang_hàng, đã_giao)**; ban đầu hai cờ đều false. Hành động *nhặt* yêu cầu robot ở (3, 1) và chưa mang hàng; hiệu ứng là *đang_mang_hàng = true*. Hành động *giao* chỉ được phép khi ở (4, 3) và đang mang hàng; hiệu ứng là *đã_giao = true*. Đích là **đã_giao = true**. Chỉ dùng (x, y) không phân biệt được robot đã nhặt kiện hàng hay chưa.

**Bài 3:** (a) Phân loại có giám sát: xác định nhãn trễ hạn, tập đặc trưng có sẵn **trước thời điểm dự báo**, và dùng precision/recall hoặc thước đo thích hợp cho phân bố nhãn. (b) Lập lịch/tìm kiếm thỏa ràng buộc: trạng thái gồm tiến độ nhiệm vụ, thời gian và nhân sự còn khả dụng; hành động là phân công/thực hiện; mục tiêu là xử lý xong các đơn hợp lệ. Có thể đánh giá tỷ lệ đơn đúng hạn, tổng trễ hạn hoặc chi phí nguồn lực.

## 11. Ghi nhớ

Một mô hình tốt cho phép ta trả lời chính xác bốn câu hỏi: **Đang ở đâu? Có thể làm gì? Hành động thay đổi điều gì? Khi nào đã hoàn thành?** Sau đó mới hỏi thêm **Làm thế nào với chi phí hoặc rủi ro tốt nhất?**

Hãy luôn kiểm tra sự nhất quán giữa **S, s₀, A, T, G và c** trên một tình huống nhỏ trước khi đưa dữ liệu lớn hoặc thuật toán phức tạp vào hệ thống. Mức độ chi tiết của trạng thái phải được quyết định bởi nghiệp vụ; điều kiện đích phải đo được; và phương pháp tìm kiếm, suy luận hay học máy phải phù hợp với loại câu hỏi thực sự cần giải.
