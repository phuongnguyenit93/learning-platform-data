# Phân tích kết nối động với xóa cạnh và hoàn tác theo thời gian

## 1. Vì sao xóa cạnh khó hơn thêm cạnh?

Cho một đồ thị vô hướng thay đổi theo thời gian. Các thao tác có thể là:

- Thêm một cạnh.
- Xóa một cạnh đang tồn tại.
- Hỏi hai đỉnh có cùng thành phần liên thông không.
- Hỏi hiện có bao nhiêu thành phần liên thông.

Nếu chỉ có thêm cạnh, cấu trúc **DSU — Disjoint Set Union** giải quyết trực tiếp:

- Mỗi đỉnh ban đầu thuộc một tập.
- Thêm cạnh \(u-v\) thì hợp nhất tập của \(u,v\).
- Hai đỉnh liên thông khi có cùng gốc đại diện.

Khi xóa cạnh, DSU thông thường không đủ thông tin để biết một thành phần phải tách thế nào. Một cạnh bị xóa có thể:

- Là cầu, làm một thành phần tách thành hai.
- Nằm trong chu trình, không làm thay đổi kết nối.
- Là một trong nhiều cạnh song song, trong khi cạnh khác vẫn giữ hai đầu liên thông.

DSU chỉ giữ phân hoạch thành các tập, không giữ mọi đường thay thế trong đồ thị.

Một hướng hiệu quả trong lập trình thi đấu là xử lý **offline**: đọc trước toàn bộ thao tác, tìm khoảng thời gian sống của mỗi cạnh, rồi duyệt một cấu trúc theo thời gian với **DSU có hoàn tác**.

Ý tưởng cốt lõi:

> Thay vì buộc DSU xóa một cạnh bất kỳ, tổ chức quá trình tính toán sao cho mọi thay đổi đều được thêm vào rồi hoàn tác theo thứ tự ngược.

## 2. Xác định phạm vi của bài kết nối động

### 2.1. Đồ thị vô hướng và tính liên thông

Hai đỉnh \(u,v\) liên thông nếu tồn tại một đường đi vô hướng nối chúng. Không cần cạnh trực tiếp giữa chúng.

Đỉnh luôn liên thông với chính nó, kể cả khi cô lập. Với \(n\) đỉnh và không có cạnh, có \(n\) thành phần liên thông.

Bài học không xét thành phần liên thông mạnh của đồ thị có hướng. DSU hợp nhất hai đầu một cung sẽ bỏ mất chiều, nên không giải được bài liên thông mạnh động.

### 2.2. Trọng số không tham gia câu hỏi ở đây

Các truy vấn trong bài chỉ quan tâm có đường nối hay không và số thành phần. Nếu đầu vào có trọng số nhưng truy vấn kết nối không dùng nó, có thể bỏ trọng số trong cấu trúc kết nối.

Ngược lại, kết nối động không tự giải được:

- Cây khung nhỏ nhất động.
- Khoảng cách ngắn nhất động.
- Cạnh cầu động.
- Hai đỉnh có kết nối bằng đường thỏa một ngưỡng thay đổi theo truy vấn.

Các bài đó cần thông tin hoặc phép tổ chức bổ sung. Việc cùng xuất hiện thao tác thêm, xóa cạnh không có nghĩa cùng dùng nguyên một bộ DSU rollback là đủ.

### 2.3. Ba trường hợp theo loại thao tác

| Chuỗi thao tác | Hướng xử lý thường phù hợp |
|---|---|
| Chỉ thêm cạnh và hỏi | DSU thông thường, xử lý xuôi |
| Chỉ xóa cạnh và hỏi, biết trước chuỗi | Xử lý ngược thời gian, biến xóa thành thêm |
| Vừa thêm vừa xóa, biết trước chuỗi | Khoảng sống cạnh, cây đoạn thời gian, DSU rollback |
| Phải trả lời online và chưa biết thao tác tương lai | Cần cấu trúc kết nối động phù hợp; phương án offline trong bài chưa áp dụng trực tiếp |

Việc đọc trước không chỉ là một chi tiết cài đặt. Nó là điều kiện để xác định chính xác mỗi cạnh tồn tại từ lúc nào đến lúc nào.

## 3. Tại sao không thể “tách DSU” bằng một phép gán cha?

### 3.1. Cây cha DSU không phải đồ thị gốc

Giả sử lần lượt thêm:

~~~text
0 -- 1
1 -- 2
0 -- 2
~~~

Sau hai cạnh đầu, cả ba đỉnh đã cùng tập. Cạnh thứ ba không tạo thêm phép hợp nhất thành công, vì hai đầu đã cùng gốc.

Nếu xóa cạnh \(0-1\), đồ thị vẫn liên thông qua \(0-2-1\).

Nhưng DSU không ghi trong cây cha rằng cạnh dư \(0-2\) là một đường thay thế. Các liên kết cha được chọn để quản lý tập, không nhất thiết trùng cạnh đồ thị.

Đặt một đỉnh thành gốc mới theo cạnh bị xóa có thể tách sai thành phần.

### 3.2. Nén đường đi còn thay đổi nhiều liên kết

Một lần tìm gốc có nén đường đi có thể gán nhiều cha mới. Các liên kết đó phản ánh tối ưu cấu trúc DSU, không phải thao tác thêm cạnh tương ứng một-một.

Muốn hoàn tác chính xác mọi phép sửa phải ghi đủ lịch sử. Cách đơn giản trong bài là bỏ nén đường đi và dùng hợp nhất theo kích thước.

### 3.3. Xóa cạnh bất kỳ khác hoàn tác thao tác gần nhất

**Rollback** trả cấu trúc về một trạng thái cũ bằng cách đảo ngược các thay đổi cuối cùng, theo kiểu LIFO.

Nếu thêm các cạnh A, B, C rồi muốn xóa A nhưng giữ B, C, không thể chỉ rollback một lần để đạt điều đó. Rollback sẽ bắt đầu từ thay đổi mới nhất.

Ta cần tổ chức lại bài theo thời gian để tạo các nhánh tính toán:

- Trên một nhánh, thêm các cạnh cần cho khoảng thời gian đó.
- Xử lý xong nhánh thì hoàn tác toàn bộ thay đổi của nhánh.
- Sang nhánh kế tiếp từ trạng thái cha sạch.

Cây đoạn trên trục thời gian cung cấp đúng thứ tự vào và ra như vậy.

## 4. Trường hợp chỉ xóa: đảo thời gian để dùng DSU thường

### 4.1. Bắt đầu từ đồ thị cuối cùng

Giả sử ban đầu có một tập cạnh, sau đó chỉ có:

- `DEL id`: xóa cạnh theo mã.
- `ASK u v`: hỏi kết nối.

Biết trước mọi thao tác và mỗi lần xóa đều hợp lệ.

Ta xác định các cạnh còn tồn tại sau thao tác cuối cùng, xây DSU từ chúng, rồi đọc thao tác theo chiều ngược:

- Một truy vấn vẫn là truy vấn trên trạng thái hiện tại.
- Gặp `DEL id` thì thêm lại cạnh đó bằng `unite`.

Đảo thời gian biến xóa thành thêm, nên DSU thông thường có nén đường đi dùng được.

### 4.2. Trạng thái khi duyệt ngược

Gọi \(G_t\) là đồ thị sau thao tác thứ \(t\).

Khi bắt đầu xử lý thao tác \(t\) theo chiều ngược, DSU biểu diễn \(G_t\).

- Nếu thao tác \(t\) là hỏi, đồ thị không đổi; đọc đáp án ngay.
- Nếu thao tác \(t\) là xóa cạnh, thêm lại nó đưa DSU về \(G_{t-1}\).

Các đáp án được thu theo chiều ngược nên phải đảo lại trước khi in, hoặc lưu theo chỉ số truy vấn.

### 4.3. Vì sao không giải luôn trường hợp vừa thêm vừa xóa?

Đảo thời gian:

- Xóa trở thành thêm.
- Nhưng thêm lại trở thành xóa.

Nếu chuỗi gốc có cả hai, chuỗi đảo vẫn có xóa. DSU thường vẫn chưa đủ.

Phương pháp xử lý ngược rất mạnh khi mọi thay đổi đều là xóa, nhưng không thay thế phương pháp tổng quát của các phần sau.

### 4.4. Độ phức tạp

Với \(m\) cạnh đầu và \(q\) thao tác, cách đảo thời gian có thể đạt gần tuyến tính:

\[
O\bigl((n+m+q)\alpha(n)\bigr),
\]

ngoài chi phí tra mã hoặc đọc dữ liệu, với \(\alpha\) là hàm ngược Ackermann.

Nếu chỉ có xóa và hỏi, không cần dựng cây đoạn thời gian hay DSU rollback chỉ vì đó là phương án tổng quát hơn.

## 5. Quy ước thời gian và mã cạnh

### 5.1. Một lá cho một thao tác

Đánh số thao tác:

\[
t=0,1,\ldots,q-1.
\]

Lá thời gian \(t\) biểu diễn đồ thị **sau khi thực hiện thao tác \(t\)**.

Mỗi thời điểm chỉ có một thao tác. Nếu thao tác là hỏi, trạng thái đồ thị không đổi, nên đồ thị sau thao tác cũng là đồ thị được dùng để trả lời.

Cách hiểu này cần giữ nhất quán ở mọi khoảng sống.

### 5.2. Khoảng nửa mở \([l,r)\)

Một cạnh được thêm ở thời điểm \(l\), xóa ở thời điểm \(r\), sẽ hoạt động trên:

\[
[l,r).
\]

Nghĩa là nó có mặt tại các lá:

\[
l,l+1,\ldots,r-1,
\]

