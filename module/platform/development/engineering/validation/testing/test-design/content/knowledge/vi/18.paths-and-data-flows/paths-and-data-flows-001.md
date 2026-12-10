# Mô hình control-flow graph và đường đi qua chương trình

Khi kiểm thử một hàm, chỉ biết đầu vào và kết quả cuối đôi khi chưa đủ để hiểu chương trình đã đi qua những hướng xử lý nào. Hai test có thể trả về cùng một kết quả nhưng đi qua các nhánh khác nhau; ngược lại, một test có thể chạy nhiều dòng mã nhưng vẫn bỏ sót một đường đi quan trọng. **Control-flow graph (CFG, đồ thị luồng điều khiển)** biểu diễn các điểm xử lý và cách chương trình chuyển từ điểm này sang điểm khác. Từ CFG, người thiết kế có thể xác định đường đi, tìm nhánh chưa được kiểm tra và tạo dữ liệu để kích hoạt những luồng cần thiết.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, CFG là công cụ mô hình hóa cấu trúc thực thi để chuyển mã nguồn hoặc thuật toán thành test path có thể truy vết. Người thiết kế cần nhận diện node, edge, điểm quyết định, vòng lặp, điểm vào/ra và các đường đi khả thi. Mỗi đường đi cần được gắn với tiền điều kiện, dữ liệu đầu vào, kết quả mong đợi và bằng chứng thực thi. CFG giúp nhìn thấy cấu trúc điều khiển, còn yêu cầu nghiệp vụ vẫn là nguồn xác định hành vi đúng.

## 1. Control-flow graph là gì?

CFG là một đồ thị có hướng:

\[
G = (V, E)
\]

Trong đó:

- \(V\) là tập các node biểu diễn điểm xử lý hoặc khối lệnh.
- \(E\) là tập các edge biểu diễn khả năng chuyển điều khiển từ node này sang node khác.
- Mỗi edge có hướng từ node nguồn đến node đích.
- Đồ thị thường có một node entry và một node exit cho phạm vi đang phân tích.

Một chương trình thực thi bằng cách đi từ entry qua một chuỗi node theo các edge hợp lệ cho đến khi kết thúc hoặc thoát khỏi phạm vi. Các điều kiện tại node quyết định chọn edge tiếp theo.

### 1.1. Node và edge

**Node** có thể đại diện cho:

- Một basic block gồm các câu lệnh chạy tuần tự.
- Một biểu thức điều kiện hoặc điểm rẽ.
- Điểm bắt đầu hoặc kết thúc.
- Điểm gọi hàm hoặc điểm nhận kết quả nếu mô hình được chi tiết hóa.
- Điểm bắt đầu/kết thúc xử lý ngoại lệ theo phạm vi mô hình.

**Edge** biểu diễn một chuyển tiếp điều khiển có thể xảy ra, chẳng hạn:

- Đi tiếp sau một câu lệnh.
- Nhánh true hoặc false của if.
- Một case hoặc default của switch.
- Đi từ cuối vòng lặp quay lại điều kiện.
- Thoát vòng lặp.
- Nhảy do break hoặc continue.
- Chuyển sang catch khi có exception.

Node và edge cần được đặt tên ổn định để liên kết với test case và báo cáo coverage.

### 1.2. Entry và exit

Entry là điểm bắt đầu của luồng trong phạm vi được mô hình hóa. Exit là điểm kết thúc của luồng đó.

Với một hàm đơn giản, có thể dùng một entry và một exit logic duy nhất. Trong mã thực tế có thể có nhiều return, throw hoặc điểm kết thúc. Khi cần phân tích thống nhất, có thể thêm một exit tổng hợp và nối các điểm kết thúc về node này.

Việc chuẩn hóa entry/exit giúp so sánh đường đi và tính độ phức tạp chu trình nhất quán. Tuy nhiên, phải giữ các điểm return hoặc throw riêng trong phần mô tả hành vi nếu chúng có ý nghĩa nghiệp vụ khác nhau.

### 1.3. CFG khác với flowchart và sequence diagram

| Mô hình | Tập trung vào | Dùng khi |
|---|---|---|
| Flowchart | Các bước nghiệp vụ hoặc quy trình ở mức khái quát | Trao đổi quy trình với người dùng và stakeholder |
| CFG | Node lệnh và cạnh chuyển điều khiển trong chương trình | Thiết kế kiểm thử cấu trúc, nhánh và đường đi |
| Sequence diagram | Thứ tự thông điệp giữa các tác nhân hoặc hệ thống | Kiểm tra tương tác giữa nhiều thành phần |
| State machine | Trạng thái và chuyển trạng thái của một đối tượng | Kiểm tra vòng đời, sự kiện và trạng thái hợp lệ |
| Data-flow model | Nơi dữ liệu được định nghĩa, sử dụng và truyền đi | Kiểm tra định nghĩa, sử dụng và luồng dữ liệu |

Các mô hình có thể bổ sung cho nhau. CFG cho biết chương trình có thể đi qua những node nào; sequence diagram cho biết các thành phần trao đổi ra sao; state machine mô tả trạng thái nghiệp vụ. Không nên dùng CFG để thay thế các mô hình này khi mục tiêu kiểm thử khác nhau.

## 2. Basic block và cách chia node

Một **basic block (khối lệnh cơ bản)** là chuỗi lệnh liên tiếp có một điểm vào và một điểm ra, không có điểm rẽ vào giữa và không có điểm rẽ ra ngoại trừ ở cuối khối. Khi đã vào block, các câu lệnh trong block chạy theo thứ tự.

Ví dụ:

~~~javascript
function calculateFee(total) {
  const tax = total * 0.08;
  const subtotal = total + tax;

  if (subtotal >= 1000000) {
    return 0;
  }

  return 30000;
}
~~~

Có thể chia thành các block:

- B0: nhận total, tính tax và subtotal.
- B1: kiểm tra subtotal có từ 1.000.000 trở lên không.
- B2: trả phí 0.
- B3: trả phí 30.000.
- B4: exit.

B0 là block tuần tự. B1 là node quyết định. B2 và B3 là hai hướng xử lý khác nhau.

### 2.1. Vì sao nên dùng basic block?

Nếu mỗi câu lệnh được vẽ thành một node, CFG có thể rất lớn và khó đọc. Gom các câu lệnh tuần tự thành basic block giúp:

- Nhìn rõ điểm rẽ và điểm hợp luồng.
- Giảm số node mà vẫn giữ cấu trúc điều khiển.
- Liên kết node với đoạn mã cụ thể.
- Dễ xác định test nào đi qua block nào.

Khi cần phân tích lỗi ở một câu lệnh riêng, có thể mở rộng block thành các node nhỏ hơn. Mức chi tiết phải phù hợp với mục tiêu kiểm thử.

### 2.2. Điểm bắt đầu và kết thúc của basic block

Một lệnh thường bắt đầu basic block mới khi:

- Nó là entry hoặc là đích của một jump.
- Nó đứng ngay sau một jump hoặc lệnh rẽ nhánh.
- Nó là điểm hợp luồng sau nhiều nhánh.
- Nó bắt đầu một vùng xử lý riêng cần mô hình hóa.

Một basic block kết thúc khi điều khiển có thể rẽ sang nhiều hướng hoặc chuyển đến block khác. Cách xác định chính xác phụ thuộc ngôn ngữ và biểu diễn trung gian mà công cụ sử dụng.

## 3. Dựng CFG từ mã nguồn

Quy trình dựng CFG nên bắt đầu từ một phạm vi nhỏ như một hàm hoặc phương thức. Sau đó mở rộng sang các lời gọi và dependency nếu mục tiêu cần kiểm tra luồng xuyên thành phần.

### 3.1. Quy trình cơ bản

1. Xác định hàm hoặc đoạn chương trình cần kiểm tra.
2. Xác định entry và các điểm kết thúc.
3. Chia mã thành basic block.
4. Đánh dấu các node quyết định.
5. Nối edge theo khả năng chuyển điều khiển.
6. Ghi nhãn edge true/false, case, default, loop-back hoặc exception nếu có.
7. Kiểm tra mọi đường ra từ node đều được mô hình hóa.
8. Đối chiếu CFG với mã nguồn và yêu cầu liên quan.

Không nên tự suy đoán một edge chỉ vì nó có vẻ hợp lý. Edge phải xuất phát từ cấu trúc mã hoặc hành vi đã được xác nhận.

### 3.2. Ví dụ if/else

Mã:

~~~javascript
function getAccess(user) {
  if (user.isActive) {
    return "ALLOW";
  } else {
    return "DENY";
  }
}
~~~

CFG:

~~~mermaid
flowchart TD
    E([Entry]) --> B0["B0: Nhận user"]
    B0 --> D1{"D1: user.isActive?"}
    D1 -->|True| B1["B1: return ALLOW"]
    D1 -->|False| B2["B2: return DENY"]
    B1 --> X([Exit])
    B2 --> X
~~~

Các node và edge:

| ID | Loại | Ý nghĩa |
|---|---|---|
| E | Entry | Bắt đầu hàm |
| B0 | Basic block | Nhận user |
| D1 | Decision | Kiểm tra isActive |
| B1 | Basic block | Trả ALLOW |
| B2 | Basic block | Trả DENY |
| X | Exit | Kết thúc hàm |
| D1 → B1 | Edge True | Điều kiện đúng |
| D1 → B2 | Edge False | Điều kiện sai |

Hai đường đi từ entry đến exit là:

- E → B0 → D1 → B1 → X.
- E → B0 → D1 → B2 → X.

Test cần tạo user đang hoạt động và user không hoạt động, sau đó xác minh kết quả. Chỉ test một trường hợp sẽ bỏ sót một trong hai đường đi.

### 3.3. Điểm hợp luồng

Trong một số hàm, các nhánh không return ngay mà cùng tiếp tục ở một điểm hợp luồng.

~~~javascript
function getLabel(isPremium) {
  let label;

  if (isPremium) {
    label = "PREMIUM";
  } else {
    label = "STANDARD";
  }

  return label;
}
~~~

CFG:

~~~mermaid
flowchart TD
    E([Entry]) --> D{"isPremium?"}
    D -->|True| T["Gán PREMIUM"]
    D -->|False| F["Gán STANDARD"]
    T --> M["Điểm hợp luồng"]
    F --> M
    M --> R["return label"]
    R --> X([Exit])
~~~

Điểm hợp luồng nhận điều khiển từ hai nhánh. Test cần xác minh giá trị được gán ở mỗi nhánh và giá trị được trả sau khi hợp luồng.

## 4. Mô hình hóa nhiều điều kiện và nhánh

Một node quyết định có thể có nhiều điều kiện thành phần. CFG thể hiện hướng đi tổng thể, còn condition coverage hoặc MC/DC được dùng để kiểm tra sâu hơn các điều kiện thành phần.

### 4.1. Biểu thức AND

~~~javascript
function canSubmit(user, form) {
  if (user.isActive && form.isComplete) {
    return "SUBMITTED";
  }
  return "REJECTED";
}
~~~

Với cách mô hình hóa decision tổng thể, node D có hai edge:

- True khi cả hai điều kiện đều đúng.
- False khi ít nhất một điều kiện sai.

CFG có thể có một node quyết định cho toàn bộ biểu thức. Để thiết kế test theo C/DC hoặc MC/DC, cần phân tích riêng user.isActive và form.isComplete.

### 4.2. Short-circuit ảnh hưởng đường đi thực thi

Với toán tử AND, nếu điều kiện đầu false, điều kiện sau có thể không được đánh giá. Với OR, nếu điều kiện đầu true, điều kiện sau có thể không được đánh giá.

Điều này có ý nghĩa khi điều kiện sau gọi hàm, truy cập dữ liệu hoặc có tác dụng phụ. Test phải phân biệt condition false với condition không được đánh giá. CFG ở mức quyết định tổng thể có thể không thể hiện đủ chi tiết đó; hãy mở rộng mô hình nếu cần kiểm tra việc đánh giá từng condition.

### 4.3. Decision lồng nhau

~~~javascript
function approve(user, request) {
  if (user.isActive) {
    if (user.role === "MANAGER") {
      if (request.amount <= user.limit) {
        return "APPROVED";
      }
    }
  }
  return "REJECTED";
}
~~~

Có ba node quyết định D1, D2 và D3. Để tới D3, test phải thỏa D1 và D2. Một test có request.amount hợp lệ nhưng user.isActive false sẽ không đi tới D3.

Bảng đường đi:

| Test path | D1 | D2 | D3 | Kết quả |
|---|---|---|---|---|
| P1 | False | Không tới | Không tới | REJECTED |
| P2 | True | False | Không tới | REJECTED |
| P3 | True | True | True | APPROVED |
| P4 | True | True | False | REJECTED |

Các giá trị “Không tới” là decision chưa được đánh giá trong đường đi đó, không phải kết quả false.

## 5. Vòng lặp trong CFG

Vòng lặp tạo edge quay lại một node đã được đi qua. Vì có thể lặp nhiều lần, số đường đi có thể tăng rất nhanh hoặc vô hạn.

### 5.1. Vòng lặp while

~~~javascript
function sumPositive(values) {
  let total = 0;
  let index = 0;

  while (index < values.length) {
    if (values[index] > 0) {
      total += values[index];
    }
    index += 1;
  }

  return total;
}
~~~

CFG khái quát:

~~~mermaid
flowchart TD
    E([Entry]) --> I["Khởi tạo total và index"]
    I --> W{"index < length?"}
    W -->|False| R["return total"]
    W -->|True| P{"values[index] > 0?"}
    P -->|True| A["Cộng giá trị vào total"]
    P -->|False| S["Bỏ qua phần tử"]
    A --> N["Tăng index"]
    S --> N
    N --> W
    R --> X([Exit])
~~~

Các edge quan trọng:

- W true: vào thân vòng lặp.
- W false: thoát vòng lặp.
- P true: cộng phần tử.
- P false: bỏ qua phần tử.
- N → W: quay lại điều kiện vòng lặp.

### 5.2. Số lần lặp và test cần thiết

Với vòng lặp, cần chọn số lần lặp đại diện theo yêu cầu và rủi ro:

- 0 lần: danh sách rỗng hoặc điều kiện ban đầu false.
- 1 lần: chỉ có một phần tử.
- Nhiều lần: kiểm tra đường quay lại.
- Đạt giới hạn: nếu vòng lặp có số lần tối đa.
- Vượt giới hạn: nếu hệ thống phải từ chối hoặc dừng an toàn.

Với ví dụ sumPositive, các test nên bao gồm:

| Test ID | Input | Đường đi cần kiểm tra | Expected result |
|---|---|---|---|
| TC-LOOP-01 | [] | Điều kiện while false ngay | 0 |
| TC-LOOP-02 | [5] | Vào loop, nhánh positive true, thoát | 5 |
| TC-LOOP-03 | [-2] | Vào loop, nhánh positive false, thoát | 0 |
| TC-LOOP-04 | [5, -2, 3] | Lặp nhiều lần, cả nhánh true và false | 8 |

Các test này kiểm tra node và edge quan trọng. Chúng không bao phủ mọi số lần lặp có thể có.

### 5.3. Vòng lặp lồng nhau

Với hai vòng lặp lồng nhau, số tổ hợp số lần lặp có thể rất lớn. Ví dụ vòng ngoài có N lần và vòng trong có M lần, tổng số lần thực thi thân trong có thể là N × M.

Không nên cố kiểm tra mọi số lần lặp nếu miền không giới hạn. Chọn các trường hợp 0, 1, nhiều lần, sát giới hạn và các tổ hợp có rủi ro. Nếu lỗi phụ thuộc tương tác giữa vòng ngoài và vòng trong, tạo test riêng cho điều kiện đó.

### 5.4. Break và continue

- break tạo edge rời khỏi vòng lặp trước khi điều kiện lặp trở thành false.
- continue bỏ phần còn lại của thân vòng hiện tại và quay về bước kiểm tra hoặc bước tiếp theo theo ngữ nghĩa ngôn ngữ.
- return thoát khỏi hàm, có thể bỏ qua các node phía sau.
- throw chuyển sang xử lý exception hoặc kết thúc luồng hiện tại.

CFG phải thể hiện các edge này. Test cần xác minh phần tử sau break/continue có được xử lý đúng không và trạng thái cuối có chính xác không.

## 6. Switch, case và default trong CFG

Switch có thể tạo nhiều edge đi ra từ một node quyết định hoặc được biểu diễn bằng nhiều node kiểm tra liên tiếp, tùy cách công cụ xây dựng CFG.

~~~javascript
function routePayment(method) {
  switch (method) {
    case "CARD":
      return "CARD_GATEWAY";
    case "BANK_TRANSFER":
      return "BANK_INSTRUCTIONS";
    case "CASH":
      return "CASH_ON_DELIVERY";
    default:
      return "UNSUPPORTED";
  }
}
~~~

CFG khái quát:

~~~mermaid
flowchart TD
    E([Entry]) --> D{"Payment method"}
    D -->|CARD| C["CARD_GATEWAY"]
    D -->|BANK_TRANSFER| B["BANK_INSTRUCTIONS"]
    D -->|CASH| H["CASH_ON_DELIVERY"]
    D -->|Other| O["UNSUPPORTED"]
    C --> X([Exit])
    B --> X
    H --> X
    O --> X
~~~

Mỗi case và default cần được xem xét nếu thuộc phạm vi. Giá trị null, chuỗi rỗng hoặc kiểu dữ liệu sai có thể bị validation từ chối trước khi tới switch; cần đặt test tại đúng lớp nếu muốn kiểm tra default.

Nếu nhiều case dùng chung block hoặc có fall-through, CFG và test phải phản ánh đúng ngữ nghĩa ngôn ngữ. Không suy ra số nhánh chỉ từ số dòng case.

## 7. Exception và các đường thoát khác thường

Luồng điều khiển không chỉ đi theo đường thành công. Exception, timeout, lỗi dependency và finally có thể tạo các đường đi riêng.

Ví dụ:

~~~javascript
async function loadOrder(id) {
  try {
    return await orderRepository.findById(id);
  } catch (error) {
    if (error.code === "NOT_FOUND") {
      return null;
    }
    throw error;
  }
}
~~~

Các luồng có thể gồm:

1. Repository trả đơn hàng: return dữ liệu.
2. Repository ném NOT_FOUND: catch và return null.
3. Repository ném lỗi khác: catch rồi throw tiếp.

CFG cần thể hiện đường từ lệnh gọi repository đến kết quả thành công hoặc vùng catch. Với async/await, điểm chờ có thể nhận kết quả hoặc lỗi; test phải mô phỏng cả hai.

### 7.1. finally và cleanup

Nếu có finally, khối này có thể chạy sau thành công, return hoặc exception tùy ngữ nghĩa ngôn ngữ. Cần kiểm tra:

- Cleanup có chạy khi thao tác thành công không.
- Cleanup có chạy khi dependency lỗi không.
- Tài nguyên có được giải phóng khi return sớm không.
- Exception gốc có bị che bởi lỗi trong finally không.
- Tác dụng phụ có bị thực hiện hai lần không.

### 7.2. Fault injection đúng vị trí

Muốn kiểm tra edge exception, phải tạo lỗi tại dependency hoặc câu lệnh tương ứng. Gửi input không hợp lệ nhưng bị validation từ chối trước khi gọi dependency sẽ không đi qua catch branch.

Ghi rõ điểm fault injection, loại lỗi, thời điểm lỗi và bằng chứng xác nhận đường exception đã được thực thi.

## 8. Đường đi (path) qua CFG

Một **path (đường đi)** là chuỗi node mà chương trình có thể đi qua theo các edge của CFG.

Có thể biểu diễn:

\[
P = (v_0, v_1, \ldots, v_k)
\]

Trong đó:

- \(v_0\) là node bắt đầu của đường đi.
- Mỗi cặp liên tiếp \((v_i, v_{i+1})\) phải có edge trong E.
- Đường đi có thể kết thúc ở exit hoặc tại điểm dừng được xác định trong phạm vi.

Ví dụ CFG if/else ở phần trước có hai path từ entry đến exit. Mỗi path tương ứng một kết quả của decision.

### 8.1. Path khả thi và path bất khả thi

**Feasible path (đường đi khả thi)** là đường đi có thể được thực thi với ít nhất một bộ dữ liệu và trạng thái hợp lệ.

**Infeasible path (đường đi bất khả thi)** là đường đi không thể xảy ra vì các điều kiện của nó mâu thuẫn hoặc không có dữ liệu nào thỏa mãn.

Ví dụ:

~~~javascript
if (amount > 100) {
  if (amount < 50) {
    reject();
  }
}
~~~

Đường đi vào cả hai nhánh true yêu cầu amount > 100 và amount < 50 cùng lúc. Không có giá trị amount nào thỏa mãn cả hai, nên đường đi này bất khả thi.

Không nên cố tạo test cho path bất khả thi. Cần ghi lại điều kiện mâu thuẫn và lý do loại trừ. Nếu đường đi được cho là bất khả thi nhưng không có bằng chứng, cần xem lại mô hình hoặc yêu cầu.

### 8.2. Path predicate

Mỗi path có thể được mô tả bằng một biểu thức điều kiện tổng hợp, gọi là **path predicate (điều kiện đường đi)**. Path predicate là phép AND các điều kiện trên đường đi, với mỗi nhánh được thay bằng điều kiện tương ứng.

Ví dụ path qua nhánh true của A và false của B:

\[
P_{\text{predicate}} = A \land \neg B
\]

Nếu path predicate có nghiệm trong miền dữ liệu hợp lệ, path có thể khả thi. Nếu không có nghiệm, path là bất khả thi theo các ràng buộc đã mô hình hóa.

Path predicate giúp chuyển CFG thành bài toán chọn dữ liệu đầu vào.

### 8.3. Đường đi có thể lặp node

Khi CFG có vòng lặp, path có thể đi qua cùng node nhiều lần. Ví dụ:

\[
E \rightarrow W \rightarrow B \rightarrow W \rightarrow B \rightarrow W \rightarrow X
\]

Đường đi này mô tả vòng lặp chạy hai lần. Do số lần lặp có thể không giới hạn, số path có thể là vô hạn. Vì vậy, path coverage cần có giới hạn hoặc tiêu chí thay thế khi có loop.

## 9. Các tiêu chí coverage trên CFG

CFG hỗ trợ nhiều tiêu chí cấu trúc. Mỗi tiêu chí yêu cầu mức bao phủ khác nhau.

| Tiêu chí | Yêu cầu | Câu hỏi chính |
|---|---|---|
| Node coverage | Mỗi node được đi qua ít nhất một lần | Mọi block đã chạy chưa? |
| Edge coverage | Mỗi edge được đi qua ít nhất một lần | Mọi chuyển tiếp đã chạy chưa? |
| Edge-pair coverage | Mọi cặp edge liên tiếp khả thi được đi qua | Mọi cặp chuyển tiếp hai bước đã được kiểm tra chưa? |
| Path coverage | Mọi path trong phạm vi được kiểm tra | Mọi đường đi đã chạy chưa? |
| Basis path coverage | Một tập path độc lập theo cơ sở được kiểm tra | Có tập đường đi độc lập bao phủ cấu trúc không? |
| Prime path coverage | Mọi prime path khả thi được kiểm tra | Các chuỗi node đơn giản tối đa đã được kiểm tra chưa? |

### 9.1. Node coverage

Node coverage đạt khi mỗi node trong phạm vi được thực thi ít nhất một lần.

Một test có thể đi qua node true branch nhưng không đi qua false branch, nên node coverage có thể vẫn thiếu. Ngược lại, khi một nhánh có node riêng, việc đi qua cả node true và false thường cũng đi qua các node tương ứng.

Node coverage hữu ích để phát hiện block chưa chạy, nhưng không bảo đảm mọi edge đã chạy.

### 9.2. Edge coverage

Edge coverage yêu cầu mỗi edge khả thi được thực thi ít nhất một lần. Với CFG chuẩn hóa, edge coverage thường tương ứng gần với branch coverage: mỗi hướng đi ra từ node quyết định được đi qua.

Tuy nhiên, cách công cụ đếm branch và edge có thể khác, nhất là với exception, switch, short-circuit và mã sinh tự động. Cần ghi rõ CFG và cách đo.

### 9.3. Edge-pair coverage

Edge-pair coverage yêu cầu mọi cặp edge liên tiếp khả thi xuất hiện trong ít nhất một test path. Tiêu chí này phát hiện một số lỗi chỉ xuất hiện khi hai chuyển tiếp nối tiếp nhau.

Ví dụ, một hệ thống có các edge:

- A → B.
- B → C.
- B → D.

Bao phủ từng edge không tự bảo đảm mọi cặp edge liên tiếp ở các điểm nối đã xuất hiện trong test. Edge-pair coverage yêu cầu kiểm tra các chuỗi hai cạnh phù hợp.

### 9.4. Path coverage

