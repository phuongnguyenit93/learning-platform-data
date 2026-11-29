# Thứ tự phụ thuộc và ý nghĩa của một thứ tự tuyến tính mở rộng

Một dự án phần mềm có nhiều việc phải làm, nhưng không phải mọi việc đều phải chờ nhau. Kiểm thử tích hợp cần có các thành phần đã triển khai; triển khai một thành phần cần có giao diện đã thống nhất. Trong khi đó, hai việc chuẩn bị khác nhau có thể tiến hành độc lập.

Một danh sách công việc cố định che khuất sự khác biệt này: nó đặt mọi cặp vào trước hoặc sau nhau, kể cả khi không có ràng buộc nào yêu cầu như vậy. **Thứ tự phụ thuộc** giữ lại những quan hệ bắt buộc. Một **thứ tự tuyến tính mở rộng** biến các quan hệ đó thành một trình tự đầy đủ mà vẫn tôn trọng mọi ràng buộc.

Đây là nền tảng toán học của sắp xếp tô pô, điều phối tác vụ, hệ thống dựng chương trình và nhiều thuật toán trên đồ thị có hướng không chu trình.

## 1. Từ các quan hệ phụ thuộc trực tiếp đến thứ tự bộ phận

Cho tập hữu hạn \(T\) gồm các công việc. Ta viết:

\[
a\to b
\]

nếu \(b\) có một phụ thuộc trực tiếp bắt buộc vào \(a\): phải hoàn thành \(a\) trước khi bắt đầu \(b\).

Trong mô hình này, nếu một công việc có nhiều tiền nhiệm, nó phải chờ **tất cả** các tiền nhiệm. Các điều kiện kiểu “có kết quả từ A hoặc B là đủ” cần được mô hình hóa thêm; không thể thay trực tiếp bằng hai cạnh cùng đi vào một đỉnh, vì hai cạnh đó biểu diễn yêu cầu đồng thời.

### 1.1. Phụ thuộc gián tiếp cũng là một ràng buộc

Nếu:

\[
a\to b\quad\text{và}\quad b\to c,
\]

thì \(a\) cũng phải hoàn thành trước \(c\), dù không có cạnh trực tiếp \(a\to c\).

Vì thế, chính tập cạnh trực tiếp thường chưa phải một quan hệ thứ tự: nó có thể thiếu tính bắc cầu, đồng thời không chứa các cặp phản xạ.

Ta định nghĩa quan hệ không nghiêm ngặt:

\[
a\preceq b
\iff a=b\text{ hoặc có đường đi có hướng từ }a\text{ đến }b.
\]

Quan hệ này là bao đóng phản xạ và bắc cầu của các cạnh phụ thuộc.

Thứ tự nghiêm ngặt tương ứng là:

\[
a\prec b
\iff a\ne b\text{ và }a\preceq b.
\]

Khi đó \(a\prec b\) có nghĩa là \(a\) bắt buộc phải đứng trước \(b\).

### 1.2. Vì sao phải loại chu trình?

Nếu đồ thị phụ thuộc không có chu trình, quan hệ \(\preceq\) là thứ tự bộ phận:

- **Phản xạ:** \(a\preceq a\) theo định nghĩa.
- **Bắc cầu:** ghép đường đi từ \(a\) đến \(b\) với đường đi từ \(b\) đến \(c\) cho quan hệ \(a\preceq c\).
- **Phản đối xứng:** nếu hai đỉnh khác nhau cùng đạt tới nhau, các đường đi tạo thành một chu trình, trái giả thiết.

Một đồ thị có hướng không chu trình được gọi là **DAG** (*directed acyclic graph*).

Với chu trình:

\[
a\to b\to c\to a,
\]

không thể có một thứ tự thực hiện tuần tự mà mỗi công việc đều hoàn thành sau mọi tiền nhiệm của nó. Theo thứ tự trước–sau, ta sẽ phải có:

\[
a<b<c<a,
\]