và không có mặt tại lá \(r\), vì thao tác xóa tại đó đã hoàn tất.

Các cạnh ban đầu bắt đầu ở \(0\). Cạnh còn sống sau mọi thao tác kết thúc ở \(q\).

Ví dụ:

~~~text
t = 2: ADD cạnh e
t = 7: REM cạnh e
~~~

Khoảng sống là \([2,7)\).

Một cạnh ban đầu bị xóa ngay ở \(t=0\) có khoảng \([0,0)\), rỗng trong các trạng thái cần xử lý. Trước thao tác đầu tiên nó có tồn tại, nhưng không có lá riêng cho thời điểm trước đó theo quy ước của bài.

### 5.3. Dùng mã để xử lý cạnh song song

Chương trình mẫu dùng:

~~~text
ADD id u v
REM id
~~~

Mỗi mã có nhiều nhất một cạnh đang hoạt động tại một thời điểm. Có thể dùng lại mã sau khi cạnh cũ đã bị xóa; lần thêm mới cung cấp lại hai đầu mút và tạo một khoảng sống mới.

Các mã khác nhau có thể nối cùng hai đỉnh. Xóa một mã chỉ xóa cạnh tương ứng, không xóa các cạnh song song khác.

Nếu đề dùng thao tác theo cặp \((u,v)\), cần xác định:

- Đồ thị đơn, mỗi cặp tối đa một cạnh?
- Hay có nhiều bản sao, xóa một bản?
- Xóa cạnh không tồn tại có được phép không?

Không tự dùng một tập cặp đỉnh cho bài đa đồ thị rồi làm mất số bản sao.

### 5.4. Nhật ký đang hoạt động

Dùng một ánh xạ từ mã cạnh sang:

~~~text
(đỉnh u, đỉnh v, thời điểm bắt đầu)
~~~

Khi thêm:

- Ghi bản mới với thời điểm bắt đầu \(t\).

Khi xóa:

- Lấy bản đang hoạt động.
- Tạo khoảng \([start,t)\).
- Xóa mã khỏi ánh xạ.

Sau khi đọc hết:

- Mỗi bản còn trong ánh xạ tạo khoảng \([start,q)\).

Một cặp đỉnh được thêm, xóa rồi thêm lại tạo nhiều khoảng rời nhau. Không gộp cả quá trình thành một khoảng lớn, vì cạnh phải vắng trong thời gian giữa hai lần sống.

## 6. DSU rollback: ghi đúng những ô đã thay đổi

### 6.1. Hợp nhất theo kích thước, không nén đường đi

Dùng mảng `parent` theo quy ước:

- Nếu `parent[u] < 0`, \(u\) là gốc và \(-parent[u]\) là kích thước tập.
- Nếu `parent[u] >= 0`, giá trị là cha của \(u\).

Tìm gốc chỉ đi theo cha:

~~~cpp
int find(int u) const {
    while (parent[u] >= 0) {
        u = parent[u];
    }
    return u;
}
~~~

Không có phép sửa cha trong `find`. Vì vậy, truy vấn kết nối không làm phát sinh lịch sử cần hoàn tác.

Khi hợp nhất, gắn gốc của tập nhỏ vào gốc của tập lớn. Mỗi lần độ sâu của một đỉnh tăng, kích thước tập bao nó ít nhất tăng gấp đôi. Độ sâu do đó là \(O(\log n)\).

Một phép tìm gốc có cận xấu nhất \(O(\log n)\), không dùng lập luận khấu hao gần hằng số của DSU có nén đường đi.

### 6.2. Một phép hợp nhất thành công chỉ đổi hai ô

Giả sử hai gốc khác nhau \(a,b\), và gắn \(b\) vào \(a\).

Trước khi sửa:

~~~text
parent[a] = -sizeA
parent[b] = -sizeB
~~~

Sau khi sửa:

~~~text
parent[a] = -(sizeA + sizeB)
parent[b] = a
~~~

Chỉ cần ghi:

- Hai chỉ số \(a,b\).
- Hai giá trị cũ của `parent[a]` và `parent[b]`.

Nếu duy trì số thành phần, giảm nó một khi hợp nhất thành công; tăng lại một khi hoàn tác bản ghi đó.

### 6.3. Snapshot là độ dài lịch sử hiện tại

Trước khi đi vào một nhánh tính toán:

~~~cpp
size_t mark = history.size();
~~~

Sau khi xử lý xong, pop lịch sử tới khi độ dài quay về `mark`. Với mỗi bản ghi, khôi phục đúng hai ô cũ.

Snapshot không sao chép cả mảng \(n\) phần tử. Nó chỉ lưu một chỉ số nhỏ vào stack lịch sử.

### 6.4. Hợp nhất thất bại có cần ghi lịch sử không?

Nếu hai đầu đã cùng gốc, trạng thái không đổi. Cài đặt trong bài không ghi gì.

Vì vậy, phải rollback theo **độ dài lịch sử**, không theo số lần gọi `unite`.

Ví dụ:

1. Hợp nhất \(0,1\): thành công, thêm một bản ghi.
2. Hợp nhất \(1,2\): thành công, thêm một bản ghi.
3. Hợp nhất \(0,2\): thất bại, không thêm bản ghi.

Có ba lần gọi nhưng chỉ hai bản ghi. Cố pop ba lần sẽ đi quá trạng thái cần khôi phục.

Một biến thể khác có thể ghi bản no-op cho mọi lần gọi; nó cũng cần quy tắc nhất quán. Không trộn cách ghi của biến thể này với cách rollback của biến thể kia.

### 6.5. Lớp C++17

~~~cpp
#include <vector>
using namespace std;

class RollbackDSU {
private:
    struct Change {
        int a;
        int b;
        int oldA;
        int oldB;
    };

    vector<int> parent;
    vector<Change> history;
    int component_count;

public:
    explicit RollbackDSU(int n)
        : parent(n, -1), component_count(n) {}

    int find(int u) const {
        while (parent[u] >= 0) {
            u = parent[u];
        }
        return u;
    }

    bool same(int u, int v) const {
        return find(u) == find(v);
    }

    int components() const {
        return component_count;
    }

    size_t snapshot() const {
        return history.size();
    }

    bool unite(int u, int v) {
        int a = find(u);
        int b = find(v);

        if (a == b) {
            return false;
        }

        // Giá trị âm hơn nghĩa là tập lớn hơn.
        if (parent[a] > parent[b]) {
            int temp = a;
            a = b;
            b = temp;
        }

        history.push_back({a, b, parent[a], parent[b]});
        parent[a] += parent[b];
        parent[b] = a;
        --component_count;
        return true;
    }

    void rollback(size_t mark) {
        while (history.size() > mark) {
            Change change = history.back();
            history.pop_back();

            parent[change.a] = change.oldA;
            parent[change.b] = change.oldB;
            ++component_count;
        }
    }
};
~~~

Điều kiện gọi `rollback(mark)`: mark phải là một snapshot tổ tiên còn có ý nghĩa trên nhánh lịch sử hiện tại, với `mark <= history.size()`. Khung cây thời gian sẽ bảo đảm điều kiện này.

Nếu bổ sung tổng trọng số đỉnh, thông tin chẵn lẻ hoặc một đại lượng khác của thành phần, phải ghi đủ các ô bị sửa vào lịch sử. Lớp này chỉ hoàn tác các trường mà nó thực sự quản lý.

## 7. Hoàn tác không phải lưu mọi phiên bản

### 7.1. Snapshot không thể tự dựng lại tương lai đã xóa

Giả sử snapshot \(A\) có độ dài lịch sử \(2\), sau đó thêm thay đổi để tới độ dài \(5\).

Rollback về \(2\) đã loại ba bản ghi. Chỉ giữ số \(5\) không cho phép tự quay lại trạng thái cũ ở độ dài \(5\). Thông tin đó đã bị pop.

Nếu tiếp tục thêm một nhánh khác tới độ dài \(5\), đây có thể là trạng thái hoàn toàn khác dù cùng số bản ghi.

Do đó, snapshot là điểm khôi phục trên một stack đang tồn tại, không phải mã phiên bản có thể truy cập tùy ý.

### 7.2. Vì sao cây đoạn vẫn dùng được?

DFS cây thời gian đi theo cấu trúc lồng nhau:

~~~text
vào cha
    thêm dữ liệu cha
    vào con trái
        xử lý
    ra con trái, rollback về cha
    vào con phải
        xử lý
    ra con phải, rollback về cha
ra cha, rollback về tổ tiên
~~~

Mỗi mark luôn được dùng trước khi frame chứa nó kết thúc. Ta không cần khôi phục một nhánh đã bỏ; khi tới nhánh khác, các cạnh cần cho nhánh đó được áp dụng lại từ các bucket tương ứng.

Đây là sự kết hợp giữa rollback và một thứ tự duyệt phù hợp. Rollback tự nó chưa giải được bài kết nối động.

## 8. Cây đoạn trên trục thời gian

### 8.1. Mỗi nút đại diện một đoạn thời điểm

Xây cây đoạn cho miền:

\[
[0,q).
\]

Nút gốc giữ toàn bộ miền. Mỗi nút \([L,R)\), nếu \(R-L>1\), chia ở:

\[
M=\left\lfloor\frac{L+R}{2}\right\rfloor
\]

thành:

\[
[L,M),\qquad[M,R).
\]

Mỗi lá \([t,t+1)\) ứng với thao tác \(t\).

### 8.2. Gán một khoảng sống vào các nút phủ chuẩn

Với cạnh hoạt động trên \([l,r)\):

- Nếu một nút nằm hoàn toàn trong khoảng, lưu cạnh ở nút đó và không đi sâu hơn.
- Nếu chỉ giao một phần, đi vào các con có giao.
- Nếu không giao, bỏ qua.

