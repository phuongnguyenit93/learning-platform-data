# Basis path và ý nghĩa giới hạn của độ phức tạp chu trình

## Mục tiêu học tập

Sau bài học, bạn có thể đọc sơ đồ luồng điều khiển (control flow graph), tính độ phức tạp chu trình (cyclomatic complexity), xác định một tập đường đi cơ sở (basis paths), chuyển từng đường đi thành test case có dữ liệu và kết quả mong đợi, đồng thời giải thích những gì kỹ thuật này không chứng minh được. Bạn cũng có thể xử lý đường đi không khả thi, vòng lặp và các nhánh có ràng buộc dữ liệu mà không dùng số complexity như một mục tiêu chất lượng độc lập.

## 1. Basis path testing là gì?

**Basis path testing (kiểm thử đường đi cơ sở)** là kỹ thuật thiết kế kiểm thử dựa trên cấu trúc luồng điều khiển của chương trình. Người kiểm thử mô hình hóa các điểm xử lý và các hướng chuyển tiếp thành một đồ thị, sau đó xác định một tập đường đi độc lập đủ để đại diện cho các nhánh độc lập trong đồ thị.

Một chương trình có thể có rất nhiều đường đi do các quyết định kết hợp với nhau. Khi có vòng lặp, số đường đi có thể tăng không giới hạn. Thay vì cố kiểm tra mọi đường đi, basis path testing chọn một tập đường đi cơ sở có tính độc lập về cấu trúc. Mỗi đường đi được thực thi bằng một bộ dữ liệu cụ thể để kiểm tra các hành vi tương ứng.

Kỹ thuật này thường được dùng ở mức unit test hoặc component test, nơi có thể quan sát hàm, điều kiện, nhánh và tác động trực tiếp. Nó cũng có thể hỗ trợ kiểm thử ở mức mô hình nếu các chuyển tiếp được biểu diễn thành đồ thị.

Basis path testing dựa trên **độ phức tạp chu trình (Cyclomatic Complexity)**, ký hiệu thường dùng là \(V(G)\) hoặc \(M\). Chỉ số này cho biết số đường đi độc lập về mặt cấu trúc trong đồ thị luồng điều khiển. Nó giúp ước lượng độ phức tạp của logic rẽ nhánh và xác định kích thước của một tập đường đi cơ sở theo mô hình.

Cần hiểu đúng phạm vi: basis path testing giúp chọn đường đi cấu trúc có hệ thống. Nó không tự chứng minh mọi giá trị dữ liệu, mọi tổ hợp điều kiện, mọi trạng thái nghiệp vụ hay mọi lỗi đều đã được kiểm tra.

## 2. Đồ thị luồng điều khiển

Để xác định đường đi cơ sở, trước hết cần biểu diễn luồng điều khiển của đoạn mã.

**Control Flow Graph (CFG)** là đồ thị gồm:

- **Node (nút):** một câu lệnh, nhóm câu lệnh tuần tự hoặc điểm quyết định được biểu diễn trong mô hình.
- **Edge (cạnh):** một hướng chuyển tiếp có thể đi từ node này sang node khác.
- **Entry node:** điểm bắt đầu của đoạn chương trình đang phân tích.
- **Exit node:** điểm kết thúc của đoạn chương trình trong phạm vi mô hình.
- **Decision node:** điểm có từ hai hướng đi ra trở lên, ví dụ điều kiện if, vòng lặp hoặc lựa chọn nhiều nhánh.

Node có thể đại diện cho một câu lệnh hoặc một khối lệnh. Cách chia node phải nhất quán trong cùng một đồ thị. Một khối lệnh tuần tự không có rẽ nhánh thường có thể được gộp thành một node để sơ đồ dễ đọc.

Ví dụ:

~~~text
        [Start]
           |
      [Điều kiện]
        /     \
     True     False
       |        |
   [Xử lý A] [Xử lý B]
       \        /
        [Kết thúc]
~~~

Từ sơ đồ, người kiểm thử có thể liệt kê các đường đi từ entry đến exit. Mỗi đường đi là một chuỗi node và edge. Khi có nhiều quyết định, số đường đi có thể tăng nhanh vì mỗi quyết định tạo thêm khả năng rẽ nhánh.

### 2.1. Xác định đúng ranh giới đồ thị

Trước khi đếm node và edge, hãy xác định:

- Đoạn mã hoặc hàm nào đang được phân tích.
- Điểm vào nào thuộc phạm vi.
- Những điểm return, throw hoặc kết thúc nào tồn tại.
- Có nhánh exception nào cần đưa vào mô hình không.
- Có callback hoặc sự kiện bất đồng bộ nào nằm ngoài luồng đồng bộ không.
- Có vòng lặp và điều kiện thoát nào cần thể hiện.

Nếu có nhiều điểm return, có thể thêm một node Exit tổng hợp và nối mọi điểm return tới đó. Cách này giúp công thức tính được áp dụng nhất quán. Nếu công cụ tạo CFG tự động có quy ước khác, hãy dùng đúng đồ thị và cách tính của công cụ.

Không trộn các đoạn mã không liên quan vào cùng một đồ thị chỉ để có một con số tổng. Nên tính theo hàm, phương thức hoặc đơn vị logic có ý nghĩa, sau đó tổng hợp khi cần.

## 3. Độ phức tạp chu trình là gì?

**Cyclomatic Complexity** là số lượng đường đi độc lập tuyến tính trong đồ thị luồng điều khiển. Chỉ số này được dùng để mô tả độ phức tạp cấu trúc của logic điều khiển và hỗ trợ thiết kế tập đường đi cơ sở.

Với một đồ thị luồng điều khiển có \(E\) cạnh, \(N\) node và \(P\) thành phần liên thông, công thức tổng quát là:

\[
V(G) = E - N + 2P
\]