một điều bất khả thi.

## 2. Ví dụ xuyên suốt: sáu công việc phát triển phần mềm

Xét các công việc:

| Ký hiệu | Công việc | Tiền nhiệm trực tiếp |
|---|---|---|
| \(A\) | Thống nhất giao diện API | Không có |
| \(B\) | Chuẩn bị lược đồ dữ liệu | Không có |
| \(C\) | Triển khai phần khách | \(A\) |
| \(D\) | Triển khai phần máy chủ | \(A,B\) |
| \(E\) | Kiểm thử tích hợp | \(C,D\) |
| \(F\) | Đóng gói bản phát hành | \(E\) |

Đồ thị phụ thuộc:

```mermaid
flowchart LR
    A["A: Giao diện API"] --> C["C: Phần khách"]
    A --> D["D: Phần máy chủ"]
    B["B: Lược đồ dữ liệu"] --> D
    C --> E["E: Kiểm thử tích hợp"]
    D --> E
    E --> F["F: Đóng gói"]
```

Một số quan hệ trong thứ tự bộ phận:

\[
A\prec C,\quad A\prec D,\quad B\prec D,
\quad C\prec E,\quad D\prec E,\quad E\prec F.
\]

Ngoài ra còn có các quan hệ gián tiếp như \(A\prec E\), \(A\prec F\), \(B\prec E\), \(C\prec F\).

Các cặp \(A,B\), \(B,C\), \(C,D\) không so sánh được theo thứ tự này. Ví dụ, không có đường đi từ \(C\) đến \(D\), cũng không có đường đi từ \(D\) đến \(C\).

“Không so sánh được” chỉ nói rằng mô hình không yêu cầu thứ tự bắt buộc giữa hai công việc. Khả năng chạy chúng cùng lúc còn phụ thuộc nguồn lực và các ràng buộc đã được mô hình hóa đầy đủ hay chưa.

## 3. Định nghĩa thứ tự tuyến tính mở rộng

Cho tập có thứ tự bộ phận \((T,\preceq)\). Một thứ tự toàn phần \(\leq_L\) trên chính tập \(T\) là **thứ tự tuyến tính mở rộng** của \(\preceq\) nếu:

\[
a\preceq b\Longrightarrow a\leq_L b.
\]

Điều kiện “mở rộng” có nghĩa là giữ mọi quan hệ đã có, rồi bổ sung cách so sánh cho các cặp trước đó không so sánh được.

Với tập hữu hạn gồm \(n\) phần tử, ta thường biểu diễn bằng một hoán vị:

\[
t_1,t_2,\ldots,t_n.
\]

Gọi \(\operatorname{pos}(t_i)=i\). Trình tự này hợp lệ khi:

\[
a\prec b\Longrightarrow
\operatorname{pos}(a)<\operatorname{pos}(b).
\]

Mỗi công việc phải xuất hiện đúng một lần. Đây chính là một **thứ tự tô pô** của DAG phụ thuộc.

### 3.1. Các trình tự hợp lệ khác nhau

Với ví dụ trên, cả ba trình tự sau đều là tuyến tính mở rộng:

```text
A, B, C, D, E, F
B, A, D, C, E, F
A, C, B, D, E, F
```

Ở trình tự thứ ba, \(C\) đứng trước \(B\). Điều này hợp lệ vì \(C\) chỉ cần \(A\), còn \(B\) chưa cần hoàn thành cho đến trước \(D\).

Ngược lại:

```text
A, B, D, E, C, F
```

không hợp lệ vì \(E\) đứng trước \(C\), trong khi \(C\prec E\).

### 3.2. Quan hệ được thêm không trở thành phụ thuộc thực

Trong danh sách `A, B, C, D, E, F`, ta có \(A<_L B\). Nhưng từ đó không được suy ra \(A\prec B\) trong mô hình ban đầu.