Một khoảng được chia thành \(O(\log q)\) đoạn chuẩn rời nhau.

Ví dụ \(q=8\), khoảng \([1,7)\) có thể được phủ bởi:

~~~text
[1,2), [2,4), [4,6), [6,7)
~~~

Cạnh được lưu ở bốn nút đó. Nó không được thêm vào từng lá một cách tường minh.

Khoảng \([0,8)\) chỉ cần lưu ở gốc. Khoảng rỗng \([l,l)\) không lưu ở đâu.

### 8.3. Ý nghĩa bucket của một nút

Cạnh trong bucket nút \([L,R)\) tồn tại tại **mọi thời điểm** của đoạn đó.

Khi DFS vào nút:

1. Lưu snapshot.
2. Hợp nhất mọi cạnh trong bucket.
3. Nếu là lá, trả lời truy vấn tại lá.
4. Nếu chưa là lá, xử lý hai con.
5. Rollback về snapshot trước khi rời nút.

DSU ở lá nhận các cạnh từ các bucket nằm trên đường gốc-lá.

### 8.4. Vì sao mỗi cạnh hoạt động xuất hiện đúng một lần trên đường tới lá?

Các đoạn chuẩn của một khoảng sống rời nhau và hợp lại đúng khoảng đó.

Với một thời điểm \(t\):

- Nếu \(t\in[l,r)\), nó thuộc đúng một đoạn chuẩn của khoảng sống. Nút đó nằm trên đường từ gốc đến lá \(t\).
- Nếu \(t\notin[l,r)\), không nút nào của phép phủ chứa \(t\), nên đường gốc-lá không nhận cạnh đó.

Một cạnh có thể được lưu ở nhiều nút của cây thời gian, nhưng tại một lá thuộc khoảng sống, chỉ một bản của khoảng đó được áp dụng.

Cạnh song song có mã khác là các cạnh logic riêng, có thể cùng được áp dụng. Một số phép hợp nhất của chúng trở thành no-op, điều này không làm sai kết nối.

## 9. Chứng minh kết quả ở mỗi lá

### 9.1. Trước khi vào nút

Giả sử DSU đã chứa chính xác kết nối do các cạnh thuộc bucket tổ tiên.

Khi thêm bucket của nút, DSU biểu diễn kết nối của hợp tất cả các cạnh đã thêm trên đường từ gốc tới nút này.

Thứ tự áp dụng cạnh không ảnh hưởng phân hoạch liên thông: hợp nhất hai đầu mọi cạnh của một tập luôn tạo đúng các thành phần của đồ thị gồm tập cạnh đó.

### 9.2. Tại một lá

Từ tính chất phủ khoảng:

- Mọi cạnh hoạt động ở thời điểm lá có mặt trên đường gốc-lá.
- Không cạnh đã xóa hoặc chưa được thêm nào có mặt.
- Mỗi cạnh được xét theo đúng một khoảng sống hiện tại.

Vì vậy, DSU tại lá biểu diễn đúng các thành phần liên thông của đồ thị tại thời điểm đó.

`same(u,v)` cho đúng câu trả lời kết nối; biến số thành phần cũng đúng vì mỗi hợp nhất thành công giảm nó đúng một.

### 9.3. Sau khi rời nút

Rollback khôi phục mọi ô đã sửa bởi bucket nút và các nhánh con. DSU quay về chính xác trạng thái trước khi vào nút.

Vì vậy, dữ liệu của con trái không rò sang con phải, dữ liệu của một khoảng thời gian không còn tồn tại ngoài đoạn nó được áp dụng.

Ba ý này tạo một chứng minh quy nạp theo cây thời gian: bắt đầu với DSU gồm \(n\) tập đơn ở gốc, mọi lá đều được trả lời trên đúng đồ thị.

### 9.4. Không hợp nhất vĩnh viễn tất cả cạnh ban đầu

Một cạnh ban đầu có thể bị xóa giữa chuỗi. Nó cũng cần khoảng sống \([0,r)\), không được union vĩnh viễn trước DFS rồi bỏ qua thời điểm xóa.

Chỉ những cạnh thực sự không đổi trong toàn bộ chuỗi mới có thể được đưa vào trạng thái nền theo một thiết kế tương đương. Chương trình mẫu thống nhất coi tất cả cạnh, kể cả cạnh ban đầu, là các khoảng trên cây thời gian.

## 10. Chương trình C++17 hoàn chỉnh

### 10.1. Định dạng đầu vào

~~~text
n m q
m dòng cạnh ban đầu: id u v
q dòng thao tác
~~~

Các thao tác:

~~~text
ADD id u v
REM id
ASK u v
COUNT
~~~

Quy ước:

- \(1\le n\le200\,000\).
- \(0\le m\le100\,000\), \(0\le q\le100\,000\).
- Đỉnh từ \(0\) đến \(n-1\).
- Mã cạnh là số nguyên dương không quá \(10^9\).
- Các mã cạnh ban đầu khác nhau.
- `ADD` chỉ dùng một mã hiện không hoạt động.
- `REM` chỉ xóa một mã đang hoạt động.
- Một mã có thể được dùng lại sau khi bị xóa.
- Các mã khác nhau có thể có cùng hai đầu mút.
- Khuyên được phép.
- Đầu vào hợp lệ.

`ASK` in `YES` hoặc `NO`. `COUNT` in số thành phần. `ADD` và `REM` không tạo dòng đầu ra.

Đây là lời giải offline: chương trình đọc hết thao tác rồi mới duyệt cây để in kết quả theo thứ tự thời gian.

### 10.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <iostream>
#include <map>
#include <string>
#include <vector>
using namespace std;

class RollbackDSU {
private:
    struct Change {
        int a;
        int b;
        int oldA;
        int oldB;
    };

    vector<int> parent;
    vector<Change> history;
    int component_count;

public:
    explicit RollbackDSU(int n)
        : parent(n, -1), component_count(n) {}

    int find(int u) const {
        while (parent[u] >= 0) {
            u = parent[u];
        }
        return u;
    }

    bool same(int u, int v) const {
        return find(u) == find(v);
    }

    int components() const {
        return component_count;
    }

    size_t snapshot() const {
        return history.size();
    }

    bool unite(int u, int v) {
        int a = find(u);
        int b = find(v);

        if (a == b) {
            return false;
        }

        if (parent[a] > parent[b]) {
            swap(a, b);
        }

        history.push_back({a, b, parent[a], parent[b]});
        parent[a] += parent[b];
        parent[b] = a;
        --component_count;
        return true;
    }

    void rollback(size_t mark) {
        while (history.size() > mark) {
            Change c = history.back();
            history.pop_back();
            parent[c.a] = c.oldA;
            parent[c.b] = c.oldB;
            ++component_count;
        }
    }
};

struct Edge {
    int u;
    int v;
};

struct Operation {
    // 0: không có truy vấn; 1: ASK; 2: COUNT.
    int type = 0;
    int u = 0;
    int v = 0;
};

struct ActiveEdge {
    int u;
    int v;
    int start;
};

class TimeSegmentTree {
private:
    int times;
    vector<vector<Edge>> bucket;

    void add_node(int node, int left, int right,
                  int query_left, int query_right, Edge e) {
        if (query_right <= left || right <= query_left) {
            return;
        }

        if (query_left <= left && right <= query_right) {
            bucket[node].push_back(e);
            return;
        }

        int mid = left + (right - left) / 2;
        add_node(node * 2, left, mid, query_left, query_right, e);
        add_node(node * 2 + 1, mid, right,
                 query_left, query_right, e);
    }

    void visit(int node, int left, int right,
               RollbackDSU& dsu, const vector<Operation>& operations) {
        size_t mark = dsu.snapshot();

        for (const Edge& e : bucket[node]) {
            dsu.unite(e.u, e.v);
        }

        if (right - left == 1) {
            const Operation& op = operations[left];

            if (op.type == 1) {
                cout << (dsu.same(op.u, op.v) ? "YES" : "NO") << '\n';
            } else if (op.type == 2) {
                cout << dsu.components() << '\n';
            }
        } else {
            int mid = left + (right - left) / 2;
            visit(node * 2, left, mid, dsu, operations);
            visit(node * 2 + 1, mid, right, dsu, operations);
        }

        dsu.rollback(mark);
    }

public:
    explicit TimeSegmentTree(int q)
        : times(q), bucket(4 * max(1, q)) {}

    void add_interval(int left, int right, Edge e) {
        if (times == 0 || left >= right) {
            return;
        }
        add_node(1, 0, times, left, right, e);
    }