Path coverage là tiêu chí mạnh hơn node hoặc edge coverage vì nó xét chuỗi node và edge hoàn chỉnh. Với chương trình không có vòng lặp và có số đường đi hữu hạn, có thể xác định tập path cần kiểm tra.

Với vòng lặp, số path có thể vô hạn. Khi đó cần giới hạn số lần lặp, dùng basis path, prime path hoặc tiêu chí khác theo mục tiêu.

## 10. Basis path testing và độ phức tạp chu trình

**Basis path testing (kiểm thử đường đi cơ sở)** chọn một tập đường đi độc lập để bao phủ các cạnh điều khiển mới. Số đường đi độc lập tối thiểu thường được xác định bằng cyclomatic complexity.

### 10.1. Cyclomatic complexity

Với đồ thị có \(E\) edge, \(N\) node và \(P\) thành phần liên thông, công thức tổng quát:

\[
M = E - N + 2P
\]

Với một CFG có một thành phần liên thông:

\[
M = E - N + 2
\]

Trong một chương trình có cấu trúc điều khiển chuẩn, có thể tính gần đúng bằng số điểm quyết định nhị phân cộng 1. Với switch nhiều nhánh, exception và các cấu trúc đặc biệt, cần đếm theo CFG thực tế.

Cyclomatic complexity đo số đường đi độc lập tuyến tính trong đồ thị, không phải tổng số path thực tế. Nó hữu ích để ước lượng độ phức tạp kiểm thử và xác định số path cơ sở.

### 10.2. Ví dụ tính độ phức tạp

CFG if/else đơn giản có:

- N = 6 node.
- E = 6 edge.
- P = 1 thành phần liên thông.

Do đó:

\[
M = 6 - 6 + 2 = 2
\]

Có hai path cơ sở:

- Path 1 đi qua nhánh true.
- Path 2 đi qua nhánh false.

Với một quyết định nhị phân đơn, kết quả phù hợp với hai đường đi độc lập.

### 10.3. Basis path không phải mọi path

Basis path testing chọn số đường đi độc lập đủ để tạo cơ sở cho các luồng điều khiển trong CFG. Nó không yêu cầu chạy mọi tổ hợp hoặc mọi số lần lặp.

Nếu vòng lặp có thể chạy 0, 1, 2, 3 hoặc nhiều lần, basis path không tự kiểm tra mọi số lần lặp. Cần bổ sung kiểm thử vòng lặp theo giới hạn, giá trị biên và rủi ro.

### 10.4. Dùng cyclomatic complexity để lập kế hoạch

Khi độ phức tạp tăng:

- Số đường đi độc lập cần xem xét tăng.
- Việc chọn dữ liệu để kích hoạt path khó hơn.
- Khả năng có path bất khả thi hoặc điều kiện phụ thuộc tăng.
- Cần chia nhỏ phạm vi theo hàm hoặc module để phân tích.
- Có thể cần review thiết kế hoặc refactor nếu cấu trúc quá phức tạp.

Không dùng cyclomatic complexity như một thước đo trực tiếp chất lượng hoặc số lỗi. Nó là chỉ báo cấu trúc giúp lập kế hoạch kiểm thử và review mã.

## 11. Prime path và giới hạn của path coverage

**Prime path** là một path đơn giản không phải là path con thực sự của một path đơn giản dài hơn. Path đơn giản không lặp node, ngoại trừ trường hợp node đầu và cuối trùng nhau để tạo chu trình.

Prime path coverage yêu cầu mỗi prime path khả thi được thực thi trong ít nhất một test path. Nó thường được dùng như một tiêu chí mạnh hơn edge-pair coverage nhưng có thể ít khắt khe hơn all-path coverage trong một số cấu trúc.

### 11.1. Vì sao prime path hữu ích?

Prime path tập trung vào các chuỗi node đơn giản tối đa, giúp bao phủ những đoạn điều khiển quan trọng mà không phải liệt kê mọi đường đi có thể lặp tùy ý.

Nó có thể phát hiện lỗi liên quan đến:

- Chuỗi nhánh liên tiếp.
- Chu trình của vòng lặp.
- Các đường đi đi qua nhiều node quyết định.
- Các đoạn điều khiển mà node/edge coverage riêng lẻ chưa thể hiện đầy đủ.

### 11.2. Prime path vẫn cần xét tính khả thi

Một prime path trên đồ thị có thể bất khả thi khi các điều kiện nhánh mâu thuẫn. Cần xác định path predicate và miền dữ liệu để đánh giá. Không nên cố gắng thực thi mọi path hình thức nếu không tồn tại dữ liệu kích hoạt.

### 11.3. Chọn tiêu chí phù hợp

Không phải dự án nào cũng cần prime path coverage. Hãy chọn theo:

- Mức độ quan trọng của logic.
- Độ phức tạp CFG.
- Khả năng xảy ra lỗi do chuỗi nhánh.
- Chi phí tạo dữ liệu và thực thi.
- Tiêu chuẩn hoặc yêu cầu hợp đồng.
- Mức coverage đã đạt ở node, edge và branch.

## 12. Path explosion và cách kiểm soát

Khi có nhiều quyết định và vòng lặp, số đường đi tăng nhanh. Đây là vấn đề **path explosion**.

Nếu có \(n\) quyết định nhị phân độc lập, số tổ hợp kết quả tối đa có thể là:

\[
2^n
\]

Nếu có vòng lặp không giới hạn, số path còn có thể là vô hạn.

### 12.1. Nguyên nhân path explosion

- Nhiều decision lồng nhau hoặc nối tiếp.
- Nhiều điều kiện độc lập.
- Vòng lặp có nhiều số lần lặp.
- Nhiều nhánh exception và retry.
- Nhiều cấu hình hoặc feature flag.
- Các dependency có nhiều kết quả.
- Nhiều trạng thái dữ liệu đầu vào.

### 12.2. Chiến lược giảm không gian đường đi

- Chia CFG theo hàm, module hoặc mục tiêu nghiệp vụ.
- Dùng phân lớp tương đương để chọn dữ liệu đại diện.
- Dùng BVA cho ngưỡng và số lần lặp.
- Dùng basis path hoặc edge-pair khi all-path không khả thi.
- Dùng pairwise/t-way cho tham số cấu hình phù hợp.
- Ưu tiên path theo rủi ro và lịch sử defect.
- Loại path bất khả thi có bằng chứng.
- Tách path kiểm tra logic chính khỏi path kiểm tra lỗi dependency nếu cần.