Một trình tự tuần tự phải chọn một bên đứng trước, dù hai công việc vốn không có quan hệ bắt buộc. Sự lựa chọn đó có thể đến từ quy tắc ưu tiên, tên công việc hoặc yêu cầu tái lập kết quả, thay vì từ phụ thuộc.

Đây là ý nghĩa cốt lõi của tuyến tính mở rộng: **một cách hoàn thiện thứ tự còn thiếu so sánh**, đồng thời bảo toàn những so sánh bắt buộc.

## 4. Phần tử tối tiểu là công việc có thể chọn tiếp

Trong tập có thứ tự, \(m\) là **phần tử tối tiểu** nếu không có phần tử khác \(x\) thỏa \(x\prec m\).

Với đồ thị phụ thuộc, phần tử tối tiểu tương ứng với công việc không có tiền nhiệm trong tập công việc còn lại, tức bậc vào bằng \(0\) sau khi đã loại các công việc hoàn thành.

Tập có thể có nhiều phần tử tối tiểu. Ban đầu ở ví dụ trên, cả \(A\) lẫn \(B\) đều tối tiểu.

Không cần tồn tại phần tử nhỏ nhất. Phần tử nhỏ nhất phải nằm dưới mọi phần tử khác; \(A\) không có tính chất đó vì \(A\) và \(B\) không so sánh được.

Sau khi hoàn thành \(A\), phần tử tối tiểu của phần còn lại là \(B\) và \(C\). Sau khi hoàn thành thêm \(B\), cả \(C\) và \(D\) đều có thể được chọn.

Điều quan trọng là xét **phần còn lại** của bài toán, không chỉ các đỉnh có bậc vào bằng \(0\) trong đồ thị ban đầu.

## 5. Vì sao mọi thứ tự bộ phận hữu hạn đều có tuyến tính mở rộng?

Có thể chứng minh bằng quy nạp theo số phần tử.

### 5.1. Bổ đề: tập hữu hạn không rỗng có phần tử tối tiểu

Chọn một phần tử bất kỳ. Nếu nó chưa tối tiểu, chọn một phần tử nhỏ hơn nó; tiếp tục như vậy.

Ta không thể gặp lại một phần tử cũ trong một chuỗi giảm nghiêm ngặt, vì điều đó tạo quan hệ nghiêm ngặt từ một phần tử trở về chính nó. Do tập hữu hạn, quá trình phải dừng tại một phần tử không còn phần tử nào nhỏ hơn, tức một phần tử tối tiểu.

### 5.2. Bước quy nạp

- Tập rỗng có trình tự rỗng; tập một phần tử có trình tự hiển nhiên.
- Giả sử mọi thứ tự bộ phận có \(n-1\) phần tử đều có tuyến tính mở rộng.
- Với tập \(n\) phần tử, chọn phần tử tối tiểu \(m\), rồi bỏ \(m\).
- Theo giả thiết quy nạp, phần còn lại có một tuyến tính mở rộng.
- Đặt \(m\) vào đầu trình tự đó.

Không có công việc nào bắt buộc phải đứng trước \(m\), vì \(m\) tối tiểu. Các quan hệ giữa những phần tử còn lại được giữ bởi giả thiết quy nạp. Vậy trình tự mới hợp lệ.

Chứng minh này cũng chỉ ra một thuật toán: lặp việc chọn một phần tử tối tiểu rồi loại nó.

## 6. Thuật toán Kahn: xây thứ tự từ các công việc sẵn sàng

Thuật toán Kahn hiện thực hóa trực tiếp ý tưởng trên.

1. Tính bậc vào của từng đỉnh.
2. Đưa mọi đỉnh bậc vào \(0\) vào tập `ready`.
3. Lấy một đỉnh \(u\) từ `ready`, thêm vào kết quả.
4. Loại các cạnh đi ra từ \(u\): giảm bậc vào của từng đỉnh kế tiếp.
5. Nếu đỉnh nào vừa có bậc vào \(0\), đưa nó vào `ready`.
6. Lặp đến khi `ready` rỗng.