Trong một đồ thị luồng điều khiển đơn, liên thông, có một entry và một exit tổng hợp, \(P = 1\), do đó:

\[
V(G) = E - N + 2
\]

Với một đồ thị đơn có các quyết định nhị phân và cách biểu diễn chuẩn, có thể tính nhanh bằng:

\[
V(G) = D + 1
\]

Trong đó \(D\) là số điểm quyết định nhị phân trong đồ thị. Công thức đếm quyết định là cách rút gọn; công thức node-edge là cơ sở tổng quát hơn. Với switch nhiều nhánh, biểu thức Boolean phức hợp, exception flow hoặc CFG do công cụ tạo ra, cần xem cách các nhánh được biểu diễn trước khi dùng phép đếm quyết định.

### 3.1. Ý nghĩa của các biến

| Ký hiệu | Ý nghĩa |
|---|---|
| \(E\) | Tổng số cạnh trong CFG. |
| \(N\) | Tổng số node trong CFG. |
| \(P\) | Số thành phần liên thông của đồ thị. |
| \(D\) | Số điểm quyết định nhị phân trong cách biểu diễn đơn giản. |
| \(V(G)\) hoặc \(M\) | Độ phức tạp chu trình; số đường đi độc lập trong một tập cơ sở. |

Trong một hàm được mô hình hóa thành một CFG liên thông, \(P\) thường bằng 1. Nếu có nhiều thành phần liên thông hoặc nhiều đồ thị được gộp, cần xác định rõ \(P\), entry và exit thay vì mặc định công thức rút gọn.

### 3.2. Đếm điểm quyết định

Các cấu trúc thường làm tăng độ phức tạp gồm:

- if / else if.
- while và for.
- do / while.
- Các nhánh case trong switch.
- Điều kiện rẽ nhánh trong toán tử ba ngôi.
- Các điều kiện thành phần được biểu diễn thành những quyết định riêng trong CFG.

Trong mô hình nhị phân đơn giản, mỗi điểm quyết định thường làm \(V(G)\) tăng một đơn vị. Tuy nhiên, một biểu thức như A && B có thể được biểu diễn thành một quyết định tổng hợp hoặc nhiều node do short-circuit. Cách đếm phụ thuộc vào CFG và công cụ. Đừng tự đếm toán tử rồi áp dụng máy móc khi báo cáo của công cụ dựa trên một cấu trúc khác.

### 3.3. Complexity không phải số dòng mã

Hai hàm có cùng số dòng có thể có độ phức tạp chu trình khác nhau. Một hàm dài nhưng chủ yếu xử lý tuần tự có thể có ít đường đi độc lập. Một hàm ngắn với nhiều điều kiện lồng nhau có thể có nhiều nhánh và khó kiểm thử hơn.

Ngược lại, complexity thấp không đồng nghĩa logic đơn giản về nghiệp vụ. Một hàm ít nhánh vẫn có thể phụ thuộc vào dữ liệu phức tạp, trạng thái bên ngoài, thời gian hoặc nhiều dịch vụ.

## 4. Đường đi độc lập và tập đường đi cơ sở

Một **đường đi độc lập (independent path)** là đường đi bổ sung ít nhất một cạnh độc lập về mặt cấu trúc so với những đường đi đã chọn trong tập cơ sở. Có thể hình dung mỗi đường đi như một vector biểu diễn các cạnh mà nó đi qua; một đường đi mới cần đóng góp thông tin độc lập, không thể tạo ra chỉ bằng tổ hợp tuyến tính của các đường đã chọn theo mô hình đồ thị.

Một **basis set (tập đường đi cơ sở)** là tập gồm \(V(G)\) đường đi độc lập tuyến tính của đồ thị. Tập này tạo thành một cơ sở cho không gian đường đi của CFG theo mô hình.

Nếu \(V(G)=4\), một tập cơ sở sẽ có bốn đường đi độc lập. Điều đó không có nghĩa chương trình chỉ có bốn đường đi khả thi. Nó có nghĩa bốn đường đi độc lập là số lượng cần thiết để tạo một cơ sở cấu trúc theo đồ thị.

### 4.1. Cách chọn tập đường đi cơ sở

Có thể thực hiện theo trình tự:

1. Chọn một đường đi hợp lệ từ entry tới exit làm đường cơ sở ban đầu.
2. Chọn đường đi tiếp theo có một nhánh hoặc cạnh độc lập chưa được đại diện.
3. Tiếp tục chọn đường đi bổ sung để mở rộng tập độc lập.
4. Dừng khi có đủ \(V(G)\) đường đi độc lập.
5. Kiểm tra mỗi đường đi có khả thi với dữ liệu và ràng buộc thực tế không.
6. Nếu một đường đi không khả thi, ghi nguyên nhân và xem lại CFG hoặc cách chọn tập đường đi.

Trong thực hành, việc tìm một cạnh chưa xuất hiện trong các đường đã chọn là cách trực quan để xây dựng một tập cơ sở cho CFG phù hợp. Tuy nhiên, tiêu chí chính thức vẫn là tính độc lập tuyến tính của các đường đi, không chỉ là đếm số cạnh mới một cách máy móc.

Không nhất thiết chỉ có một tập cơ sở duy nhất. Nhiều tập đường đi khác nhau có thể là cơ sở hợp lệ cho cùng một CFG. Hãy chọn tập dễ thiết lập dữ liệu, dễ quan sát kết quả và có ý nghĩa với các rủi ro cần kiểm tra.

### 4.2. Basis path coverage không phải exhaustive path coverage

Basis path testing thực thi các đường đi trong một tập cơ sở. Nó không kiểm tra mọi đường đi có thể có.