Giảm số path phải có tiêu chí rõ ràng. Không nên bỏ nhánh chỉ vì khó tạo dữ liệu hoặc làm thời gian chạy test tăng.

### 12.3. Đặt giới hạn vòng lặp có căn cứ

Với loop, có thể chọn:

- 0 lần lặp.
- 1 lần lặp.
- 2 lần lặp hoặc nhiều hơn để xác minh back edge.
- Số lần sát giới hạn.
- Đúng giới hạn.
- Vượt giới hạn.

Nếu vòng lặp phụ thuộc dữ liệu đầu vào, chọn số lần đại diện theo quy tắc và rủi ro. Nếu có giới hạn hiệu năng, bổ sung kiểm tra tải hoặc hiệu năng ở phạm vi thích hợp.

## 13. Path predicate và chọn dữ liệu test

CFG cho biết đường đi cần thực thi; path predicate giúp xác định dữ liệu cần có để đi theo đường đó.

### 13.1. Từ edge đến điều kiện

Mỗi edge đi ra từ node quyết định thường có điều kiện:

- Edge true: điều kiện D.
- Edge false: phủ định của D.
- Case: giá trị hoặc tập giá trị tương ứng.
- Loop-back: điều kiện tiếp tục lặp.
- Exit: điều kiện dừng hoặc kết thúc.

Path predicate là phép kết hợp các điều kiện trên toàn đường đi.

### 13.2. Ví dụ chọn dữ liệu

~~~javascript
function shippingFee(customer, order) {
  if (!customer.isActive) {
    return "BLOCKED";
  }

  if (order.total >= 1000000) {
    return "FREE";
  }

  if (order.region === "INNER_CITY") {
    return "FEE_30000";
  }

  return "FEE_50000";
}
~~~

Path P1 đến BLOCKED:

\[
\neg customer.isActive
\]

Path P2 đến FREE:

\[
customer.isActive \land order.total \geq 1000000
\]

Path P3 đến FEE_30000:

\[
customer.isActive \land order.total < 1000000
\land order.region = INNER\_CITY
\]

Path P4 đến FEE_50000:

\[
customer.isActive \land order.total < 1000000
\land order.region \ne INNER\_CITY
\]

Các predicate này có thể được chuyển thành dữ liệu:

| Path ID | isActive | total | region | Expected result |
|---|---|---:|---|---|
| P1 | false | 1.200.000 | INNER_CITY | BLOCKED |
| P2 | true | 1.200.000 | INNER_CITY | FREE |
| P3 | true | 800.000 | INNER_CITY | FEE_30000 |
| P4 | true | 800.000 | OUTER_CITY | FEE_50000 |

Đây là ví dụ bốn path từ entry đến exit. Để kiểm tra đúng ngưỡng, cần bổ sung BVA với 999.999, 1.000.000 và 1.000.001.

### 13.3. Constraint solver và symbolic execution

Với logic phức tạp, có thể dùng symbolic execution hoặc constraint solver để tìm dữ liệu thỏa path predicate. Các công cụ này biểu diễn đầu vào bằng biến ký hiệu rồi tạo ràng buộc cho từng nhánh.

Quy trình khái quát:

1. Chọn path cần kiểm tra.
2. Thu thập điều kiện trên path.
3. Kết hợp thành path predicate.
4. Thêm ràng buộc miền dữ liệu và tiền điều kiện.
5. Giải hệ điều kiện để tìm dữ liệu.
6. Chạy test với dữ liệu được tạo.
7. Xác minh đường đi thực tế và expected result.

Công cụ có thể không giải được mọi ràng buộc, đặc biệt khi có vòng lặp phức tạp, gọi hệ thống ngoài, thời gian hoặc trạng thái không xác định. Khi đó cần thiết kế dữ liệu thủ công hoặc mô phỏng dependency.

## 14. Path coverage và các tiêu chí khác

Các tiêu chí coverage thường được dùng kết hợp, vì mỗi tiêu chí nhìn vào một khía cạnh của cấu trúc.

| Tiêu chí | Đơn vị bao phủ | Hạn chế chính |
|---|---|---|
| Statement coverage | Câu lệnh | Không bảo đảm nhánh |
| Node coverage | Node/basic block | Không bảo đảm edge |
| Branch coverage | Hướng ra của decision | Không bảo đảm mọi chuỗi path |
| Edge coverage | Cạnh chuyển điều khiển | Không bảo đảm mọi cặp cạnh hoặc path |
| Edge-pair coverage | Hai cạnh liên tiếp | Không bao phủ mọi chuỗi dài |
| Basis path coverage | Các path độc lập | Không bao phủ mọi path hoặc số lần lặp |
| Prime path coverage | Các path đơn giản tối đa | Vẫn cần xử lý tính khả thi và vòng lặp |
| All-path coverage | Mọi path trong phạm vi | Không khả thi nếu có loop không giới hạn |

### 14.1. Branch coverage và edge coverage

Trong CFG đơn giản, mỗi nhánh true/false được biểu diễn bằng một edge đi ra từ decision. Vì vậy, branch coverage và edge coverage có thể tương đương về mặt cấu trúc.

Trong thực tế, công cụ có thể xử lý exception edge, switch, short-circuit hoặc edge ảo khác nhau. Hãy dựa vào định nghĩa công cụ thay vì mặc định hai tỷ lệ luôn bằng nhau.

### 14.2. Node coverage không suy ra edge coverage

Có thể đi qua tất cả node nhưng không đi qua tất cả edge. Ví dụ, hai node đích đều được chạy qua trong các test khác nhau, nhưng một edge cụ thể giữa hai node chưa từng được sử dụng do điều kiện hoặc đường đi khác.

### 14.3. Edge coverage không suy ra path coverage

Có thể từng edge đã được đi qua, nhưng các edge chưa từng xuất hiện theo đúng chuỗi kết hợp. Một lỗi phụ thuộc vào hai hoặc nhiều chuyển tiếp liên tiếp có thể bị bỏ sót nếu chỉ đo edge coverage.

## 15. Thiết kế test case từ CFG

Mỗi test case nên được thiết kế để kích hoạt một path hoặc một nhóm path có mục tiêu rõ. Không cần một test cho mỗi node; cần chọn test sao cho tiêu chí coverage và yêu cầu nghiệp vụ được đáp ứng.

### 15.1. Quy trình thiết kế