    void solve(int n, const vector<Operation>& operations) {
        if (times == 0) {
            return;
        }
        RollbackDSU dsu(n);
        visit(1, 0, times, dsu, operations);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, q;
    cin >> n >> m >> q;

    TimeSegmentTree timeline(q);
    map<int, ActiveEdge> active;

    for (int i = 0; i < m; ++i) {
        int id, u, v;
        cin >> id >> u >> v;
        active.emplace(id, ActiveEdge{u, v, 0});
    }

    vector<Operation> operations(q);

    for (int t = 0; t < q; ++t) {
        string kind;
        cin >> kind;

        if (kind == "ADD") {
            int id, u, v;
            cin >> id >> u >> v;
            active.emplace(id, ActiveEdge{u, v, t});
        } else if (kind == "REM") {
            int id;
            cin >> id;

            auto it = active.find(id);
            ActiveEdge e = it->second;
            timeline.add_interval(e.start, t, Edge{e.u, e.v});
            active.erase(it);
        } else if (kind == "ASK") {
            int u, v;
            cin >> u >> v;
            operations[t] = Operation{1, u, v};
        } else if (kind == "COUNT") {
            operations[t] = Operation{2, 0, 0};
        }
    }

    for (const auto& item : active) {
        const ActiveEdge& e = item.second;
        timeline.add_interval(e.start, q, Edge{e.u, e.v});
    }

    timeline.solve(n, operations);
    return 0;
}
~~~

### 10.3. Những chỗ dựa vào giả thiết đầu vào hợp lệ

Ở thao tác `REM`, chương trình dùng kết quả `active.find(id)` mà không kiểm tra `end()`, vì định dạng bài mẫu bảo đảm mã đang tồn tại.

Nếu một đề cho phép xóa cạnh không có hoặc thêm trùng mã đang sống, cần định nghĩa hành vi rõ ràng và xử lý theo đề. Không tự coi các thao tác đó là no-op trong mọi bài.

Tương tự, mọi chỉ số đỉnh đã ở miền hợp lệ. Nếu đầu vào đánh số từ \(1\), trừ \(1\) cho các đầu mút cạnh và đỉnh truy vấn khi đọc; kết quả `COUNT` là một số lượng nên không đổi.

### 10.4. Vì sao chỉ đệ quy theo cây thời gian?

Chương trình có đệ quy trong `add_node` và `visit`, nhưng độ sâu chỉ là \(O(\log q)\), vì mỗi lần chia đoạn thời gian gần đôi.

Nó không DFS đồ thị bằng đệ quy có thể sâu \(n\). Với \(q=100\,000\), cây thời gian chỉ có số mức cỡ vài chục, khác hẳn một đường đồ thị có \(200\,000\) đỉnh.

DSU `find` cũng dùng vòng lặp.

### 10.5. Không cần lưu mọi khoảng sống trong một vector riêng

Khi gặp `REM`, thời điểm bắt đầu và kết thúc đã biết, nên có thể chèn ngay khoảng vào cây thời gian.

Sau khi đọc hết, chèn các khoảng còn mở. Chương trình không cần giữ một danh sách khoảng trung gian rồi duyệt lại nó.

Điều này giảm một bản dữ liệu, nhưng vẫn phải giữ các bucket cây đoạn và những truy vấn cần trả lời sau.

## 11. Ví dụ xuyên suốt với cả thêm và xóa

Đầu vào:

~~~text
4 2 10
10 0 1
20 1 2
ASK 0 2
ADD 30 2 3
ASK 0 3
REM 20
ASK 0 3
ADD 40 1 3
ASK 0 2
REM 30
ASK 0 2
COUNT
~~~

Đầu ra:

~~~text
YES
YES
NO
YES
NO
2
~~~

### 11.1. Các khoảng sống

Đánh số thao tác từ \(0\):

| Mã cạnh | Hai đầu | Khoảng hoạt động |
|---:|---|---|
| \(10\) | \(0-1\) | \([0,10)\) |
| \(20\) | \(1-2\) | \([0,3)\) |
| \(30\) | \(2-3\) | \([1,7)\) |
| \(40\) | \(1-3\) | \([5,10)\) |

Cạnh \(20\) không có mặt tại lá \(3\), vì đó là thời điểm thao tác xóa đã hoàn thành. Cạnh \(40\) có mặt từ lá \(5\).

### 11.2. Đồ thị tại các truy vấn

| Thời điểm | Truy vấn | Các kết nối quan trọng | Kết quả |
|---:|---|---|---|
| \(0\) | `ASK 0 2` | \(0-1-2\) | `YES` |
| \(2\) | `ASK 0 3` | \(0-1-2-3\) | `YES` |
| \(4\) | `ASK 0 3` | Chỉ còn \(0-1\) và \(2-3\) | `NO` |
| \(6\) | `ASK 0 2` | \(0-1-3-2\) | `YES` |
| \(8\) | `ASK 0 2` | \(0,1,3\) cùng nhóm; \(2\) cô lập | `NO` |
| \(9\) | `COUNT` | \(\{0,1,3\}\), \(\{2\}\) | \(2\) |

Không có một thứ tự union xuôi đơn giản nào tự tách được nhóm ở thời điểm \(4\) hoặc \(8\). Cây thời gian tránh cần thao tác tách bằng cách tạo đúng tập cạnh cho từng đoạn và khôi phục trạng thái khi đổi nhánh.

### 11.3. Thứ tự in vẫn theo thời gian

DFS thăm con trái trước con phải nên các lá được xử lý theo \(0,1,\ldots,q-1\). Chỉ các lá chứa `ASK` hoặc `COUNT` tạo đầu ra.

Dù toàn bộ tính toán diễn ra sau khi đọc xong, dòng kết quả vẫn cùng thứ tự truy vấn ban đầu.

Nếu đổi thứ tự duyệt lá, có thể lưu kết quả theo chỉ số rồi in lại theo thời gian. Không in trực tiếp theo một thứ tự DFS tùy ý rồi coi thứ tự câu trả lời không quan trọng.

## 12. Độ phức tạp theo số khoảng sống

### 12.1. Gọi đúng đại lượng cần đếm

Gọi:

- \(n\): số đỉnh.
- \(m\): số cạnh ban đầu.
- \(q\): số thao tác.
- \(I\): tổng số khoảng sống không rỗng của các cạnh.

Mỗi cạnh ban đầu tạo tối đa một khoảng trước khi bị xóa; mỗi lần `ADD` tạo thêm một khoảng. Do đó:

\[
I\le m+\#\mathrm{ADD}.
\]

Một mã hoặc một cặp đỉnh có thể xuất hiện trong nhiều khoảng ở những lần thêm khác nhau. Không lấy số mã phân biệt làm số khoảng nếu mã có thể được dùng lại.

### 12.2. Số lần cạnh được lưu và áp dụng

Mỗi khoảng sống được tách thành \(O(\log(q+1))\) nút chuẩn. Tổng số bản ghi cạnh trong bucket:

\[
O\bigl(I\log(q+1)\bigr).
\]

DFS vào mỗi nút một lần và áp dụng mỗi bản ghi trong bucket đúng một lần. Vì `unite` có hai lần tìm gốc \(O(\log(n+1))\), phần áp dụng cạnh có cận:

\[
O\bigl(I\log(q+1)\log(n+1)\bigr).
\]

Mỗi hợp nhất thành công tạo một bản ghi và được hoàn tác một lần tương ứng khi ra khỏi nút. Hoàn tác một bản ghi mất \(O(1)\), nên tổng chi phí hoàn tác không lớn hơn số phép áp dụng theo bậc.

### 12.3. Truy vấn và duyệt cây

- Cây thời gian có \(O(q)\) nút.
- `ASK` tốn \(O(\log(n+1))\).
- `COUNT` đọc một biến, tốn \(O(1)\).
- Dù một số lá không hỏi, DFS mẫu vẫn đi qua chúng.

Bỏ qua chi phí tra mã, một cận gọn là:

\[
O\left(
n+q+
\bigl(I\log(q+1)+q\bigr)\log(n+1)
\right).
\]

Dùng \(\log(n+1)\), \(\log(q+1)\) ở đây để diễn đạt cận cho cả \(n=1\) hoặc số thời điểm rất nhỏ; khi \(q=0\), chương trình không duyệt cây.

Cách viết thường gặp khi \(I=O(m+q)\) là cỡ:

\[
O\bigl((m+q)\log q\log n\bigr)
\]

cho phần chính, nhưng vẫn cần tính khởi tạo, đọc đầu vào và các trường hợp biên.

### 12.4. Chi phí ánh xạ mã trong chương trình mẫu

Chương trình dùng `std::map`. Mỗi thao tác tìm, thêm hoặc xóa có chi phí logarit theo số mã đang hoạt động.

Một cận tổng an toàn cho phần này:

\[
O\bigl((m+q)\log(m+q+1)\bigr).
\]

Cộng nó vào cận cây thời gian khi đánh giá toàn bộ chương trình.

Có thể dùng:

- Mảng nếu mã đã nằm trong một miền nhỏ.
- Nén mã sau khi đọc dữ liệu.
- Một bảng băm với phân tích thời gian kỳ vọng phù hợp.

Thay map bằng bảng băm không sửa được việc tạo sai khoảng sống hay rollback sai; đó chỉ là lựa chọn tổ chức tra cứu.

### 12.5. Bộ nhớ

Các phần chính:

- DSU và lịch sử đang sống: \(O(n)\).
- Cây thời gian và truy vấn: \(O(q)\).
- Bucket cạnh: \(O(I\log(q+1))\).
- Ánh xạ các cạnh đang mở: tối đa \(O(m+q)\).

Tổng:

\[
O\bigl(n+m+q+I\log(q+1)\bigr).
\]

Chương trình không giữ một bản sao DSU cho mỗi thời điểm, cũng không giữ toàn bộ đồ thị ở mỗi lá.

### 12.6. Vì sao lịch sử DSU đang sống không tăng theo mọi thời điểm?

Trong lớp DSU thuần kết nối:

\[
\text{history.size()}=n-\text{component_count}.
\]

Mỗi bản ghi tương ứng một lần hợp nhất thành công còn chưa bị rollback. Vì số thành phần ít nhất \(1\) với \(n\ge1\), số bản ghi đồng thời không vượt \(n-1\).

Toàn bộ quá trình có thể tạo rồi pop rất nhiều bản ghi, nhưng tại một thời điểm chỉ giữ một nhánh lịch sử.

Vector lịch sử có thể giữ capacity sau pop, song capacity chỉ cần đạt mức cao nhất đã dùng, không cần chứa mọi thay đổi từng xảy ra trong cả DFS.

Nếu mở rộng DSU để ghi thêm no-op hoặc các sự kiện khác, cận lịch sử phải được tính lại theo cách ghi mới.

### 12.7. Ước lượng byte và phần dư cấp phát

Giả sử một bản ghi cạnh là hai `int`, mỗi `int` 4 byte. Nếu có \(100\,000\) khoảng và lấy cận thô khoảng \(2\lceil\log_2 q\rceil\) bucket cho mỗi khoảng với \(q=100\,000\), dữ liệu cạnh có thể ở mức hàng triệu bản ghi.

Ví dụ cận thô:

\[
100\,000\cdot34\cdot8
=
27\,200\,000\text{ byte}.
\]

Đây không phải dự đoán chính xác số byte của mọi bộ dữ liệu, mà là cách nhìn chi phí nhân do các bản sao khoảng.

Ngoài dữ liệu cạnh còn có:

- Tới \(4q\) đối tượng vector trong cách cấp phát cây mẫu.
- Capacity dư của từng bucket.
- Các node của map.
- Mảng thao tác.
- Mảng cha và bản ghi lịch sử.
- Bộ nhớ quản lý của bộ cấp phát.

Nếu giới hạn chặt, có thể cân nhắc lưu bucket bằng các mảng phẳng sau một bước đếm, giảm bản dữ liệu không cần, hoặc gộp khoảng của các cạnh song song theo tính tồn tại. Mỗi thay đổi cần giữ đúng ngữ nghĩa và được tính chi phí cụ thể.

## 13. Nếu thao tác dùng cặp đỉnh thay vì mã cạnh

### 13.1. Chuẩn hóa cạnh vô hướng

Cặp \((u,v)\) và \((v,u)\) biểu diễn cùng một cạnh vô hướng.

Nếu dùng cặp làm khóa:

~~~cpp
if (u > v) {
    swap(u, v);
}
~~~

trước khi tra cứu cả lúc thêm lẫn lúc xóa.

Chỉ chuẩn hóa một trong hai thao tác có thể khiến chương trình không tìm thấy cạnh đang sống.

### 13.2. Đồ thị đơn: một cặp có một trạng thái hoạt động

Nếu đề bảo đảm:

- Không thêm một cặp đang tồn tại.
- Chỉ xóa một cặp đang tồn tại.

thì mỗi cặp giữ một thời điểm bắt đầu. Thêm mở khoảng, xóa đóng khoảng, giống map theo mã.

Nếu đề không có bảo đảm đó, phải đọc định nghĩa của thao tác; không tự dùng hành vi của một tập hợp để thay cho một đa đồ thị.

### 13.3. Đa đồ thị: cần số bản sao

Nếu cùng cặp có nhiều cạnh và `REM u v` xóa một bản, giữ:

\[
\operatorname{count}[u,v]
=
\text{số bản sao đang hoạt động}.
\]

Đối với **chỉ kết nối**, một cặp có tác dụng khi count lớn hơn \(0\). Có thể gộp thành các khoảng tồn tại:

- Chuyển \(0\to1\): mở một khoảng.
- Chuyển \(1\to0\): đóng khoảng.
- Chuyển \(1\to2\), \(2\to3\) hoặc \(3\to2\): không làm đổi quan hệ tồn tại cạnh.

Ví dụ:

~~~text
ADD 0 1
ADD 0 1
REM 0 1
ASK 0 1
~~~

vẫn phải trả `YES`, vì còn một bản sao.

Dùng một biến Boolean rồi chuyển về sai ở lần xóa đầu sẽ làm mất cạnh còn sống.

### 13.4. Khi nào gộp theo count không đủ?

Nếu truy vấn còn hỏi:

- Có bao nhiêu cạnh đang hoạt động.
- Đồ thị có chu trình hay không theo đa đồ thị.
- Tổng trọng số của các cạnh.
- Cầu hoặc cạnh cụ thể nào tồn tại.

thì các bản sao có thể có ý nghĩa riêng. Việc gộp chỉ theo “count dương” có thể mất thông tin cần trả lời.

Chương trình dùng mã cạnh để giữ vòng đời riêng. DSU kết nối tự coi một số cạnh trùng là phép union không thay đổi, không cần xóa chúng khỏi dữ liệu để thuật toán đúng.

### 13.5. Khuyên

Khuyên \(u-u\) không nối hai thành phần khác nhau. Với các truy vấn `ASK` và `COUNT`:

- Thêm hoặc xóa khuyên không đổi kết quả.
- `unite(u,u)` là no-op.
- Không có lịch sử mới trong lớp DSU mẫu.

Có thể bỏ qua các khoảng khuyên để giảm công việc nếu bài chỉ có các truy vấn này. Nếu đề hỏi số cạnh hoặc chu trình, không được bỏ khuyên chỉ vì nó không ảnh hưởng kết nối.

## 14. Mở rộng thông tin thành phần một cách có kiểm soát

### 14.1. Kích thước thành phần

Với cách lưu cha âm, kích thước tập chứa \(u\) là:

\[
-\operatorname{parent}[\operatorname{find}(u)].
\]

Có thể thêm hàm truy vấn đọc giá trị này. Nó không thay đổi dữ liệu nên không cần bản ghi lịch sử riêng.

Khi rollback khôi phục các ô cha, kích thước cũ cũng được khôi phục sẵn.

### 14.2. Số cặp đỉnh liên thông

Nếu cần số cặp đỉnh phân biệt không thứ tự nằm cùng thành phần:

\[
P=\sum_C\binom{|C|}{2}.
\]

Hợp nhất hai tập kích thước \(a,b\) làm tăng:

\[
\binom{a+b}{2}-\binom a2-\binom b2=ab.
\]

Có thể duy trì:

\[
P\leftarrow P+ab.
\]

Nhưng lịch sử phải ghi đủ để khôi phục \(P\), chẳng hạn lưu giá trị cũ hoặc độ tăng của phép hợp nhất.

Với \(n=200\,000\), số cặp có thể gần \(2\cdot10^{10}\), nên dùng `long long` và nâng kiểu trước phép nhân:

~~~cpp
long long increase = 1LL * size_a * size_b;
~~~

Không chỉ đổi kiểu biến tổng mà vẫn nhân hai `int` trước.

### 14.3. Tổng trọng số đỉnh trong một thành phần

Nếu mỗi đỉnh có trọng số cố định, có thể lưu tổng ở gốc và cộng khi hợp nhất.

Cần hoàn tác mọi ô tổng bị sửa, ngoài các ô cha. Snapshot chỉ là chiều dài log; nó không tự biết có thêm một mảng cần khôi phục.

Nếu trọng số đỉnh cũng thay đổi theo thời gian, cần mô hình hóa riêng các sự kiện đó. Việc thêm một trường tổng chưa xử lý được mọi kiểu cập nhật.

### 14.4. “Union không thành công” có thể không còn là no-op trong một bài khác

Trong DSU thuần kết nối, hai đầu cùng gốc không làm đổi trạng thái.

Trong các biến thể lưu:

- Số cạnh trong mỗi thành phần.
- Mâu thuẫn chẵn lẻ.
- Số chu trình hoặc một bộ đếm điều kiện.

một cạnh nội bộ có thể vẫn sửa dữ liệu.

Khi ấy, không thể giữ quy tắc “hai đầu cùng gốc thì không ghi gì” nếu dữ liệu bổ sung đã thay đổi. Cần log cả những sửa đổi đó.

Bài học dùng lớp thuần kết nối để bất biến đơn giản và rõ. Khi mở rộng, phải liệt kê mọi phép sửa trước khi thiết kế rollback.

## 15. Giới hạn của cách offline

### 15.1. Cần biết thời điểm xóa để đóng khoảng

Nếu tương lai chưa được cung cấp, ta chưa biết một cạnh đang sống sẽ kết thúc ở đâu. Không thể dựng toàn bộ cây thời gian theo quy trình mẫu rồi vẫn trả lời ngay lập tức.

Offline phù hợp khi đề cho sẵn toàn bộ chuỗi hoặc cho phép đọc hết trước khi in.

### 15.2. Dữ liệu tương lai có thể phụ thuộc đáp án trước

Một số bài mã hóa đỉnh của thao tác tiếp theo bằng đáp án vừa trả, hoặc là bài tương tác.

Khi chưa giải mã được các thao tác tương lai, không thể tự coi toàn bộ khoảng sống đã biết. Việc file đầu vào có sẵn các số thô chưa đủ chứng minh có thể xử lý offline.

Cần một phương án đáp ứng cấu trúc riêng của bài; không áp nguyên cây đoạn thời gian chỉ vì chuỗi có thêm và xóa.

### 15.3. Không dùng rollback như một nút xóa trực tuyến

Một API `rollback(mark)` không nhận mã cạnh cần xóa. Nó khôi phục cả một hậu tố lịch sử.

Cấu trúc online hỗ trợ xóa cạnh bất kỳ phải xử lý đường thay thế và tách thành phần theo một cách khác. Những cấu trúc đó phức tạp hơn phạm vi bài học.

### 15.4. Thứ tự các union không bảo toàn mọi bài tối ưu

Với kết nối, chỉ tập cạnh có mặt quan trọng; thứ tự union không ảnh hưởng phân hoạch.

Với MST, chọn một tập cạnh theo thứ tự tùy ý trên đường cây thời gian không tự cho tổng tối ưu. Các cạnh nằm trong nhiều bucket được áp dụng theo vị trí cây thời gian, không nhất thiết theo trọng số toàn cục.

Do đó, không lấy cùng chương trình, cộng trọng số của mỗi union thành công rồi gọi đó là MST động. Đây chỉ là trọng số của một rừng được tạo theo thứ tự đang áp dụng, có thể không nhỏ nhất.

## 16. Những lỗi thường gặp

### 16.1. Dùng nén đường đi nhưng không ghi lịch sử của nó

Nếu `find` tự sửa cha mà rollback chỉ khôi phục hai gốc của `unite`, một số liên kết do nén sẽ trỏ qua những phép hợp nhất đã bị hoàn tác.

Cách trong bài là không nén đường đi, chỉ hợp nhất theo kích thước. Không thêm một dòng tối ưu nén quen thuộc mà không thiết kế lại lịch sử và chứng minh độ phức tạp.

### 16.2. Snapshot sau khi đã áp dụng bucket

Lỗi thứ tự:

~~~text
thêm cạnh bucket
mark = snapshot()
duyệt con
rollback(mark)
~~~

Rollback này không bỏ các cạnh của chính bucket, nên chúng có thể rò sang nhánh khác.

Thứ tự đúng:

~~~text
mark = snapshot()
thêm cạnh bucket
duyệt con hoặc trả lời lá
rollback(mark)
~~~

Mark ghi trạng thái **trước toàn bộ công việc của nút**.

### 16.3. Return khỏi lá trước rollback

Nếu trả lời ở lá rồi `return` ngay, phần hoàn tác ở cuối hàm có thể không chạy.

Cài đặt mẫu dùng một khối `if-else` rồi luôn đi tới `rollback(mark)`. Nếu dùng trả về sớm, phải hoàn tác trước mọi đường thoát.

### 16.4. Hoàn tác theo số cạnh trong bucket

Một số cạnh không tạo union thành công vì:

- Hai đầu đã nối qua các cạnh tổ tiên.
- Có cạnh song song.
- Là khuyên.
- Cùng nằm trong một chu trình.

Không pop lịch sử đúng bằng số cạnh bucket. Chỉ pop tới snapshot để bỏ đúng các phép sửa đã xảy ra.

### 16.5. Không khôi phục số thành phần hoặc kích thước

Khôi phục cha nhưng quên kích thước có thể làm sai truy vấn kích thước và mất bảo đảm hợp nhất theo tập nhỏ vào lớn.

Khôi phục cha và kích thước nhưng quên số thành phần làm `COUNT` sai dù một số truy vấn `ASK` vẫn đúng.

Mỗi trường được thay đổi phải có quy tắc đảo tương ứng. Mảng cha âm trong ví dụ khôi phục kích thước cùng giá trị cha.

### 16.6. Đóng khoảng xóa ở \(t+1\)

Với quy ước trạng thái sau thao tác, xóa tại \(t\) làm cạnh vắng từ lá \(t\). Khoảng phải kết thúc ở \(t\), không phải \(t+1\).

Nếu chọn một quy ước thời gian khác, cần đổi mọi công thức tương ứng. Không trộn đầu khoảng theo trạng thái sau thao tác và cuối khoảng theo trạng thái trước thao tác.

### 16.7. Đóng khoảng cuối ở \(q-1\)

Miền lá là \([0,q)\). Một cạnh còn sống phải có khoảng kết thúc \(q\), để bao gồm lá \(q-1\).

Dùng \([start,q-1)\) bỏ mất thời điểm cuối. Mốc phải được hiểu theo khoảng nửa mở, không phải chỉ số lá cuối được bao gồm.

### 16.8. Quên các cạnh vẫn còn mở sau khi đọc

Chỉ chèn khoảng khi gặp `REM` sẽ bỏ sót mọi cạnh chưa bị xóa, kể cả cạnh tồn tại suốt chuỗi.

Sau vòng đọc, phải đóng tất cả bản đang hoạt động tại mốc \(q\).

### 16.9. Giữ một khoảng duy nhất cho nhiều lần sống

Một cạnh được thêm ở \(1\), xóa ở \(4\), thêm lại ở \(7\) không tồn tại ở các thời điểm \(4,5,6\).

Nếu dùng khoảng \([1,q)\), chương trình trả kết nối giả trong khoảng gián đoạn. Mỗi lần mở và đóng phải tạo một vòng đời riêng.

### 16.10. Xóa toàn bộ cặp đỉnh khi chỉ xóa một mã

Trong chương trình theo mã, các bản sao khác vẫn hoạt động. Xóa một cạnh không làm hai đầu mất kết nối nếu còn cạnh song song.

Đừng chuẩn hóa map thành chỉ một khóa \((u,v)\) mà quên số bản sao hoặc danh tính cạnh.

### 16.11. Sao chép DSU cho từng nút

Một cách dễ nghĩ là lưu toàn bộ mảng cha trước khi đi vào nút rồi gán lại sau. Với \(O(q)\) nút, sao chép \(n\) ô mỗi lần có thể dẫn tới \(O(nq)\) thời gian và nhiều bộ nhớ.

Rollback chỉ ghi các ô thật sự bị sửa, còn snapshot chỉ là một độ dài lịch sử.

### 16.12. Dùng một snapshot cũ như phiên bản truy cập tùy ý

Nếu đã rollback bỏ một nhánh, giữ số mark của một trạng thái sâu trong nhánh đó không đủ để phục hồi nó.

Khung DFS dùng snapshot lồng nhau và trả về đúng tổ tiên. Không lấy các mark rời rạc, sắp xếp theo truy vấn rồi rollback tùy ý như một cấu trúc bền vững.

### 16.13. Gọi bộ giải offline nhưng in đáp án trong lúc đọc

Tại lúc đọc một truy vấn, các khoảng chưa đóng trong tương lai và cây thời gian chưa được xử lý. Một DSU tạm chỉ thêm cạnh xuôi không cho đáp án đúng sau xóa.

Chương trình mẫu lưu loại truy vấn và trả lời trong lượt DFS sau khi đọc xong.

### 16.14. Quên trường hợp \(q=0\)

Miền thời gian rỗng không có lá. Không gọi DFS đoạn \([0,0)\) rồi chia tiếp mãi.

Chương trình kiểm tra `times == 0` trong chèn và giải. Không có truy vấn thì không cần tạo dòng đầu ra.

## 17. Bộ kiểm thử có chủ đích

### 17.1. Một đỉnh và truy vấn chính nó

~~~text
1 0 3
COUNT
ASK 0 0
COUNT
~~~

Đầu ra:

~~~text
1
YES
1
~~~

Không có cạnh nhưng một đỉnh luôn nối với chính nó. Ca này kiểm tra trạng thái nền của DSU.

### 17.2. Từ không có cạnh tới có cạnh

~~~text
3 0 4
ASK 0 1
COUNT
ADD 7 0 1
ASK 0 1
~~~

Đầu ra:

~~~text
NO
3
YES
~~~

Cạnh còn sống tới hết nên khoảng phải được chèn sau khi đọc, dù không có `REM`.

### 17.3. Cạnh ban đầu bị xóa

~~~text
2 1 3
7 0 1
ASK 0 1
REM 7
ASK 0 1
~~~

Đầu ra:

~~~text
YES
NO
~~~

Khoảng cạnh là \([0,1)\). Ca này kiểm tra mốc xóa và việc không giữ cạnh ban đầu vĩnh viễn trong DSU.

Nếu xóa là thao tác đầu tiên, khoảng sẽ rỗng:

~~~text
2 1 2
7 0 1
REM 7
ASK 0 1
~~~

Đầu ra chỉ có `NO`.

### 17.4. Xóa rồi thêm lại cùng mã

~~~text
2 0 7
ADD 7 0 1
ASK 0 1
REM 7
ASK 0 1
ADD 7 0 1
ASK 0 1
COUNT
~~~

Đầu ra:

~~~text
YES
NO
YES
1
~~~

Hai khoảng là \([0,2)\) và \([4,7)\). Không được gộp chúng qua thời điểm \(3\).

### 17.5. Cạnh song song

~~~text
2 2 6
10 0 1
20 0 1
ASK 0 1
REM 10
ASK 0 1
REM 20
ASK 0 1
COUNT
~~~

Đầu ra:

~~~text
YES
YES
NO
2
~~~

Xóa mã \(10\) vẫn còn mã \(20\). Ca này kiểm tra cả quản lý vòng đời lẫn quy tắc không log một union thuần kết nối không làm thay đổi gì.

### 17.6. Xóa cạnh trong chu trình rồi mất đường thay

~~~text
3 3 5
10 0 1
20 1 2
30 0 2
COUNT
REM 10
ASK 0 1
REM 30
ASK 0 1
~~~

Đầu ra:

~~~text
1
YES
NO
~~~

Sau lần xóa đầu, còn đường \(0-2-1\). Sau lần xóa tiếp, chỉ còn \(1-2\), nên \(0\) tách ra.

Ca này phản bác cách hiểu “xóa cạnh thì luôn tách thành phần” và “cạnh union thất bại là không cần quan tâm vòng đời”.

### 17.7. Không rò dữ liệu giữa hai nhánh thời gian

~~~text
3 0 7
ADD 1 0 1
REM 1
ADD 2 1 2
ASK 0 2
ASK 1 2
REM 2
COUNT
~~~

Đầu ra:

~~~text
NO
YES
3
~~~

Cạnh \(0-1\) đã hết sống trước khi hỏi \(0-2\). Nếu thiếu rollback ở một nhánh, chương trình có thể trả `YES` sai cho truy vấn đầu.

### 17.8. Khuyên và hợp nhất không đổi trạng thái

~~~text
2 0 5
ADD 1 0 0
COUNT
ASK 0 1
REM 1
COUNT
~~~

Đầu ra:

~~~text
2
NO
2
~~~

Khuyên không giảm số thành phần. Rollback không được tăng số thành phần cho một union không tạo thay đổi.

### 17.9. Chỉ có truy vấn hoặc không có thao tác

Nếu chỉ có `ASK`, `COUNT` và không có thay đổi, mọi lá phải phản ánh cùng một đồ thị ban đầu.

Nếu \(q=0\), không có dòng đáp án. Chương trình không cần duyệt cây thời gian rỗng.

### 17.10. Nhiều khoảng lồng nhau và giao nhau

Tạo các cạnh có vòng đời:

~~~text
A: [0,10)
B: [1,7)
C: [3,5)
D: [4,9)
~~~

Đặt truy vấn trước và sau các mốc \(1,3,4,5,7,9\), theo thứ tự thao tác hợp lệ của đề.

Các khoảng không cần lồng nhau để phương pháp đúng. Cây thời gian phân tách từng khoảng độc lập, còn rollback chỉ dùng cấu trúc lồng nhau của **các nút DFS**, không yêu cầu vòng đời cạnh tự lồng nhau.

### 17.11. Dữ liệu lớn để kiểm tra cận

Một số kiểu dữ liệu đáng thử khi tự luyện:

- Rất nhiều khoảng ngắn: kiểm tra overhead ánh xạ và các bucket nhỏ.
- Rất nhiều cạnh sống suốt chuỗi: phần lớn nằm ở gốc.
- Liên tục thêm, xóa cùng một cặp bằng nhiều mã: kiểm tra cạnh trùng và no-op.
- Các union tạo nhiều mức kích thước: kiểm tra tìm gốc không nén vẫn trong cận.
- Nhiều truy vấn `COUNT`: kiểm tra bộ đếm không cần quét mọi gốc tại mỗi lá.

Không đánh giá chỉ bằng một ca có đúng một cạnh và một truy vấn. Chi phí bộ nhớ và số bản sao khoảng xuất hiện khi số vòng đời lớn.

## 18. Đối chiếu bằng một mô phỏng đồ thị nhỏ

### 18.1. Bộ kiểm tra trực tiếp

Với \(n\) nhỏ và chuỗi ngắn:

1. Giữ map các mã đang hoạt động, đúng như định nghĩa đầu vào.
2. Thực hiện thêm hoặc xóa trực tiếp theo thời gian.
3. Với `ASK`, xây danh sách kề từ các cạnh đang sống rồi chạy BFS hoặc DFS.
4. Với `COUNT`, duyệt mọi đỉnh chưa thăm để đếm thành phần.
5. So các dòng kết quả với lời giải offline.

Cách chậm có thể tốn \(O(n+m_t)\) cho mỗi truy vấn, với \(m_t\) là số cạnh đang sống. Nó phù hợp làm đối chiếu trên dữ liệu nhỏ, không phải lời giải giới hạn lớn.

Khuyên và cạnh song song có thể giữ trong danh sách kề; dấu thăm của BFS ngăn lặp vô hạn.

### 18.2. Tạo thao tác ngẫu nhiên hợp lệ

Nếu tự sinh dữ liệu:

- Chỉ xóa một mã đang có.
- Chỉ thêm một mã hiện đang trống.
- Có thể chọn cùng hai đầu cho nhiều mã.
- Cho phép xóa rồi dùng lại mã.
- Thỉnh thoảng hỏi một đỉnh với chính nó.
- Thỉnh thoảng thêm khuyên hoặc một cạnh không đổi kết nối.

Nếu bộ sinh tạo thao tác không hợp lệ nhưng lời giải giả định đầu vào hợp lệ, một lỗi truy cập trong trường hợp đó chưa nói lên điều gì về miền bài toán đã đặt.

Khi có khác biệt, giữ lại toàn bộ đầu vào và truy vấn đầu tiên sai để tái hiện.

### 18.3. Kiểm tra rollback riêng trước khi ghép cây thời gian

Trên một DSU nhỏ:

1. Ghi lại trạng thái cần kiểm tra.
2. Lấy snapshot.
3. Thực hiện vài union, gồm cả union thất bại.
4. Rollback về snapshot.
5. Kiểm tra mọi cặp đỉnh có cùng quan hệ kết nối như trước.
6. Kiểm tra số thành phần và kích thước các tập.

Khi phát triển lớp, có thể đối chiếu các giá trị cha hoặc dữ liệu nội bộ theo một cách kiểm tra phù hợp. Ở mức giao diện, quan hệ cùng tập và kích thước là những kết quả cần bảo toàn.

Cách tách này giúp phân biệt lỗi của DSU với lỗi sinh khoảng hoặc phủ thời gian.

### 18.4. Bất biến kiểm tra trong DSU

Với lớp thuần kết nối:

- Mọi chuỗi cha đi tới một gốc.
- Chỉ gốc có giá trị cha âm.
- Tổng kích thước các gốc bằng \(n\).
- Số gốc bằng `component_count`.
- Kích thước gốc đúng bằng số đỉnh đi về gốc đó.
- Số bản ghi chưa hoàn tác bằng \(n-\text{component_count}\).
- Sau `rollback(mark)`, lịch sử có đúng độ dài `mark`.

Các phép kiểm tra đầy đủ có thể tốn \(O(n\log n)\) hoặc hơn nếu viết đơn giản, nên dùng cho dữ liệu nhỏ hoặc giai đoạn chẩn đoán, không giữ nguyên tại mọi nút của lời giải lớn.

### 18.5. Các tính chất của kết quả

- `ASK u v` và `ASK v u` trên cùng đồ thị phải cho cùng kết quả.
- `ASK u u` luôn là `YES`.
- Số thành phần nằm trong \([1,n]\) khi \(n\ge1\).
- Thêm một cạnh không thể làm số thành phần tăng.
- Xóa một cạnh không thể làm số thành phần giảm.
- Thêm hoặc xóa khuyên không đổi kết nối.
- Thêm một bản sao của cạnh đang tồn tại không đổi kết nối.
- Xóa một bản sao mà vẫn còn bản sao khác cũng không đổi kết nối.

Tính chất thêm/xóa chỉ áp dụng cho hai trạng thái liên tiếp đúng quanh thao tác đó. Không so hai thời điểm xa nhau có nhiều thay đổi rồi suy ra một quan hệ đơn điệu không được bảo đảm.

## 19. Đọc kết quả chấm để khoanh vùng lỗi

| Biểu hiện | Điều cần kiểm tra |
|---|---|
| Sau xóa vẫn luôn liên thông như trước | Có hợp nhất cạnh ban đầu vĩnh viễn hoặc chưa đóng khoảng xóa không? |
| Cạnh thêm gần cuối không có tác dụng | Có quên chèn các khoảng còn mở tại mốc \(q\) không? |
| Mã được dùng lại làm sai các truy vấn giữa hai lần sống | Có gộp nhiều vòng đời thành một khoảng không? |
| Xóa một cạnh song song làm mất kết nối | Có lưu từng mã hoặc đúng số bản sao không? |
| Một nhánh thời gian ảnh hưởng nhánh sau | Snapshot có lấy trước bucket và rollback có chạy trên mọi đường thoát không? |
| `ASK` đúng nhưng `COUNT` sai | Có khôi phục số thành phần và chỉ tăng khi hoàn tác union thành công không? |
| Sai sau nhiều truy vấn tìm gốc | Có nén đường đi mà chưa ghi lịch sử các ô bị sửa không? |
| Runtime Error khi rollback | Có pop theo số lần gọi union, hoặc dùng mark không thuộc nhánh hiện tại không? |
| Runtime Error với \(q=0\) | Có gọi DFS trên đoạn thời gian rỗng không? |
| Runtime Error ở `REM` | Thao tác có hợp lệ, mã có đang sống và cách tra khóa có nhất quán không? |
| Time Limit Exceeded | Có sao chép cả DSU, mô phỏng từng thời điểm hoặc chạy BFS lớn cho mọi truy vấn không? |
| Memory Limit Exceeded | Có tính \(O(I\log q)\) bản sao cạnh, overhead bucket và map không? |
| Đúng trên một số test nhỏ nhưng sai lẻ tẻ | Quy ước trước/sau thao tác, khoảng nửa mở và thứ tự in có được dùng nhất quán không? |

Một trình tự kiểm tra hữu ích:

1. In hoặc quan sát các khoảng sống của một ca rất nhỏ.
2. Kiểm tra các khoảng đó mô tả đúng sự tồn tại cạnh theo thời gian.
3. Kiểm tra phép phủ một khoảng vào cây.
4. Kiểm tra lớp rollback riêng.
5. Cuối cùng đối chiếu kết quả ở lá với BFS trực tiếp.

Nếu khoảng sống đã sai, sửa low-level DSU sẽ không làm mô hình đúng. Nếu DSU rollback chưa khôi phục đủ trường, một lịch khoảng hoàn toàn đúng vẫn có thể cho kết quả sai.

## 20. Bài tập tự luyện

### Bài 1 — Chọn hướng xử lý

Chọn DSU xuôi, DSU trên thời gian đảo, hoặc cây thời gian với rollback:

1. Ban đầu không có cạnh, chỉ thêm cạnh và hỏi.
2. Ban đầu có đồ thị, chỉ xóa cạnh và hỏi, được đọc trước toàn bộ thao tác.
3. Có cả thêm và xóa, biết trước mọi thao tác.
4. Thao tác tiếp theo chỉ xuất hiện sau khi phải trả lời thao tác hiện tại trong một bài tương tác.

Giải thích trường hợp nào không được giải trực tiếp bằng phương pháp offline trong bài.

### Bài 2 — Vòng đời theo chỉ số thao tác

Có hai đỉnh, không có cạnh ban đầu, sáu thao tác:

~~~text
0: ADD 7 0 1
1: ASK 0 1
2: REM 7
3: ASK 0 1
4: ADD 7 0 1
5: COUNT
~~~

1. Các khoảng sống là gì?
2. Ba dòng đầu ra là gì?
3. Vì sao không dùng một khoảng từ \(0\) đến \(6\)?

### Bài 3 — Snapshot và union không đổi trạng thái

DSU có bốn đỉnh, ban đầu rời nhau:

~~~text
A = snapshot()
unite(0,1)
B = snapshot()
unite(1,2)
unite(0,2)
rollback(B)
unite(2,3)
rollback(A)
~~~

1. Sau `unite(0,2)` có bao nhiêu bản ghi lịch sử?
2. Sau `rollback(B)`, các thành phần là gì?
3. Sau `unite(2,3)`, các thành phần là gì?
4. Sau `rollback(A)`, số thành phần bằng bao nhiêu?
5. Vì sao không rollback bằng số lời gọi union?

### Bài 4 — Phủ một khoảng

Miền thời gian \([0,8)\), chia đôi ở mỗi nút. Một cạnh sống trên \([2,7)\).

1. Viết các đoạn chuẩn nơi cạnh được lưu.
2. Trên đường tới lá \(5\), cạnh xuất hiện ở mấy bucket?
3. Trên đường tới lá \(7\), cạnh có được áp dụng không?
4. Vì sao không cần thêm cạnh vào từng lá \(2,3,4,5,6\) một cách tường minh?

### Bài 5 — Hai cạnh song song

Ban đầu có hai mã khác nhau cùng nối \(0\) với \(1\). Xóa mã thứ nhất, hỏi kết nối, rồi xóa mã thứ hai, hỏi kết nối.

1. Hai câu trả lời là gì?
2. Trong DSU, hai cạnh cùng được áp dụng có thể tạo bao nhiêu union thành công?
3. Có được hoàn tác hai bản ghi chỉ vì đã xét hai cạnh không?

### Bài 6 — Truy vấn số cặp liên thông

DSU có hai thành phần kích thước \(a=3\), \(b=4\). Thêm cạnh nối hai thành phần.

1. Số cặp đỉnh cùng thành phần tăng bao nhiêu?
2. Có cần ghi thêm lịch sử ngoài hai ô cha không nếu duy trì một biến tổng số cặp?
3. Với \(n=200\,000\), vì sao nên dùng `long long` cho biến tổng?
4. Nếu cạnh mới nằm trong một thành phần, số cặp có tăng không?

### Bài 7 — Cận thời gian và bộ nhớ

Có \(50\,000\) cạnh ban đầu và \(100\,000\) thao tác, trong đó \(30\,000\) lần `ADD`.

1. Số khoảng sống \(I\) có cận trên nào từ các dữ kiện này?
2. Có phải mỗi khoảng được lưu ở đúng một nút cây không?
3. Một snapshot có sao chép \(n\) phần tử không?
4. Với DSU thuần kết nối của bài, lịch sử đang sống có thể vượt \(n-1\) bản ghi thành công không?

### Bài 8 — Thứ tự union và MST

Có ba cạnh trọng số \(10,1,1\) tạo một tam giác. Trong một nhánh cây thời gian, hai cạnh trọng số \(10\) và \(1\) được union trước, rồi mới đến cạnh \(1\) còn lại.

1. Tổng các cạnh union thành công có thể bằng bao nhiêu?
2. Tổng MST thật bằng bao nhiêu?
3. Vì sao chương trình kết nối không tự trở thành MST động nếu chỉ cộng trọng số?

## 21. Hướng dẫn tự đối chiếu bài tập

### Bài 1

1. DSU thông thường theo thời gian xuôi.
2. Duyệt thời gian đảo, biến xóa thành thêm.
3. Khoảng sống, cây đoạn thời gian và DSU rollback là một hướng trực tiếp.
4. Không áp dụng trực tiếp lời giải offline cần biết tương lai. Cần cấu trúc hoặc tính chất khác đáp ứng việc phải trả lời ngay.

Đảo toàn bộ chuỗi hỗn hợp không loại hết thao tác xóa: các lần thêm gốc sẽ trở thành xóa.

### Bài 2

Hai khoảng:

\[
[0,2),\qquad[4,6).
\]

Đầu ra:

~~~text
YES
NO
1
~~~

Khoảng \([0,6)\) làm cạnh tồn tại giả tại truy vấn \(3\), trong khi nó đã bị xóa và chưa được thêm lại.

### Bài 3

Sau hai union thành công, lịch sử có hai bản ghi. `unite(0,2)` thấy cùng gốc và không thêm bản ghi.

Sau `rollback(B)`:

~~~text
{0,1}, {2}, {3}
~~~

Sau `unite(2,3)`:

~~~text
{0,1}, {2,3}
~~~

Sau `rollback(A)`, trở về bốn tập đơn.

Số lời gọi union không bằng số phép sửa. Hoàn tác phải về độ dài lịch sử đã chụp, không dựa vào số cạnh hoặc số lời gọi.

### Bài 4

Các đoạn chuẩn:

~~~text
[2,4), [4,6), [6,7)
~~~

Lá \(5\) nhận cạnh đúng một lần từ bucket \([4,6)\). Lá \(7\) không nhận cạnh vì đầu phải \(7\) bị loại theo khoảng nửa mở.

Cạnh đặt ở một nút được áp dụng cho toàn bộ DFS của đoạn đó. Vì vậy, một bản ở \([2,4)\) phục vụ cả lá \(2\) và \(3\) mà không phải sao chép riêng xuống hai lá.

### Bài 5

Câu hỏi sau lần xóa thứ nhất: `YES`. Sau lần xóa thứ hai: `NO`.

Khi bắt đầu từ hai đỉnh rời nhau, cạnh đầu tạo một union thành công; cạnh song song còn lại không đổi DSU. Chỉ có một bản ghi, nên không được pop hai lần.

Nếu hai đầu đã được nối bằng một đường khác từ bucket tổ tiên, thậm chí cả hai cạnh đều có thể không tạo union thành công.

### Bài 6

Độ tăng số cặp:

\[
ab=3\cdot4=12.
\]

Nếu có biến tổng, cần khôi phục nó khi rollback, bằng giá trị cũ hoặc độ tăng đã lưu.

Số cặp lớn nhất:

\[
\binom{200\,000}{2}
=
19\,999\,900\,000,
\]

vượt số nguyên có dấu 32 bit.

Một cạnh nội bộ không làm thay đổi phân hoạch, nên số cặp đỉnh cùng thành phần không tăng.

### Bài 7

Cận trên:

\[
I\le50\,000+30\,000=80\,000.
\]

Một số khoảng có thể rỗng nên số khoảng thật cần chèn có thể ít hơn.

Mỗi khoảng được lưu ở \(O(\log(q+1))\) nút, không phải luôn đúng một nút. Snapshot chỉ là độ dài log.

Lịch sử đang sống không vượt \(n-1\) bản ghi trong DSU thuần kết nối, vì mỗi bản ghi còn tồn tại làm số thành phần giảm một.

### Bài 8

Hai cạnh đầu union thành công có thể cho tổng \(11\). Cạnh \(1\) còn lại trở thành no-op vì tam giác đã nối đủ.

MST thật chọn hai cạnh trọng số \(1\), tổng \(2\).

DSU kết nối chỉ cần một rừng bất kỳ có cùng phân hoạch; thứ tự áp dụng cạnh không bảo đảm lựa chọn tối ưu theo trọng số. MST động cần thêm cơ chế đáp ứng bài tối ưu riêng.

## 22. Quy trình giải bài kết nối động có xóa

1. **Đọc đúng truy vấn:** kết nối, số thành phần hay một đại lượng khác?
2. **Xác định chế độ thời gian:** online hay được đọc trước?
3. **Tận dụng trường hợp đơn giản:** chỉ thêm dùng DSU xuôi; chỉ xóa có thể đảo thời gian.
4. **Chốt danh tính cạnh:** mã riêng, cặp đỉnh đồ thị đơn hay số bản sao trong đa đồ thị.
5. **Chốt quy ước thời điểm:** trạng thái trước hay sau thao tác, khoảng đóng hay nửa mở.
6. **Tạo đúng các vòng đời:** cạnh đầu từ \(0\), thêm ở \(t\), xóa kết thúc \(t\), còn sống kết thúc \(q\).
7. **Phủ khoảng vào cây thời gian:** mỗi bucket chỉ chứa cạnh sống suốt đoạn của nút.
8. **Dùng DSU rollback phù hợp:** không nén đường đi; hợp nhất theo kích thước; log mọi trường bị sửa.
9. **Lưu snapshot trước bucket:** vào nút thêm cạnh, xử lý con hoặc lá, ra nút khôi phục.
10. **Không pop theo số cạnh:** quay về độ dài lịch sử.
11. **Tính đủ \(I\log q\) bản sao và chi phí tìm gốc:** không gọi rollback DSU là gần hằng số nếu cài đặt không nén.
12. **Đối chiếu nhỏ theo thời gian xuôi:** dùng BFS/DFS trên đồ thị thật để kiểm tra cả mô hình khoảng lẫn rollback.
13. **Thử xóa-thêm lại, cạnh song song, khuyên, truy vấn chính nó và thời gian rỗng.**
14. **Giữ đúng giới hạn áp dụng:** một bộ giải kết nối offline không tự hỗ trợ truy vấn online hoặc MST động.

Xóa cạnh không được giải bằng một phép tách tùy ý trong DSU. Bằng cách đưa mỗi cạnh vào đúng khoảng sống và duyệt cây thời gian với hoàn tác, ta luôn trả lời trên một trạng thái được tạo chỉ bằng các phép thêm, rồi khôi phục sạch trước khi chuyển sang nhánh tiếp theo.