Nếu kết quả chứa tất cả đỉnh, ta thu được tuyến tính mở rộng. Nếu còn đỉnh chưa xử lý, đồ thị có chu trình.

### 6.1. Một lần chạy trên ví dụ

Giả sử khi có nhiều lựa chọn, ta ưu tiên thứ tự chữ cái:

| Bước | `ready` trước khi chọn | Chọn | Kết quả đã tạo |
|---|---|---|---|
| 1 | \(\{A,B\}\) | \(A\) | \(A\) |
| 2 | \(\{B,C\}\) | \(B\) | \(A,B\) |
| 3 | \(\{C,D\}\) | \(C\) | \(A,B,C\) |
| 4 | \(\{D\}\) | \(D\) | \(A,B,C,D\) |
| 5 | \(\{E\}\) | \(E\) | \(A,B,C,D,E\) |
| 6 | \(\{F\}\) | \(F\) | \(A,B,C,D,E,F\) |

Lựa chọn chữ cái tạo kết quả xác định. Nó không làm cho thứ tự bộ phận ban đầu có một tuyến tính mở rộng duy nhất.

### 6.2. Bất biến giúp chứng minh thuật toán đúng

Trong mỗi vòng lặp:

- Danh sách kết quả chỉ chứa các đỉnh đã chọn, mỗi đỉnh đúng một lần.
- Bậc vào đang lưu của một đỉnh chưa chọn bằng số cạnh từ các đỉnh chưa chọn đi vào nó.
- Một đỉnh trong `ready` không còn tiền nhiệm chưa xử lý.

Vì vậy, mỗi đỉnh được thêm vào kết quả đều xuất hiện sau tất cả tiền nhiệm trực tiếp. Theo tính bắc cầu, nó cũng xuất hiện sau mọi tiền nhiệm gián tiếp.

Nếu `ready` rỗng mà còn đỉnh, mỗi đỉnh trong phần còn lại đều có ít nhất một cạnh đi vào từ phần còn lại. Lần ngược các tiền nhiệm trong một tập hữu hạn cuối cùng phải lặp lại một đỉnh, tạo chu trình.

### 6.3. Độ phức tạp

Với hàng đợi thông thường và danh sách kề:

\[
O(|V|+|E|)
\]

thời gian, vì mỗi đỉnh được lấy ra một lần và mỗi cạnh được xử lý một lần. Bộ nhớ phụ, tính cả danh sách kề và kết quả, là \(O(|V|+|E|)\).

Nếu dùng hàng đợi ưu tiên để luôn chọn đỉnh có mã nhỏ nhất, chi phí thành:

\[
O(|E|+|V|\log|V|).
\]

Sự đánh đổi này mua tính xác định theo quy tắc ưu tiên đã chọn.

## 7. Minh họa bằng Java

Đoạn mã dùng các đỉnh đánh số từ `0` đến `n - 1`. Mỗi cạnh `{u, v}` nghĩa là `u` phải đứng trước `v`.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.PriorityQueue;
import java.util.Queue;