**Bước 1: Xác định phạm vi**

Chọn hàm, phương thức hoặc module. Ghi phiên bản mã và mục tiêu nghiệp vụ.

**Bước 2: Dựng CFG**

Chia basic block, đánh dấu decision, loop, exception và điểm kết thúc. Gán Node ID và Edge ID.

**Bước 3: Liệt kê path cần kiểm tra**

Chọn tiêu chí node, edge, edge-pair, basis path hoặc prime path. Với vòng lặp, xác định giới hạn lặp hoặc tiêu chí loop riêng.

**Bước 4: Đánh giá tính khả thi**

Tạo path predicate, xét miền dữ liệu và ràng buộc. Ghi path bất khả thi cùng bằng chứng.

**Bước 5: Tạo dữ liệu kích hoạt**

Chọn đầu vào, trạng thái, cấu hình và dependency để chương trình đi đúng path.

**Bước 6: Viết expected result**

Ghi kết quả trả về, trạng thái dữ liệu, side effect, exception và các bất biến cần giữ.

**Bước 7: Thực thi và thu bằng chứng**

Chạy test, dùng coverage report hoặc trace để xác nhận path thực tế. Không suy ra path đã chạy chỉ từ tên test.

**Bước 8: Phân tích khoảng trống**

Xác định node/edge/path chưa chạy. Bổ sung test theo rủi ro hoặc giải thích exclusion.

**Bước 9: Truy vết**

Liên kết Requirement ID, Rule ID, Node ID, Edge ID, Path ID và Test Case ID.

### 15.2. Mẫu test case

| Trường | Nội dung |
|---|---|
| Test Case ID | Mã duy nhất |
| Requirement / Rule ID | Yêu cầu hoặc quy tắc nguồn |
| CFG Scope ID | Hàm hoặc module được mô hình hóa |
| Node IDs | Các node dự kiến đi qua |
| Edge IDs | Các edge dự kiến đi qua |
| Path ID | Mã đường đi |
| Preconditions | Trạng thái, quyền và dependency |
| Input data | Dữ liệu cụ thể |
| Action | Hành động thực hiện |
| Expected result | Kết quả nghiệp vụ |
| Expected side effects | Dữ liệu, sự kiện, log hoặc tác dụng phụ |
| Actual path evidence | Trace hoặc coverage report |
| Cleanup | Khôi phục dữ liệu và tài nguyên |

### 15.3. Không gộp các path có expected result khác nhau

Một test có thể bao phủ nhiều edge, nhưng nếu nhiều path dẫn đến các kết quả nghiệp vụ khác nhau, cần giữ assertion riêng. Ví dụ hai đường từ chối có thể cùng trả mã HTTP 403 nhưng khác lý do, audit event hoặc trạng thái xử lý. Test phải xác minh các khác biệt đó nếu yêu cầu quy định.

## 16. Ví dụ xuyên suốt: xử lý yêu cầu hoàn tiền

Giả sử quy tắc minh họa:

- Tài khoản khách hàng phải đang hoạt động.
- Đơn phải ở trạng thái DELIVERED.
- Yêu cầu hoàn tiền trong vòng 7 ngày được tự động xét.
- Yêu cầu sau 7 ngày chuyển kiểm tra thủ công.
- Đơn chưa giao bị từ chối.

Mã minh họa:

~~~javascript
function refundRoute(customer, order, request) {
  if (!customer.isActive) {
    return "CUSTOMER_BLOCKED";
  }

  if (order.status !== "DELIVERED") {
    return "REJECTED";
  }

  if (request.daysSinceDelivery <= 7) {
    return "AUTO_REVIEW";
  }

  return "MANUAL_REVIEW";
}
~~~

### 16.1. CFG

~~~mermaid
flowchart TD
    E([Entry]) --> A{"Customer active?"}
    A -->|False| B["CUSTOMER_BLOCKED"]
    A -->|True| C{"Order DELIVERED?"}
    C -->|False| D["REJECTED"]
    C -->|True| F{"Days <= 7?"}
    F -->|True| G["AUTO_REVIEW"]
    F -->|False| H["MANUAL_REVIEW"]
    B --> X([Exit])
    D --> X
    G --> X
    H --> X
~~~

### 16.2. Path predicate

| Path ID | Điều kiện đường đi |
|---|---|
| P1 | customer.isActive = false |
| P2 | customer.isActive = true AND order.status ≠ DELIVERED |
| P3 | customer.isActive = true AND order.status = DELIVERED AND daysSinceDelivery ≤ 7 |
| P4 | customer.isActive = true AND order.status = DELIVERED AND daysSinceDelivery > 7 |

### 16.3. Test case đại diện

| Test ID | Customer active | Order status | Days | Path | Expected result |
|---|---|---|---:|---|---|
| TC-REF-01 | false | DELIVERED | 3 | P1 | CUSTOMER_BLOCKED |
| TC-REF-02 | true | PROCESSING | 3 | P2 | REJECTED |
| TC-REF-03 | true | DELIVERED | 5 | P3 | AUTO_REVIEW |
| TC-REF-04 | true | DELIVERED | 10 | P4 | MANUAL_REVIEW |

### 16.4. Bổ sung giá trị biên

Với ngưỡng 7 ngày, cần kiểm tra:

- 6 ngày: trong thời hạn.
- 7 ngày: đúng biên và vẫn trong thời hạn theo quy tắc minh họa.
- 8 ngày: ngoài thời hạn.

Nếu thời gian được tính bằng timestamp thay vì số ngày nguyên, cần xác định múi giờ, thời điểm bắt đầu tính và quy tắc bao gồm/exclusive ở mốc hết hạn.

### 16.5. Xác minh tác dụng phụ

- P1: không tạo yêu cầu hoàn tiền và không gọi payment provider.
- P2: không tự động hoàn tiền; trạng thái đơn không bị thay đổi.
- P3: tạo yêu cầu đúng một lần và chuyển sang luồng tự động xét.
- P4: tạo yêu cầu kiểm tra thủ công, không tự động hoàn tiền.
- Mọi path: liên kết đúng customerId, orderId và requestId; audit log phản ánh đúng kết quả.

Các assertion này kiểm tra hành vi nghiệp vụ. CFG chỉ chứng minh test đã đi qua cấu trúc điều khiển dự kiến.