Một tập cơ sở được chọn phù hợp thường cung cấp cơ sở để bao phủ các cạnh và nhánh của CFG, nhưng không đại diện cho mọi tổ hợp chuỗi nhánh có thể xảy ra. Khi thêm nhiều quyết định, các tổ hợp đường đi khác vẫn có thể chưa được kiểm tra. Vòng lặp còn có thể tạo vô hạn đường đi do số lần lặp khác nhau.

Vì vậy, báo cáo cần ghi đúng mục tiêu là basis path coverage hoặc một mức path coverage có giới hạn. Không gọi việc thực thi một tập cơ sở là bao phủ toàn bộ đường đi.

## 5. Ví dụ xuyên suốt: kiểm tra giao dịch rút tiền

Giả sử yêu cầu nghiệp vụ minh họa đã được xác nhận như sau:

- Số tiền yêu cầu phải lớn hơn 0.
- Số dư khả dụng phải lớn hơn hoặc bằng số tiền yêu cầu.
- Sau khi trừ tiền, nếu số dư mới thấp hơn ngưỡng cảnh báo thì hệ thống gửi thông báo số dư thấp.
- Nếu giao dịch hợp lệ, hệ thống cập nhật số dư và trả kết quả thành công.
- Nếu dữ liệu hoặc số dư không đáp ứng, hệ thống từ chối và không thay đổi số dư.

Đây là ví dụ học tập. Ngưỡng cảnh báo, quy tắc làm tròn, hạn mức rút tiền và các trạng thái tài khoản trong sản phẩm thực tế cần lấy từ yêu cầu đã phê duyệt.

Mã giả:

~~~text
function withdraw(balance, amount, warningThreshold):
    if amount <= 0:
        return INVALID_AMOUNT

    if balance < amount:
        return INSUFFICIENT_FUNDS

    newBalance = balance - amount

    if newBalance < warningThreshold:
        sendLowBalanceAlert()

    saveBalance(newBalance)
    return SUCCESS
~~~

Để sơ đồ đơn giản và có điểm thoát chung, giả sử mọi lệnh return đều nối tới một node Exit tổng hợp. Việc lưu số dư xảy ra sau khi kiểm tra ngưỡng; thông báo chỉ được gửi nếu điều kiện số dư thấp đúng.

### 5.1. Xác định các điểm quyết định

Đoạn mã có ba quyết định nhị phân:

- D1: amount có nhỏ hơn hoặc bằng 0 không?
- D2: balance có nhỏ hơn amount không?
- D3: newBalance có nhỏ hơn warningThreshold không?

Do đó, theo công thức rút gọn cho CFG đơn này:

\[
V(G) = D + 1 = 3 + 1 = 4
\]

Một tập đường đi cơ sở cần bốn đường đi độc lập.

### 5.2. Xây dựng CFG và tính bằng node-edge

Đánh số các node như sau:

| Node | Nội dung |
|---|---|
| 1 | Start |
| 2 | Kiểm tra amount <= 0? |
| 3 | Trả INVALID_AMOUNT |
| 4 | Kiểm tra balance < amount? |
| 5 | Trả INSUFFICIENT_FUNDS |
| 6 | Tính và chuẩn bị lưu newBalance |
| 7 | Kiểm tra newBalance < warningThreshold? |
| 8 | Gửi thông báo số dư thấp |
| 9 | Lưu số dư và trả SUCCESS |
| 10 | Exit tổng hợp |

Các cạnh của đồ thị:

| Edge | Từ node | Đến node | Điều kiện |
|---|---:|---:|---|
| e1 | 1 | 2 | Bắt đầu |
| e2 | 2 | 3 | D1 = True |
| e3 | 2 | 4 | D1 = False |
| e4 | 3 | 10 | Kết thúc do số tiền không hợp lệ |
| e5 | 4 | 5 | D2 = True |
| e6 | 4 | 6 | D2 = False |
| e7 | 5 | 10 | Kết thúc do không đủ số dư |
| e8 | 6 | 7 | Đã tính số dư mới |
| e9 | 7 | 8 | D3 = True |
| e10 | 7 | 9 | D3 = False |
| e11 | 8 | 9 | Đã gửi thông báo |
| e12 | 9 | 10 | Lưu số dư và kết thúc thành công |

Vậy:

- \(N = 10\) node.
- \(E = 12\) cạnh.
- \(P = 1\) thành phần liên thông.

\[
V(G) = E - N + 2P = 12 - 10 + 2 = 4
\]

Kết quả khớp với cách đếm ba điểm quyết định cộng một.

### 5.3. Sơ đồ luồng điều khiển

~~~text
                         [1 Start]
                             |
                             v
                    [2 amount <= 0?]
                       /          \
                    True          False
                     |              |
                     v              v
             [3 INVALID_AMOUNT] [4 balance < amount?]
                     |              /          \
                     |           True          False
                     |            |              |
                     |            v              v
                     |   [5 INSUFFICIENT] [6 newBalance = balance - amount]
                     |            |              |
                     |            |              v
                     |            |    [7 newBalance < threshold?]
                     |            |          /          \
                     |            |       True          False
                     |            |        |              |
                     |            |        v              |
                     |            | [8 send alert]        |
                     |            |        |              |
                     |            |        +-------+------+
                     |            |                |
                     |            |                v
                     |            |      [9 save + SUCCESS]
                     |            |                |
                     +------------+----------------+
                                      |
                                      v
                                  [10 Exit]
~~~

Sơ đồ minh họa các nhánh chính. Khi lập CFG cho mã thật, cần thể hiện đúng vị trí cập nhật dữ liệu, gửi thông báo, exception và các điểm return. Nếu tác động được thực hiện theo thứ tự khác, đường đi và expected result cũng phải điều chỉnh.

### 5.4. Chọn bốn đường đi cơ sở

Một tập cơ sở có thể chọn như sau:

| Đường đi | Chuỗi node | Điều kiện | Hành vi |
|---|---|---|---|
| P1 | 1 → 2 → 3 → 10 | D1 = True | Từ chối số tiền không hợp lệ. |
| P2 | 1 → 2 → 4 → 5 → 10 | D1 = False; D2 = True | Từ chối do không đủ số dư. |
| P3 | 1 → 2 → 4 → 6 → 7 → 8 → 9 → 10 | D1 = False; D2 = False; D3 = True | Rút tiền thành công và gửi cảnh báo số dư thấp. |
| P4 | 1 → 2 → 4 → 6 → 7 → 9 → 10 | D1 = False; D2 = False; D3 = False | Rút tiền thành công mà không gửi cảnh báo. |

Bốn đường đi trên độc lập theo CFG đã lập và số lượng của chúng bằng \(V(G)=4\). P1 đại diện nhánh từ chối số tiền; P2 đại diện nhánh không đủ số dư; P3 đi qua nhánh gửi cảnh báo; P4 đi qua nhánh không gửi cảnh báo. Mỗi đường bổ sung một cạnh quyết định riêng chưa xuất hiện trong các đường trước đó: e2, e5, e9 và e10.

Có thể chọn một tập cơ sở khác nếu vẫn bảo đảm tính độc lập và bao phủ mục tiêu của đồ thị. Không cần cố định duy nhất một thứ tự chọn đường đi.

## 6. Chuyển đường đi cơ sở thành test case

Đường đi chỉ mô tả cấu trúc điều khiển. Để thực thi, cần chọn dữ liệu làm từng điều kiện nhận giá trị mong muốn, thiết lập tiền điều kiện và xác định kết quả có thể quan sát.

Giả sử:

- Số dư ban đầu: 500 đơn vị tiền tệ.
- Ngưỡng cảnh báo: 250 đơn vị tiền tệ.
- Tài khoản đang hoạt động và không có hạn mức hoặc phí bổ sung trong ví dụ.
- Các ca chạy trên dữ liệu độc lập, mỗi ca khởi tạo lại số dư 500.

### 6.1. Bảng ánh xạ đường đi sang dữ liệu

| Test case | Đường đi | Balance | Amount | Ngưỡng cảnh báo | Kết quả mong đợi |
|---|---|---:|---:|---:|---|
| TC-BP-01 | P1 | 500 | 0 | 250 | INVALID_AMOUNT; số dư giữ nguyên 500. |
| TC-BP-02 | P2 | 500 | 600 | 250 | INSUFFICIENT_FUNDS; số dư giữ nguyên 500. |
| TC-BP-03 | P3 | 500 | 300 | 250 | SUCCESS; số dư mới 200; gửi một cảnh báo. |
| TC-BP-04 | P4 | 500 | 200 | 250 | SUCCESS; số dư mới 300; không gửi cảnh báo. |

Các giá trị được chọn để kích hoạt đúng nhánh. Với P3, số dư mới là \(500 - 300 = 200\), nhỏ hơn ngưỡng 250. Với P4, số dư mới là \(500 - 200 = 300\), không nhỏ hơn ngưỡng.

### 6.2. Đặc tả chi tiết một test case

| Trường | Nội dung |
|---|---|
| Test case ID | TC-BP-03 |
| Mục tiêu | Kiểm tra đường đi thành công có gửi cảnh báo số dư thấp. |
| Basis path | P3: 1 → 2 → 4 → 6 → 7 → 8 → 9 → 10. |
| Tiền điều kiện | Tài khoản hoạt động; số dư khả dụng là 500; ngưỡng cảnh báo là 250; dịch vụ thông báo sẵn sàng. |
| Dữ liệu | Amount = 300. |
| Hành động | Gọi thao tác withdraw với dữ liệu đã chuẩn bị. |
| Kết quả mong đợi | Trả SUCCESS; số dư mới là 200; cảnh báo số dư thấp được tạo đúng một lần. |
| Điều kiện sau | Giao dịch rút tiền được ghi nhận; số dư là 200; không có cập nhật trùng. |
| Bằng chứng | Transaction ID, số dư trước/sau, response, notification event và log tương quan. |

### 6.3. Expected result phải kiểm tra cả tác động phụ

Đối với P1 và P2, không chỉ kiểm tra mã lỗi. Cần xác minh số dư không bị thay đổi và không tạo giao dịch rút tiền thành công.

Đối với P3, cần xác minh số dư được cập nhật và cảnh báo được phát đúng một lần. Nếu dịch vụ thông báo xử lý bất đồng bộ, xác định điều kiện chờ có giới hạn và correlation ID để kiểm tra sự kiện.

Đối với P4, cần xác minh số dư được cập nhật nhưng không phát cảnh báo. Đây là nhánh False của D3; chỉ kiểm tra SUCCESS sẽ không chứng minh nhánh không gửi cảnh báo đã hoạt động đúng.

## 7. Cách dùng basis path testing trong thực tế

Có thể áp dụng quy trình sau cho từng hàm hoặc đơn vị logic cần kiểm thử.

### Bước 1: Chọn đơn vị và mục tiêu

Chọn hàm, phương thức hoặc đoạn logic có ranh giới rõ. Xác định yêu cầu hoặc quy tắc nghiệp vụ mà đơn vị đó thực hiện.

Không chọn một module quá lớn ngay từ đầu nếu có thể chia thành các hàm có trách nhiệm riêng. Một CFG quá lớn sẽ khó đọc, khó chọn dữ liệu và khó phân tích đường đi.

### Bước 2: Vẽ CFG

Xác định node, edge, entry, exit và các điểm quyết định. Bao gồm nhánh exception hoặc điểm return khi chúng ảnh hưởng tới hành vi cần kiểm tra.

Đối chiếu sơ đồ với mã nguồn. Mỗi cạnh phải tương ứng với một hướng chuyển tiếp có thể giải thích được.