public class DependencyOrder {
    static List<Integer> topologicalOrder(int n, int[][] edges) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be nonnegative");
        }

        List<List<Integer>> next = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            next.add(new ArrayList<>());
        }
        int[] indegree = new int[n];

        for (int[] edge : edges) {
            if (edge == null || edge.length != 2) {
                throw new IllegalArgumentException("Invalid edge");
            }
            int u = edge[0];
            int v = edge[1];
            if (u < 0 || u >= n || v < 0 || v >= n) {
                throw new IllegalArgumentException("Unknown vertex");
            }
            next.get(u).add(v);
            indegree[v]++;
        }

        Queue<Integer> ready = new PriorityQueue<>();
        for (int v = 0; v < n; v++) {
            if (indegree[v] == 0) {
                ready.add(v);
            }
        }

        List<Integer> order = new ArrayList<>();
        while (!ready.isEmpty()) {
            int u = ready.remove();
            order.add(u);

            for (int v : next.get(u)) {
                indegree[v]--;
                if (indegree[v] == 0) {
                    ready.add(v);
                }
            }
        }

        if (order.size() != n) {
            throw new IllegalArgumentException("Dependency cycle");
        }
        return order;
    }

    public static void main(String[] args) {
        // 0=A, 1=B, 2=C, 3=D, 4=E, 5=F
        int[][] dependencies = {
            {0, 2}, {0, 3}, {1, 3},
            {2, 4}, {3, 4}, {4, 5}
        };
        System.out.println(topologicalOrder(6, dependencies));
        // [0, 1, 2, 3, 4, 5]
    }
}
```

Đoạn mã giả định mảng `edges` khác `null`. Cạnh lặp được đếm và giảm bậc vào tương ứng, nên không làm thay đổi kết quả hợp lệ; tuy nhiên, chúng vẫn tốn thêm thời gian xử lý.

Một cạnh tự khép `{u, u}` là một chu trình và sẽ bị phát hiện. Các đỉnh không có cạnh vẫn được đưa vào kết quả vì danh sách đỉnh được xác định độc lập bằng `n`.

Nếu phát hiện chu trình, danh sách đỉnh chưa xử lý có thể gồm cả những đỉnh chỉ phụ thuộc gián tiếp vào chu trình. Không được kết luận tất cả đỉnh còn lại đều nằm trên chu trình; tìm chính xác một chu trình cần thêm bước truy vết.

## 8. Kiểm tra một trình tự cho trước

Để kiểm tra một danh sách có phải tuyến tính mở rộng:

1. Xác nhận danh sách chứa đúng mọi đỉnh, mỗi đỉnh một lần.
2. Lập bảng \(\operatorname{pos}(v)\) cho từng đỉnh.
3. Với mỗi cạnh \(u\to v\), kiểm tra \(\operatorname{pos}(u)<\operatorname{pos}(v)\).

Chỉ cần kiểm tra các cạnh đã biểu diễn đồ thị, không phải liệt kê mọi quan hệ bắc cầu. Nếu mọi cạnh trên một đường đi đều đi từ vị trí nhỏ đến vị trí lớn, hai đầu đường đi cũng theo đúng chiều đó.

Với bảng vị trí, phép kiểm tra tốn \(O(|V|+|E|)\) thời gian. Việc so sánh vị trí chỉ có ý nghĩa sau khi đã kiểm tra đủ đỉnh và không trùng lặp.

## 9. Khi nào tuyến tính mở rộng là duy nhất?

Với một thứ tự bộ phận hữu hạn, các phát biểu sau tương đương:

- Có đúng một tuyến tính mở rộng.
- Thứ tự bộ phận thực ra đã là thứ tự toàn phần.
- Trong quá trình Kahn, ở mỗi bước khi còn đỉnh, có đúng một đỉnh sẵn sàng.

Nếu tại một bước có hai đỉnh sẵn sàng khác nhau \(u,v\), ta có thể chọn \(u\) rồi \(v\), hoặc chọn \(v\) rồi \(u\). Vì cả hai đều không còn tiền nhiệm trong phần còn lại, không có cạnh phụ thuộc bắt buộc một đỉnh chờ đỉnh kia. Sau khi bỏ cả hai, phần còn lại giống nhau và có thể tiếp tục sắp xếp. Ta thu được ít nhất hai tuyến tính mở rộng.

Nếu mọi bước chỉ có một lựa chọn, mọi trình tự hợp lệ buộc phải lấy đỉnh đó, nên kết quả duy nhất.

### 9.1. Quy tắc phá hòa không chứng minh tính duy nhất

Một chương trình luôn trả cùng danh sách vì ưu tiên mã nhỏ nhất vẫn có thể đang chọn một trong rất nhiều kết quả hợp lệ. Cần phân biệt:

- **Kết quả xác định của thuật toán:** cùng đầu vào cho cùng đầu ra theo quy tắc chọn.
- **Kết quả duy nhất của bài toán:** không tồn tại tuyến tính mở rộng khác.

Với phản xích \(n\) phần tử, mọi hoán vị đều hợp lệ, nên có \(n!\) tuyến tính mở rộng. Với một chuỗi \(n\) phần tử, chỉ có một.

## 10. Một trình tự không thể hiện hết cấu trúc phụ thuộc

Nếu chỉ nhìn thấy danh sách `A, B, C, D, E, F`, ta chưa thể biết việc đặt \(A\) trước \(B\) có bắt buộc hay chỉ là lựa chọn.

Trong trường hợp hữu hạn, quan hệ ban đầu có thể được mô tả bằng **tất cả** các tuyến tính mở rộng:

\[
a\preceq b
\iff a\text{ đứng không sau }b
\text{ trong mọi tuyến tính mở rộng}.
\]

Với \(a\ne b\), “đứng không sau” trở thành “đứng trước”.

Một chiều đúng ngay từ định nghĩa: mọi quan hệ phụ thuộc phải được bảo toàn trong mọi tuyến tính mở rộng.

Để hiểu chiều còn lại, xét hai phần tử không so sánh được \(a,b\). Ta có thể bổ sung yêu cầu \(a\prec b\) mà không tạo chu trình, vì nếu đã có đường đi từ \(b\) đến \(a\), chúng đã so sánh được. DAG mới có một thứ tự tô pô, cho tuyến tính mở rộng đặt \(a\) trước \(b\).

Tương tự, bổ sung \(b\prec a\) cho một tuyến tính mở rộng theo chiều ngược lại. Vì vậy không bên nào bắt buộc đứng trước bên kia trong mọi kết quả.

Tính chất này giải thích tại sao việc lưu chỉ một danh sách sắp xếp làm mất thông tin về những lựa chọn còn tự do. Trong thực tế, thường lưu đồ thị phụ thuộc và tính một thứ tự khi cần, thay vì coi danh sách đó là toàn bộ mô hình.

## 11. Tuyến tính mở rộng và thực hiện song song

Một tuyến tính mở rộng là một trình tự tuần tự. Nó không quy định thời điểm bắt đầu, thời lượng hay số người xử lý.

Trong DAG, hai công việc có thể cùng sẵn sàng. Nếu không có xung đột tài nguyên và mô hình đã chứa đủ các ràng buộc bắt buộc, chúng có thể chạy song song.

### 11.1. Chuỗi và phản xích

- Một **chuỗi** gồm các công việc đôi một so sánh được. Chúng bị ép theo thứ tự phụ thuộc.
- Một **phản xích** gồm các công việc đôi một không so sánh được. Quan hệ phụ thuộc không ép thứ tự giữa chúng.

Các công việc đang sẵn sàng tại một thời điểm tạo thành một phản xích trong phần còn lại. Tuy nhiên, một phản xích tùy ý chưa chắc đã sẵn sàng ngay từ đầu, vì mỗi công việc có thể còn các tiền nhiệm riêng.

Trong ví dụ, \(C,D\) không so sánh được, nhưng \(C\) phải chờ \(A\), còn \(D\) phải chờ cả \(A,B\).

### 11.2. Chia lớp là một cách thể hiện phụ thuộc

Nếu lấy đồng thời mọi đỉnh tối tiểu rồi loại chúng theo từng lượt, ví dụ được chia thành:

```text
Lớp 0: A, B
Lớp 1: C, D
Lớp 2: E
Lớp 3: F
```

Các đỉnh trong cùng lớp không phụ thuộc nhau. Nhưng việc đợi toàn bộ một lớp xong mới chuyển lớp có thể tạo thời gian chờ không cần thiết khi thời lượng khác nhau. Nếu \(A\) đã xong trước \(B\), \(C\) có thể bắt đầu mà không cần chờ \(B\).

### 11.3. Thời lượng và đường găng

Giả sử thời lượng các công việc lần lượt là:

\[
d(A)=2,\ d(B)=3,\ d(C)=4,
\ d(D)=2,\ d(E)=1,\ d(F)=1.
\]

Giả sử có đủ tài nguyên để chạy đồng thời mọi công việc sẵn sàng. Thời điểm bắt đầu sớm nhất của \(v\) là:

\[
\operatorname{start}(v)
=\max_{u\to v}\operatorname{finish}(u),
\]

với giá trị \(0\) khi \(v\) không có tiền nhiệm. Sau đó:

\[
\operatorname{finish}(v)=\operatorname{start}(v)+d(v).
\]

Duyệt các đỉnh theo một thứ tự tô pô bảo đảm mọi giá trị tiền nhiệm đã có trước khi tính cho đỉnh hiện tại:

| Công việc | Bắt đầu sớm nhất | Kết thúc sớm nhất |
|---|---:|---:|
| \(A\) | 0 | 2 |
| \(B\) | 0 | 3 |
| \(C\) | 2 | 6 |
| \(D\) | 3 | 5 |
| \(E\) | 6 | 7 |
| \(F\) | 7 | 8 |

Đường \(A\to C\to E\to F\) có tổng thời lượng \(8\), là một đường găng trong ví dụ. Tổng thời lượng mọi công việc là \(13\), nhưng không bắt buộc phải thực hiện tuần tự cả \(13\) đơn vị thời gian.

Một thứ tự tô pô giúp tính toán các đại lượng trên DAG; bản thân nó chưa giải bài toán tối ưu lịch với số máy hữu hạn, giới hạn nhân lực hoặc chi phí chuyển đổi.

## 12. Xử lý chu trình cần hiểu lại mô hình

Nếu yêu cầu phụ thuộc tạo chu trình, đổi cách phá hòa không thể tạo một thứ tự tô pô hợp lệ. Cần xem lại ý nghĩa của các cạnh.

Ví dụ, hai module có thể tham chiếu kiểu dữ liệu của nhau nhưng không nhất thiết phải hoàn thành dựng riêng lẻ theo mô hình một chiều đã chọn. Có thể cần tách giao diện chung, thay ranh giới công việc hoặc xử lý một nhóm cùng nhau, tùy ngữ nghĩa thực tế.

Về đồ thị, có thể gom mỗi **thành phần liên thông mạnh** thành một đỉnh. Đồ thị thu gọn luôn là DAG và có thứ tự tô pô giữa các nhóm. Nhưng thao tác này chỉ giải quyết thứ tự **giữa các nhóm**. Nó không tự tạo ra thứ tự hợp lệ bên trong một chu trình nếu các cạnh vẫn có nghĩa “phải hoàn thành trước”.

Nếu chỉ xét quan hệ đạt tới trên đồ thị có chu trình, ta có quan hệ phản xạ và bắc cầu nhưng có thể mất phản đối xứng. Sau khi đồng nhất những đỉnh đạt tới lẫn nhau, các lớp tương đương mới tạo thành một tập có thứ tự bộ phận.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mỗi cạnh trực tiếp đã tạo thành toàn bộ thứ tự | Thứ tự còn chứa phản xạ và các phụ thuộc gián tiếp |
| Không có cạnh giữa hai đỉnh nghĩa là không phụ thuộc | Có thể vẫn có đường đi gián tiếp |
| Không so sánh được nghĩa là chắc chắn chạy cùng lúc được | Còn cần xét thời điểm sẵn sàng, tài nguyên và độ đầy đủ của mô hình |
| Chọn thứ tự chữ cái làm bài toán có kết quả duy nhất | Quy tắc đó chỉ chọn xác định một kết quả hợp lệ |
| Một danh sách hợp lệ thể hiện mọi phụ thuộc bắt buộc | Nó còn chứa các lựa chọn thứ tự không bị bắt buộc |
| Đỉnh chưa xử lý khi Kahn dừng đều nằm trên chu trình | Có thể có cả các đỉnh chỉ phụ thuộc vào chu trình |
| Gom chu trình thành nhóm giải quyết luôn phụ thuộc nội bộ | Đồ thị thu gọn chỉ cung cấp thứ tự giữa các nhóm |
| Có thứ tự tô pô là đã có lịch tối ưu | Lập lịch còn cần thời lượng và ràng buộc nguồn lực |

## 14. Bài tập tự kiểm tra

### Bài 1. Phân biệt cạnh và quan hệ thứ tự

Cho các cạnh \(P\to Q\), \(Q\to R\). Liệt kê các cặp trong thứ tự không nghiêm ngặt \(\preceq\).

**Đáp án:**

\[
(P,P),(Q,Q),(R,R),(P,Q),(Q,R),(P,R).
\]

Cặp \((P,R)\) đến từ tính bắc cầu, không cần là cạnh trực tiếp.

### Bài 2. Liệt kê mọi tuyến tính mở rộng

Cho ba công việc \(X,Y,Z\), với \(X\prec Z\), \(Y\prec Z\), còn \(X,Y\) không so sánh được.

**Đáp án:** Có hai trình tự: `X, Y, Z` và `Y, X, Z`. Công việc \(Z\) phải đứng cuối, còn hai vị trí đầu có thể đổi chỗ.

### Bài 3. Tìm vi phạm

Với các cạnh \(A\to C\), \(B\to C\), \(C\to D\), trình tự `A, C, B, D` có hợp lệ không?

**Đáp án:** Không. Cạnh \(B\to C\) yêu cầu \(B\) đứng trước \(C\), nhưng danh sách đặt ngược lại.

### Bài 4. Kiểm tra tính duy nhất

Một lần chạy Kahn có các kích thước tập `ready` trước mỗi lần chọn là \(1,1,2,1,1\). Có thể kết luận tuyến tính mở rộng duy nhất không?

**Đáp án:** Không. Giả sử đồ thị là DAG và quá trình xử lý hết mọi đỉnh, bước có hai đỉnh sẵn sàng tạo ít nhất hai lựa chọn hợp lệ, nên có nhiều tuyến tính mở rộng.

### Bài 5. Bổ sung cạnh dư thừa

Đồ thị có cạnh \(A\to B\), \(B\to C\). Nếu bổ sung cạnh \(A\to C\), tập tuyến tính mở rộng có thay đổi không?

**Đáp án:** Không. Mọi trình tự đã phải đặt \(A\) trước \(B\) và \(B\) trước \(C\), nên đã đặt \(A\) trước \(C\). Cạnh mới chỉ biểu diễn rõ một quan hệ đã có trong bao đóng bắc cầu.

### Bài 6. Nhận diện việc không thể suy ra

Biết một công cụ trả về thứ tự `M, N, P`. Có thể suy ra \(M\) là tiền nhiệm bắt buộc của \(N\) không?

**Đáp án:** Không. Cần biết đồ thị hoặc quan hệ ban đầu. Có thể \(M,N\) không so sánh được và công cụ chỉ ưu tiên tên nhỏ hơn.

## 15. Các mốc cần nắm

Thứ tự phụ thuộc biểu diễn các yêu cầu bắt buộc bằng quan hệ đạt tới trong DAG, kèm phản xạ khi dùng thứ tự không nghiêm ngặt. Tuyến tính mở rộng chọn một trình tự đầy đủ, giữ mọi phụ thuộc và bổ sung cách sắp các công việc vốn không so sánh được.

Mọi thứ tự bộ phận hữu hạn đều có tuyến tính mở rộng. Chứng minh bằng cách chọn phần tử tối tiểu dẫn trực tiếp đến thuật toán Kahn. Khi sử dụng kết quả, cần giữ rõ ba lớp ý nghĩa: quan hệ bắt buộc của mô hình, lựa chọn thứ tự do thuật toán tạo ra và lịch thực thi với thời lượng cùng nguồn lực cụ thể.