## 17. Những lỗi thường gặp khi dùng CFG

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Vẽ CFG từ yêu cầu khái quát thay vì cấu trúc mã | Bỏ sót edge thực tế | Đối chiếu mã hoặc biểu diễn trung gian |
| Mỗi dòng lệnh là một node | Đồ thị quá lớn, khó review | Gom basic block tuần tự |
| Bỏ qua return sớm hoặc throw | Thiếu đường thoát | Mô hình hóa mọi điểm kết thúc |
| Bỏ qua catch/finally | Thiếu luồng lỗi và cleanup | Thêm exception edge và test fault injection |
| Chỉ kiểm tra node | Có thể bỏ sót chuyển tiếp | Chọn edge hoặc path coverage theo mục tiêu |
| Cho rằng edge coverage là path coverage | Bỏ sót chuỗi edge | Dùng edge-pair, basis hoặc prime path |
| Cố chạy mọi path có vòng lặp | Số test có thể vô hạn | Giới hạn số lần lặp và chọn path theo rủi ro |
| Không xét path predicate | Tạo dữ liệu không kích hoạt được path | Giải điều kiện và kiểm tra tính khả thi |
| Loại path bất khả thi không có bằng chứng | Che giấu khoảng trống mô hình | Ghi điều kiện mâu thuẫn và lý do |
| Dùng cyclomatic complexity như số lỗi | Diễn giải sai chỉ số | Dùng làm chỉ báo độ phức tạp kiểm thử |
| Chỉ xác minh coverage, không xác minh kết quả | Nhánh chạy nhưng hành vi vẫn sai | Viết expected result độc lập |
| Không truy vết path đến test | Khó đánh giá tác động thay đổi | Gán ID cho node, edge, path và test |

## 18. Mẫu ghi nhận CFG và đường đi

Có thể dùng mẫu sau trong tài liệu test design:

| Trường | Nội dung |
|---|---|
| CFG ID | Mã đồ thị |
| Scope | Hàm, phương thức hoặc module |
| Source version | Commit/build được phân tích |
| Entry / Exit | Node bắt đầu và kết thúc |
| Node list | Node ID, loại và mô tả |
| Edge list | Edge ID, nguồn, đích và điều kiện |
| Decision list | Decision ID và biểu thức |
| Loop list | Điều kiện, back edge và giới hạn lặp |
| Exception paths | Các điểm throw, catch và finally |
| Coverage criterion | Node, edge, edge-pair, basis, prime hoặc path |
| Path list | Path ID và chuỗi node/edge |
| Feasibility | Khả thi, bất khả thi hoặc chưa xác định |
| Path predicate | Điều kiện đầu vào để kích hoạt path |
| Test Case IDs | Test thực thi path |
| Expected results | Kết quả và tác dụng phụ |
| Evidence | Coverage report, trace hoặc log |
| Exclusions | Path/node/edge loại trừ và căn cứ |

Ví dụ ghi nhận:

~~~text
CFG: REFUND-ROUTE
Scope: refundRoute()
Entry: E
Exit: X

Decisions:
  D1: customer.isActive
  D2: order.status == DELIVERED
  D3: request.daysSinceDelivery <= 7

Paths:
  P1: E -> D1 -> CUSTOMER_BLOCKED -> X
  P2: E -> D1 -> D2 -> REJECTED -> X
  P3: E -> D1 -> D2 -> D3 -> AUTO_REVIEW -> X
  P4: E -> D1 -> D2 -> D3 -> MANUAL_REVIEW -> X

Tests:
  P1 -> TC-REF-01
  P2 -> TC-REF-02
  P3 -> TC-REF-03
  P4 -> TC-REF-04
~~~

Ví dụ chỉ minh họa cấu trúc hồ sơ. Dự án cần lấy CFG, test path và bằng chứng từ đúng phiên bản mã đã kiểm tra.

## 19. Checklist review trước khi chốt test path

**Mô hình CFG**
- Phạm vi hàm hoặc module đã rõ chưa?
- Entry, exit và các điểm kết thúc sớm đã được thể hiện chưa?
- Basic block có được chia hợp lý không?
- Các node quyết định và edge true/false đã được ghi chưa?
- Loop-back, break, continue, return và exception edge đã được xem xét chưa?

**Đường đi và tính khả thi**
- Path có chuỗi node/edge hợp lệ không?
- Path predicate có được xác định không?
- Dữ liệu kích hoạt path có tồn tại trong miền hợp lệ không?
- Path bất khả thi có bằng chứng và lý do loại trừ không?
- Vòng lặp có tiêu chí số lần lặp phù hợp không?

**Coverage và expected result**
- Tiêu chí node, edge, edge-pair, basis, prime hoặc path đã được chọn rõ chưa?
- Coverage được tính trên đúng phạm vi và phiên bản mã chưa?
- Test có xác minh kết quả nghiệp vụ và tác dụng phụ không?
- Các giá trị biên và nhánh lỗi có test riêng khi cần không?
- Path đã chạy nhưng test fail có được phân biệt với path chưa chạy không?

**Truy vết**
- CFG ID, Node ID, Edge ID và Path ID có ổn định không?
- Mỗi path quan trọng có Test Case ID tương ứng không?
- Requirement ID và Rule ID có liên kết với test không?
- Có lưu coverage report, trace và dữ liệu tái tạo không?
- Exclusion có lý do và người chịu trách nhiệm chấp nhận rủi ro không?

## 20. Kết luận

Control-flow graph biểu diễn cấu trúc điều khiển của chương trình bằng node và edge. Từ CFG, người thiết kế có thể nhận diện basic block, điểm quyết định, vòng lặp, nhánh lỗi, đường đi khả thi và đường đi bất khả thi. Path predicate giúp chuyển một đường đi thành điều kiện dữ liệu cụ thể để tạo test.

Node coverage, edge coverage, edge-pair coverage, basis path, prime path và all-path coverage có mức yêu cầu khác nhau. Vòng lặp và số lượng quyết định có thể làm số đường đi tăng rất nhanh, vì vậy cần chọn tiêu chí theo phạm vi, rủi ro và khả năng thực thi. CFG không thay thế expected result hoặc yêu cầu nghiệp vụ: mỗi test vẫn phải xác minh trạng thái, dữ liệu và tác dụng phụ. Khi node, edge, path và test case được gắn ID và truy vết, nhóm có thể giải thích rõ luồng nào đã được kiểm tra, luồng nào còn thiếu và vì sao một số đường đi được loại khỏi phạm vi.