### Bước 3: Tính cyclomatic complexity

Dùng \(V(G)=E-N+2P\). Với CFG đơn, liên thông, có thể dùng \(D+1\) như cách kiểm tra chéo khi các quyết định được biểu diễn nhị phân.

Nếu hai cách tính không khớp, kiểm tra lại:
- Node hoặc edge có bị bỏ sót không?
- Có điểm return hoặc exception chưa nối tới Exit?
- Một biểu thức có nhiều điều kiện đang được tính thành một hay nhiều decision node?
- Có switch hoặc nhiều nhánh mà công thức rút gọn không phản ánh đúng không?
- CFG có nhiều thành phần liên thông không?

Không sửa số liệu chỉ để hai phép tính trùng nhau. Hãy xác định quy ước xây dựng đồ thị và dùng nhất quán.

### Bước 4: Xác định tập đường đi cơ sở

Chọn một đường đi ban đầu, rồi bổ sung các đường đi độc lập cho đến khi đủ \(V(G)\). Ghi chuỗi node/edge và điều kiện tương ứng của từng đường.

### Bước 5: Kiểm tra tính khả thi

Với từng đường đi, tìm dữ liệu có thể làm các guard đi theo đúng hướng. Xem xét:
- Miền dữ liệu có cho phép điều kiện đó không?
- Các điều kiện có mâu thuẫn nhau không?
- Trạng thái ban đầu có hợp lệ không?
- Có ràng buộc giữa các trường làm đường đi không thể xảy ra không?
- Có cần stub hoặc mô phỏng sự kiện phụ thuộc không?

### Bước 6: Chọn dữ liệu và expected result

Dùng phân lớp tương đương, giá trị biên và bảng quyết định để chọn dữ liệu. Expected result phải bắt nguồn từ yêu cầu, bao gồm phản hồi, trạng thái, dữ liệu và tác động phụ.

### Bước 7: Thực thi và ghi coverage

Chạy từng test với dữ liệu độc lập. Ghi đường đi thực tế, assertion, kết quả và phần tử cấu trúc đã bao phủ. Nếu test không đi theo đường dự kiến, kiểm tra fixture, dữ liệu sau chuẩn hóa hoặc logic của mô hình.

### Bước 8: Bổ sung kiểm thử ngoài tập cơ sở

Sau khi có basis path coverage, đánh giá các rủi ro chưa được tập cơ sở xử lý: giá trị biên, điều kiện thành phần, lỗi tích hợp, exception, dữ liệu lớn, vòng lặp, trạng thái, retry và concurrency.

### Bước 9: Truy vết và cập nhật

Liên kết đường đi với test case, yêu cầu và bằng chứng. Khi mã thay đổi, tính lại CFG và xem các đường đi cơ sở có còn đại diện cho logic mới không.

## 8. Ý nghĩa thực tế của cyclomatic complexity

Cyclomatic complexity có một số ứng dụng hữu ích:

- **Ước lượng cấu trúc rẽ nhánh:** giá trị cao thường cho thấy logic có nhiều đường đi độc lập hơn.
- **Hỗ trợ lập kế hoạch kiểm thử:** giúp ước lượng kích thước của tập đường đi cơ sở theo CFG.
- **Tìm vùng cần xem xét:** hàm có complexity cao có thể cần chia nhỏ, làm rõ điều kiện hoặc bổ sung kiểm thử.
- **Theo dõi thay đổi:** complexity tăng sau một thay đổi có thể báo hiệu logic mới làm tăng số nhánh cần xem xét.
- **Hỗ trợ review:** giúp reviewer đặt câu hỏi về số quyết định, nhánh ngoại lệ và khả năng kiểm thử của hàm.

Ví dụ, nếu một hàm có \(V(G)=2\), tập cơ sở có hai đường đi độc lập. Nếu một hàm khác có \(V(G)=12\), có nhiều nhánh độc lập hơn cần được xem xét và thiết kế test. Con số 12 không có nghĩa hàm chắc chắn có lỗi hoặc cần đúng 12 test case cho mọi mục tiêu.

### 8.1. Complexity là tín hiệu, không phải phán quyết

Giá trị cao có thể gợi ý:
- Nhiều nhánh nghiệp vụ nằm trong một hàm.
- Nhiều điều kiện lồng nhau.
- Khó kiểm soát thứ tự ưu tiên.
- Có nhiều đường đi cần dữ liệu hoặc mock khác nhau.
- Hàm đang đảm nhiệm nhiều trách nhiệm.

Nhưng complexity thấp không chứng minh hàm dễ hiểu, dễ kiểm thử hoặc ít rủi ro. Một hàm có một nhánh có thể thực hiện thao tác tài chính, xử lý dữ liệu nhạy cảm hoặc gọi hệ thống ngoài với nhiều lỗi tiềm ẩn.

Hãy kết hợp complexity với kích thước hàm, mức độ thay đổi, lịch sử lỗi, mức quan trọng nghiệp vụ, độ phụ thuộc và khả năng quan sát.

### 8.2. Dùng complexity để xem xét refactor

Khi một hàm có complexity cao, có thể xem xét:
- Tách các quy tắc nghiệp vụ độc lập thành hàm riêng.
- Đặt tên rõ cho điều kiện phức tạp.
- Dùng bảng quyết định hoặc cấu trúc dữ liệu cho quy tắc nhiều trường hợp.
- Giảm lồng nhau bằng guard clause khi phù hợp.
- Tách xử lý lỗi và xử lý thành công nếu chúng có trách nhiệm riêng.
- Bổ sung test trước khi thay đổi cấu trúc để giữ hành vi.

Refactor có thể làm complexity của một hàm giảm nhưng tổng complexity của các hàm được tách ra không nhất thiết giảm. Mục tiêu là cải thiện khả năng hiểu, thay đổi và kiểm thử, không chỉ làm một con số nhỏ đi.

## 9. Giới hạn của basis path và cyclomatic complexity

Cyclomatic complexity hữu ích nhưng không phải thước đo toàn diện về chất lượng phần mềm hay độ bao phủ kiểm thử. Có một số giới hạn quan trọng cần nhận diện.

### 9.1. Không bao phủ mọi đường đi

Một tập cơ sở chỉ chứa số đường đi độc lập bằng \(V(G)\). Nó không kiểm tra mọi chuỗi nhánh có thể xảy ra. Khi có nhiều quyết định, những tổ hợp đường đi khác vẫn có thể chưa được kiểm tra.

Nếu lỗi phụ thuộc vào một chuỗi ba hoặc bốn nhánh cụ thể, tập cơ sở được chọn có thể bỏ sót chuỗi đó. Hãy bổ sung transition-pair, path coverage có giới hạn hoặc các đường đi theo rủi ro khi có căn cứ.

### 9.2. Không chứng minh mọi giá trị dữ liệu đã được kiểm tra

Một đường đi có thể được thực thi bằng một giá trị duy nhất, nhưng cùng đường đó vẫn có thể chứa lỗi tại giá trị biên, giá trị rất lớn, dữ liệu rỗng hoặc định dạng đặc biệt.

Ví dụ, P4 trong bài học dùng amount = 200. Điều đó chưa kiểm tra amount sát 0, số tiền tối đa hoặc độ chính xác thập phân. Cần kết hợp:
- Phân lớp tương đương.
- Phân tích giá trị biên.
- Bảng quyết định.
- Kiểm thử tổ hợp.
- Kiểm thử dữ liệu và định dạng.

### 9.3. Không bảo đảm condition coverage hoặc MC/DC

Một đường đi có thể làm quyết định tổng thể nhận True hoặc False nhưng chưa chứng minh từng điều kiện thành phần có thể ảnh hưởng độc lập tới kết quả.

Ví dụ, với biểu thức A AND B AND C, một đường đi làm A=False có thể khiến B và C không được đánh giá do short-circuit. Basis path coverage của CFG không tự động chứng minh MC/DC. Nếu mục tiêu yêu cầu condition hoặc MC/DC coverage, cần thiết kế các bộ dữ liệu và cặp test riêng.

### 9.4. Đường đi trên CFG có thể không khả thi

Một CFG có thể chứa đường đi về mặt cấu trúc nhưng không thể tạo dữ liệu thỏa mãn mọi điều kiện cùng lúc.

Ví dụ:
- Nhánh đầu yêu cầu tuổi nhỏ hơn 18.
- Nhánh sau lại yêu cầu tuổi lớn hơn hoặc bằng 18.
- Trạng thái ban đầu không cho phép một sự kiện nhất định.
- Hai giá trị enum loại trừ nhau được yêu cầu trong cùng một đường đi.

Không nên phá vỡ dữ liệu hoặc bất biến để ép chạy một đường đi bất khả thi. Hãy ghi rõ ràng buộc, chứng minh lý do và xem xét:
- Đường đi đó có thật sự bất khả thi theo yêu cầu không?
- CFG có mô hình hóa sai điều kiện không?
- Có lỗi trong mã khiến đường đi bị chặn không?
- Có thể chọn một đường đi cơ sở khả thi khác mà vẫn duy trì tính độc lập không?

Nếu không thể có một tập cơ sở gồm toàn đường đi khả thi theo mô hình hiện tại, cần báo rõ giới hạn thay vì tuyên bố đã hoàn tất basis path coverage thực thi.

### 9.5. Không phản ánh đầy đủ độ phức tạp dữ liệu và nghiệp vụ

Hai hàm có cùng \(V(G)\) có thể có độ khó kiểm thử rất khác nhau. Một hàm tính phí có ba nhánh đơn giản khác với một hàm phân quyền có ba nhánh nhưng phụ thuộc vào vai trò, chủ sở hữu tài nguyên, trạng thái tài khoản và chính sách tổ chức.

Cyclomatic complexity không đo trực tiếp:
- Số quy tắc nghiệp vụ.
- Số lớp dữ liệu.
- Mức phụ thuộc giữa các trường.
- Độ phức tạp của truy vấn hoặc thuật toán.
- Mức nhạy cảm của dữ liệu.
- Hậu quả khi một nhánh xử lý sai.

Cần dùng kỹ thuật thiết kế kiểm thử phù hợp với miền nghiệp vụ và dữ liệu.

### 9.6. Không đo concurrency, thời gian và thứ tự sự kiện nếu CFG không mô hình hóa chúng

Một hàm đồng bộ có thể có complexity thấp nhưng được gọi đồng thời từ nhiều request. Lỗi race condition, deadlock, retry trùng, callback đến muộn hoặc timeout thường không được thể hiện đầy đủ trong CFG của một lần thực thi đơn.

Với các hành vi này, cần bổ sung:
- Kiểm thử đồng thời và tranh chấp tài nguyên.
- Kiểm thử thứ tự sự kiện.
- Kiểm thử timeout và retry.
- Kiểm thử idempotency.
- Kiểm thử trạng thái và chuyển tiếp.
- Kiểm thử tích hợp với dịch vụ phụ thuộc.

### 9.7. Không đo chất lượng assertion

Một test có thể chạy qua đúng đường đi nhưng không kiểm tra kết quả. Ví dụ, test gọi withdraw và chỉ xác minh hàm không ném exception, trong khi số dư bị trừ sai hoặc cảnh báo không được gửi.

Coverage có thể tăng nhưng chất lượng test vẫn thấp. Mỗi đường đi cần expected result và assertion phù hợp với yêu cầu.

### 9.8. Vòng lặp tạo ra nhiều đường đi hơn complexity thể hiện

Một vòng lặp thường làm complexity tăng theo điểm quyết định, nhưng số đường đi theo số lần lặp có thể rất lớn hoặc vô hạn. Một loop có thể chạy 0, 1, 2 hoặc hàng nghìn lần; complexity không liệt kê riêng từng số lần lặp.

Cần xác định phạm vi loop testing:
- 0 lần.
- 1 lần.
- Nhiều lần.
- Sát giới hạn.
- Đạt giới hạn.
- Vượt giới hạn hoặc điều kiện dừng.
- Lỗi ở lần lặp đầu, giữa hoặc cuối nếu có rủi ro.

### 9.9. Phụ thuộc vào cách xây dựng CFG và công cụ

Công cụ có thể khác nhau về:
- Cách đếm switch/case.
- Cách xử lý short-circuit.
- Việc đưa exception edge vào đồ thị.
- Cách tính mã sinh tự động.
- Cách xử lý nhiều điểm return.
- Phạm vi file và hàm được đo.

Vì vậy, hai công cụ có thể báo complexity khác nhau cho cùng một đoạn mã. Khi dùng số liệu để so sánh, hãy giữ cùng công cụ, phiên bản, cấu hình và phạm vi hoặc giải thích khác biệt.

## 10. Xử lý đường đi không khả thi

Đường đi không khả thi (infeasible path) là đường đi được CFG biểu diễn nhưng không có dữ liệu hoặc trạng thái hợp lệ nào làm toàn bộ điều kiện của đường đó xảy ra theo đúng thứ tự.

Đường đi không khả thi có thể xuất hiện vì:
- Ràng buộc giữa các biến.
- Điều kiện phụ thuộc vào trạng thái trước đó.
- Nhánh mâu thuẫn logic.
- Dữ liệu đã được chuẩn hóa hoặc giới hạn trước khi vào hàm.
- Mô hình CFG quá trừu tượng.
- Lỗi triển khai khiến một trạng thái không thể đạt tới.

### 10.1. Cách xác minh một đường đi không khả thi

1. Ghi chuỗi điều kiện và hướng nhánh của đường đi.
2. Tìm dữ liệu cần thiết để thỏa từng điều kiện.
3. Kiểm tra liệu có thể thỏa tất cả điều kiện cùng lúc hay không.
4. Đối chiếu với miền dữ liệu, bất biến và quy tắc nghiệp vụ.
5. Kiểm tra đường đi có thể được đạt qua một trạng thái hoặc sự kiện khác không.
6. Ghi bằng chứng và kết luận: bất khả thi theo nghiệp vụ, bất khả thi do mô hình, hoặc chưa đủ thông tin.

### 10.2. Không tự ý bỏ khỏi mẫu số

Nếu một đường đi được đánh dấu bất khả thi, ghi:
- Path ID.
- Điều kiện mâu thuẫn.
- Ràng buộc hoặc nguồn xác nhận.
- Người hoặc vai trò phê duyệt kết luận nếu quy trình yêu cầu.
- Ảnh hưởng tới mục tiêu bao phủ.
- Cách xử lý khi yêu cầu thay đổi.

Không loại đường đi chỉ vì khó tạo dữ liệu hoặc tốn thời gian. Đường đi hiếm gặp vẫn có thể hợp lệ và có rủi ro cao.

## 11. Kết hợp basis path với các kỹ thuật thiết kế test khác

Basis path testing tập trung vào cấu trúc điều khiển. Để tạo bộ test có ý nghĩa nghiệp vụ, hãy kết hợp nó với các kỹ thuật khác.

| Kỹ thuật | Câu hỏi trả lời | Cách kết hợp |
|---|---|---|
| Phân lớp tương đương | Những nhóm dữ liệu nào có cùng hành vi? | Chọn dữ liệu đại diện để kích hoạt từng đường đi. |
| Giá trị biên | Lỗi có thể xảy ra sát giới hạn nào? | Bổ sung giá trị sát biên cho cùng một đường đi. |
| Bảng quyết định | Tổ hợp điều kiện nào dẫn tới hành động nào? | Xác minh các tổ hợp nghiệp vụ mà CFG không thể hiện hết ở mức dữ liệu. |
| MC/DC | Mỗi điều kiện có ảnh hưởng độc lập tới quyết định không? | Bổ sung cặp test cho các điều kiện thành phần. |
| Kiểm thử chuyển trạng thái | Hành vi phụ thuộc trạng thái và thứ tự sự kiện ra sao? | Mô hình hóa đường đi qua nhiều trạng thái hoặc callback. |
| Kiểm thử tổ hợp | Các tham số tương tác với nhau thế nào? | Bổ sung pairwise hoặc t-way khi nhiều dữ liệu ảnh hưởng cùng đường đi. |
| Kiểm thử theo rủi ro | Đường đi nào có hậu quả cao nhất? | Ưu tiên đường đi tài chính, quyền, dữ liệu và ngoại lệ. |

Không cần áp dụng mọi kỹ thuật cho mọi hàm. Hãy chọn theo quy tắc, dữ liệu, cấu trúc và rủi ro của hành vi.

## 12. Truy vết đường đi tới yêu cầu và bằng chứng

Mỗi đường đi cơ sở nên có mã ổn định và liên kết tới yêu cầu hoặc quy tắc mà nó kiểm tra. Điều này giúp nhóm giải thích vì sao đường đi được chọn và test case nào chứng minh hành vi.

Có thể dùng cấu trúc truy vết:

**Requirement → Business rule → CFG node/edge → Basis path → Test case → Expected result → Execution evidence → Defect**

Ví dụ:

| Thành phần | Ví dụ |
|---|---|
| Requirement | REQ-WD-01: từ chối rút tiền nếu số tiền không hợp lệ. |
| Business rule | Amount phải lớn hơn 0. |
| CFG element | D1: amount <= 0; nhánh True. |
| Basis path | P1: 1 → 2 → 3 → 10. |
| Test case | TC-BP-01. |
| Test data | Balance = 500; Amount = 0. |
| Expected result | INVALID_AMOUNT; số dư không thay đổi. |
| Evidence | Response, balance trước/sau, transaction record. |

Khi thay đổi yêu cầu, xem đường đi và test case nào bị ảnh hưởng. Ví dụ, nếu chính sách cho phép số tiền bằng 0 trong một thao tác đặc biệt, D1 có thể cần thay đổi và tập đường đi cơ sở phải được tính lại.

## 13. Những lỗi thường gặp

- **Coi cyclomatic complexity là số test cần viết cho toàn bộ chức năng:** chỉ số ước lượng số đường đi độc lập trong CFG, không bao gồm mọi lớp dữ liệu, giá trị biên và hành vi tích hợp. Hãy dùng nó làm cơ sở cho tập đường đi, sau đó bổ sung theo yêu cầu và rủi ro.
- **Coi basis path coverage là bao phủ mọi đường đi:** tập cơ sở không chứa mọi tổ hợp đường đi. Hãy ghi đúng tiêu chí bao phủ và bổ sung path có giới hạn khi cần.
- **Đếm quyết định mà không vẽ CFG:** dễ bỏ sót điểm return, exception, switch hoặc cách biểu diễn short-circuit. Hãy lập đồ thị và kiểm tra bằng công thức node-edge.
- **Chọn đường đi nhưng không có dữ liệu kích hoạt:** một chuỗi node trên sơ đồ chưa phải test thực thi. Hãy chứng minh từng guard bằng dữ liệu cụ thể.
- **Ép chạy đường đi bất khả thi:** dữ liệu vi phạm bất biến có thể tạo ra một test không đại diện cho hành vi thật. Hãy xác minh ràng buộc và ghi nhận đường đi không khả thi.
- **Chỉ kiểm tra kết quả cuối:** tác động phụ như ghi số dư, phát thông báo hoặc tạo bản ghi có thể sai. Hãy kiểm tra cả trạng thái trung gian và bất biến.
- **Bỏ qua vòng lặp:** một lần đi qua loop không chứng minh các số lần lặp quan trọng. Hãy bổ sung 0, 1, nhiều lần và ranh giới.
- **Không kiểm tra điều kiện thành phần:** nhánh tổng thể đã chạy chưa chứng minh MC/DC. Hãy bổ sung condition/MC/DC khi mục tiêu yêu cầu.
- **Dùng complexity để đánh giá chất lượng tuyệt đối:** complexity thấp không bảo đảm ít rủi ro; complexity cao không chứng minh mã có lỗi. Hãy kết hợp dữ liệu về thay đổi, defect và tác động nghiệp vụ.
- **So sánh số liệu từ công cụ khác nhau mà không chuẩn hóa:** cách tạo CFG và đếm nhánh có thể khác. Hãy ghi công cụ, phiên bản, cấu hình và phạm vi.
- **Không cập nhật đường đi sau khi mã thay đổi:** nhánh mới có thể làm basis set cũ không còn phù hợp. Hãy tái lập CFG và tính lại complexity.

## 14. Checklist trước khi bàn giao

Trước khi bàn giao bộ basis path test, hãy xác nhận:

- Đơn vị mã và phạm vi phân tích được xác định.
- CFG có entry, exit, node và edge rõ ràng.
- Các nhánh return, exception và vòng lặp quan trọng được mô hình hóa.
- Công thức \(V(G)=E-N+2P\) được áp dụng với đúng số thành phần liên thông.
- Cách đếm quyết định \(D+1\) chỉ được dùng khi điều kiện áp dụng phù hợp.
- Số đường đi cơ sở bằng \(V(G)\) theo CFG đã xác định.
- Mỗi đường đi có chuỗi node/edge và hướng điều kiện rõ.
- Các đường đi được chọn độc lập theo đồ thị.
- Tính khả thi của dữ liệu cho từng đường đi được kiểm tra.
- Đường đi bất khả thi có căn cứ và được ghi nhận.
- Mỗi đường đi có test case, tiền điều kiện, dữ liệu và expected result.
- Assertion kiểm tra phản hồi, trạng thái và tác động phụ.
- Vòng lặp có kiểm thử số lần lặp và giới hạn phù hợp.
- Các yêu cầu condition/MC/DC hoặc dữ liệu biên được bổ sung riêng.
- Coverage thực tế được đối chiếu với đường đi dự kiến.
- Mọi test case có liên kết tới yêu cầu và bằng chứng.
- Giới hạn của complexity và basis path coverage được ghi rõ.

## 15. Nguyên tắc thực hành

Hãy bắt đầu bằng việc chọn đúng hàm hoặc đơn vị logic, vẽ CFG và xác định các node, edge, entry, exit cùng điểm quyết định. Tính \(V(G)\) bằng công thức node-edge, sau đó chọn đúng số đường đi độc lập để tạo tập cơ sở. Với từng đường, tìm dữ liệu hợp lệ kích hoạt các guard và xác định expected result có thể quan sát.

Cyclomatic complexity giúp ước lượng độ phức tạp cấu trúc và hỗ trợ chọn tập đường đi cơ sở. Nó không đo đầy đủ độ phức tạp nghiệp vụ, không chứng minh mọi dữ liệu hay mọi tổ hợp đã được kiểm tra, và không thay thế assertion hoặc các kỹ thuật thiết kế test khác. Khi kết hợp basis path với phân lớp tương đương, giá trị biên, MC/DC, kiểm thử trạng thái và đánh giá rủi ro, nhóm có thể dùng báo cáo cấu trúc để xây dựng bộ test có căn cứ và truy vết rõ ràng.
