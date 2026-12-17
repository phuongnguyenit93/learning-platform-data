# Mô hình hóa đồ thị ẩn từ trạng thái và phép chuyển

Một đề bài không cần cho sẵn danh sách đỉnh và cạnh mới có thể giải bằng duyệt đồ thị. Di chuyển trong mê cung, đổi một chuỗi bằng các thao tác, điều khiển một thiết bị hoặc sử dụng các nguồn lực theo từng bước đều có thể tạo thành một **đồ thị trạng thái**.

Trong đồ thị đó:

- Một đỉnh biểu diễn một trạng thái đầy đủ của tình huống hiện tại.
- Một cạnh biểu diễn một thao tác hợp lệ từ trạng thái này sang trạng thái khác.
- Trọng số cạnh là chi phí của thao tác, nếu bài có chi phí.
- Trạng thái đầu và điều kiện đích được lấy từ yêu cầu của đề.

Đồ thị được gọi là **ẩn** vì ta thường không dựng trước danh sách mọi cạnh. Khi duyệt tới một trạng thái, chương trình sinh những trạng thái kế tiếp bằng đúng quy tắc thao tác.

Phần khó là tìm trạng thái vừa đủ: bỏ thiếu thông tin có thể làm hai tình huống khác nhau bị gộp sai; giữ quá nhiều lịch sử lại tạo số đỉnh không thể xử lý.

Bài học triển khai mê cung có chìa khóa và cửa, từ định nghĩa trạng thái tới BFS C++17, rồi mở rộng cách nhận diện những chiều thông tin khác cần giữ.

## 1. Từ hành động của đề tới một cạnh của đồ thị

Khi đọc một bài thao tác, hãy trả lời bốn câu hỏi trước khi chọn thuật toán:

1. Tại một thời điểm, những thông tin nào quyết định được phép làm gì tiếp theo?
2. Một thao tác thay đổi các thông tin đó như thế nào?
3. Chi phí thật của một thao tác là bao nhiêu?
4. Đề muốn tới đúng một trạng thái hay bất kỳ trạng thái nào thỏa một điều kiện?

Ví dụ, với di chuyển bốn hướng trên lưới không có điều kiện phụ, tọa độ hàng và cột thường đủ. Từ `(r,c)`, mỗi ô kề không phải tường tạo một trạng thái kế tiếp, mỗi bước đi tốn 1.

Nhưng nếu có cửa cần chìa khóa, cùng tọa độ với những chìa khác nhau sẽ có những phép di chuyển khác nhau. Tọa độ đơn thuần không còn mô tả đủ một đỉnh.

### Đồ thị ẩn vẫn là đồ thị có hướng theo nghĩa phép chuyển

Hai trạng thái u,v có cạnh u->v nếu thao tác từ u tạo ra đúng v. Không tự thêm cạnh ngược chỉ vì hai vị trí vật lý kề nhau.

Một thao tác tăng tài nguyên hoặc nhặt vật vĩnh viễn có thể không đảo ngược. Hình dạng mê cung đối xứng theo hai hướng không bảo đảm đồ thị trạng thái có cùng tính đối xứng đó.

Cũng không gộp nhiều thao tác gốc thành một cạnh chi phí 1 nếu tổng chi phí của chúng lớn hơn 1. Cách định nghĩa cạnh quyết định thuật toán đường đi nào phù hợp.

## 2. Tiêu chí của một trạng thái đủ thông tin

Hai lịch sử có thể được gộp vào một trạng thái nếu, từ điểm đó trở đi, chúng có:

- Cùng các hành động hợp lệ.
- Cùng kết quả trạng thái của mỗi hành động.
- Cùng chi phí tương lai theo cách tính của bài.
- Cùng cách đánh giá đã đạt đích hay chưa.

Chi phí đã dùng để tới trạng thái thường được lưu ở bảng khoảng cách, không nhất thiết nằm trong khóa trạng thái. Với bài đường ngắn nhất, nếu hai cách tới đúng cùng một trạng thái có chi phí khác nhau, cách rẻ hơn không mất một khả năng tương lai nào của cách đắt hơn.

Đó là cơ sở để chỉ giữ một khoảng cách tốt nhất cho mỗi trạng thái, thay vì giữ toàn bộ đường đi đã xảy ra.

### Thông tin quá ít

Chỉ giữ ô hiện tại khi có chìa khóa làm một lần tới ô không chìa bị coi như giống một lần tới ô có chìa. Chương trình có thể chặn chính lần quay lại cần thiết để mở cửa.

### Thông tin quá nhiều

Giữ toàn bộ chuỗi các ô đã đi qua phân biệt rất nhiều lịch sử có cùng vị trí và cùng tập chìa, dù tương lai của chúng giống nhau. Số lịch sử có thể tăng theo hàm mũ hoặc không bị chặn do đi vòng.

Một trạng thái tốt giữ một **bản tóm tắt có ý nghĩa đối với tương lai**, không phải một bản sao mọi điều đã xảy ra.

## 3. Bài toán mẫu: đường ngắn nhất trong mê cung có chìa khóa

Cho lưới H hàng, W cột. Mỗi ô là một trong:

| Ký tự | Ý nghĩa |
|---|---|
| `#` | Tường, không được đi vào |
| `.` | Ô trống |
| `S` | Vị trí bắt đầu |
| `T` | Vị trí đích |
| `a` tới chữ thường thứ K | Chìa khóa của một loại |
| `A` tới chữ hoa thứ K | Cửa cần chìa tương ứng |

Cụ thể loại t, đánh từ 0, dùng chìa ký tự `'a'+t` và cửa `'A'+t`. K có thể bằng 0, khi đó không có ô chìa hoặc cửa.

Quy tắc:

- Mỗi bước đi tới một ô kề trên, dưới, trái hoặc phải, tốn đúng 1.
- Không ra ngoài lưới và không đi vào tường.
- Cửa chỉ được bước vào khi đã có chìa tương ứng.
- Bước vào ô chìa sẽ nhận chìa ngay, không tốn thêm một bước riêng.
- Chìa được giữ vĩnh viễn, dùng nhiều lần, không bị tiêu hao khi qua cửa.
- Có thể nhặt lại một chìa đã có; tập chìa không đổi.
- Cần tới T, không bắt buộc thu đủ mọi loại chìa.

Giới hạn:

- `1<=H,W<=100`.
- `0<=K<=6`.
- Có đúng một S và đúng một T ở hai ô khác nhau.
- Chỉ xuất hiện các loại chìa và cửa thuộc K loại đã khai báo; một loại có thể không có chìa trong lưới hoặc có nhiều bản sao.

Đầu vào gồm `H W K`, sau đó H chuỗi độ dài W. In số bước nhỏ nhất, hoặc -1 nếu không thể tới T.

```text
Input
3 5 1
S.A.T
#.###
#a###

Output
8
```

Phải đi từ S tới ô ngay bên phải, đi xuống hai lần để lấy a, quay lại ô giao đó rồi đi qua A tới T. Tổng là `1+2+2+3=8` bước.

Hai lượt tới ô giao giống tọa độ nhưng khác tập chìa. Lượt đầu chưa qua được cửa; lượt sau thì qua được.

## 4. Trạng thái `(hàng,cột,mask)`

K loại chìa được biểu diễn bằng một mặt nạ K bit. Bit t bằng 1 khi đã có chìa loại t.

Ví dụ K=3:

- `mask=0`: chưa có chìa.
- `mask=5=101₂`: có a và c, chưa có b.
- `mask=7=111₂`: có đủ ba loại.

Định nghĩa một đỉnh là:

\[
state=(r,c,mask).
\]

Trạng thái bắt đầu là vị trí S với mask=0. Một trạng thái đạt đích khi vị trí là T, với **bất kỳ** mask nào.

### Vì sao không cần số lần đã đi qua cửa?

Chìa không tiêu hao, cửa không có một trạng thái mở riêng gây thay đổi hành vi về sau. Khả năng bước vào cửa chỉ phụ thuộc bit chìa tương ứng.

Cũng không cần biết nhặt chìa ở bản sao nào của cùng loại: các bản sao cho cùng quyền đi qua cửa, không có phần thưởng hoặc chi phí riêng.

Mỗi bước tương lai phụ thuộc đúng vị trí, mask và lưới cố định. Vì vậy hai lịch sử cùng bộ ba này có cùng bài toán còn lại.

### Vì sao mask nằm trong khóa visited?

Tới cùng ô với mask khác có thể mở những cạnh khác. Bảng đúng phải phân biệt các bộ ba, ví dụ `distance[r][c][mask]`, không chỉ `visited[r][c]`.

Tới lại đúng cùng bộ ba sau nhiều bước hơn không tạo lợi ích: các hành động về sau giống nhau và chi phí đã cao hơn. BFS có thể bỏ lần lặp đó.

Điều này không cấm quay lại cùng một **ô**. Một đường ngắn nhất có thể quay lại ô cũ sau khi nhặt thêm chìa, nhưng không cần lặp đúng cùng một trạng thái đầy đủ với chi phí dương.

## 5. Sinh trạng thái kế tiếp từ một bộ ba

Từ `(r,c,mask)`, thử tối đa bốn hướng. Với ô đích `(nr,nc)`:

1. Kiểm tra tọa độ trong lưới.
2. Nếu ô là tường, bỏ phép đi.
3. Nếu là cửa loại t mà bit t chưa có trong mask, bỏ phép đi.
4. Đặt nextMask=mask.
5. Nếu là chìa loại t, đặt bit t trong nextMask.
6. Trạng thái kế tiếp là `(nr,nc,nextMask)`, cạnh có chi phí 1.

Các phép bit:

```cpp
bool hasKey = (mask & (1 << type)) != 0;
int nextMask = mask | (1 << type);
```

Ở bài này type chỉ thuộc `0..5`, nên phép dịch với hằng int là trong miền phù hợp. Nếu số loại tăng tới độ rộng từ máy, phải chọn kiểu và số lần dịch đủ an toàn theo giới hạn mới.

### Nhận chìa trước khi đánh dấu trạng thái đích

Khi bước vào ô a, phải lưu trạng thái với bit a đã bật. Không đánh dấu ô đó ở mask cũ rồi mới sửa một biến không được lưu vào hàng đợi.

Tập chìa là một phần của trạng thái vừa đạt được sau thao tác đi. Dữ liệu trong queue, khoảng cách và khóa tra cứu phải nói về cùng trạng thái.

### Đồ thị trạng thái có thể có hướng và có chu trình

Từ một ô trống chưa có a, đi vào ô a cho mask mới có a. Đi ngược về ô trống vẫn giữ a, không trở lại trạng thái cũ chưa có chìa.

Tuy vậy, sau khi đã có a, đi qua lại giữa hai ô trống có thể tạo chu trình trong đồ thị trạng thái. Mask chỉ không giảm chưa đủ để kết luận toàn đồ thị là DAG; vị trí có thể thay đổi mà mask không tăng.

BFS dùng bảng đã thăm để xử lý các chu trình đó, không cần một thứ tự tô-pô.

## 6. Vì sao BFS phù hợp với đồ thị này?

Mỗi cạnh là đúng một bước di chuyển và có cùng chi phí 1. BFS xét trạng thái theo số bước không giảm bằng hàng đợi FIFO.

Giữ distance chưa thăm bằng -1. Khi sinh một nextState chưa thăm:

```text
distance[nextState] = distance[currentState] + 1
đưa nextState vào queue
```

Đánh dấu ngay khi đưa vào hàng đợi, không đợi tới lúc lấy ra. Nhiều trạng thái ở cùng lớp có thể cùng sinh một nextState; đánh dấu muộn làm nó bị thêm lặp nhiều lần.

Lần đầu BFS tới một trạng thái có khoảng cách nhỏ nhất. Nếu có một đường ngắn hơn, trạng thái đứng trước nó trên đường đó phải thuộc một lớp sớm hơn và đã có cơ hội sinh trạng thái này trước, mâu thuẫn với lần phát hiện đầu.

Khi lấy một trạng thái ở vị trí T ra khỏi hàng đợi, nó có khoảng cách nhỏ nhất trong mọi trạng thái đích. Có thể trả ngay mà không duyệt hết mọi mask còn lại.

### Tại sao không lấy DFS làm đường ngắn nhất?

DFS có thể tìm một đường, nhưng đường được tìm đầu tiên phụ thuộc thứ tự thử hướng và không được bảo đảm ít bước nhất. Lấy độ dài một đường DFS rồi coi đó là tối ưu là sai dù mô hình trạng thái đã đúng.

Nếu thao tác có chi phí khác nhau, BFS FIFO cũng không tự còn đúng. Cần chọn thuật toán từ trọng số của cạnh thật, không chỉ từ việc đồ thị đang được sinh ngầm.
## 7. Mã hóa trạng thái thành một chỉ số nguyên

Có `maskCount=2^K` tập chìa có thể biểu diễn. Với ô có chỉ số tuyến tính:

\[
cell=rW+c,
\]

mã trạng thái là:

\[
id=cell\cdot maskCount+mask.
\]

Đây là ánh xạ một–một trên các bộ ba hợp lệ trong miền tọa độ và mask.

Giải mã:

\[
mask=id\bmod maskCount,
\qquad cell=\lfloor id/maskCount\rfloor,
\]

\[
r=\lfloor cell/W\rfloor,
\qquad c=cell\bmod W.
\]

Queue chỉ cần lưu id, bảng khoảng cách là vector một chiều. Không bắt buộc cách lưu này: một struct gồm hàng,cột,mask cũng được, miễn bảng đánh dấu phân biệt đủ cả ba thành phần.

### Những trạng thái được cấp nhưng không tới được

Một ô tường vẫn có các id theo công thức, nhưng chương trình không sinh cạnh đi vào nó. Một ô chìa a có id với mask chưa chứa a, nhưng theo quy tắc nhận chìa ngay, những trạng thái đó cũng có thể không tới được từ nguồn.

Cấp một miền dày chứa cả những tổ hợp không tới được là hợp lệ khi số lượng đủ nhỏ. Bảng khoảng cách vẫn để -1 cho chúng; không được coi một id đã được cấp là một trạng thái đã thật sự xuất hiện.

Với K=0, maskCount=1 và mask luôn bằng 0. Mô hình trở lại BFS trên các ô thông thường, không cần một nhánh thuật toán riêng.

### Kiểm tra tích trước khi cấp phát

Theo giới hạn:

\[
H\cdot W\cdot2^K\le100\cdot100\cdot64=640000.
\]

Các tích và id nằm trong int theo bài mẫu. Nếu H,W hoặc K lớn hơn, phép nhân để tính số trạng thái có thể tràn hoặc yêu cầu dung lượng quá lớn trước khi BFS bắt đầu.

Không kết luận mảng vừa bộ nhớ chỉ vì mỗi chiều riêng có vẻ nhỏ. Cần tính tích các chiều, kiểu lưu mỗi ô và hàng đợi.

## 8. Chương trình C++17 đầy đủ

```cpp
#include <iostream>
#include <queue>
#include <string>
#include <vector>
using namespace std;

int shortestMoves(const vector<string>& grid, int keyTypes) {
    int height = static_cast<int>(grid.size());
    int width = static_cast<int>(grid[0].size());
    int maskCount = 1 << keyTypes;
    int stateCount = height * width * maskCount;

    int sourceCell = -1;
    int targetCell = -1;
    for (int row = 0; row < height; ++row) {
        for (int col = 0; col < width; ++col) {
            if (grid[row][col] == 'S') {
                sourceCell = row * width + col;
            } else if (grid[row][col] == 'T') {
                targetCell = row * width + col;
            }
        }
    }

    vector<int> distance(stateCount, -1);
    queue<int> ready;
    int sourceState = sourceCell * maskCount;
    distance[sourceState] = 0;
    ready.push(sourceState);

    const int rowChange[4] = {-1, 1, 0, 0};
    const int colChange[4] = {0, 0, -1, 1};

    while (!ready.empty()) {
        int state = ready.front();
        ready.pop();

        int mask = state % maskCount;
        int cell = state / maskCount;
        int row = cell / width;
        int col = cell % width;

        if (cell == targetCell) {
            return distance[state];
        }

        for (int direction = 0; direction < 4; ++direction) {
            int nextRow = row + rowChange[direction];
            int nextCol = col + colChange[direction];
            if (nextRow < 0 || nextRow >= height
                || nextCol < 0 || nextCol >= width) {
                continue;
            }

            char tile = grid[nextRow][nextCol];
            if (tile == '#') {
                continue;
            }

            if (tile >= 'A' && tile < 'A' + keyTypes) {
                int type = tile - 'A';
                if ((mask & (1 << type)) == 0) {
                    continue;
                }
            }

            int nextMask = mask;
            if (tile >= 'a' && tile < 'a' + keyTypes) {
                int type = tile - 'a';
                nextMask |= 1 << type;
            }

            int nextCell = nextRow * width + nextCol;
            int nextState = nextCell * maskCount + nextMask;
            if (distance[nextState] != -1) {
                continue;
            }

            distance[nextState] = distance[state] + 1;
            ready.push(nextState);
        }
    }
    return -1;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int height, width, keyTypes;
    cin >> height >> width >> keyTypes;
    vector<string> grid(height);
    for (string& row : grid) {
        cin >> row;
    }

    cout << shortestMoves(grid, keyTypes) << '\n';
    return 0;
}
```

Hàm dựa trên hợp đồng có đúng S,T, lưới không rỗng, mọi hàng có cùng độ rộng và ký tự thuộc miền đã cho. Với K<=6, các cửa chỉ thuộc A..F, nên S và T không bị nhận nhầm thành cửa.

Mã không sửa grid để đánh dấu đã thăm. Một ký tự ô có thể được dùng trong nhiều trạng thái mask khác nhau. Nếu thay mọi ô đã tới bằng `#`, chương trình sẽ cấm những lượt quay lại hợp lệ.

Bảng distance vừa giữ khoảng cách vừa giữ trạng thái đã phát hiện: -1 là chưa tới được, 0 là nguồn. Không dùng `if(distance[id])` làm điều kiện thăm vì giá trị 0 cũng là một khoảng cách hợp lệ.

### Điều kiện đích được kiểm tra ở đâu?

Sau khi lấy trạng thái ra khỏi queue, kiểm tra cell==targetCell. Không yêu cầu mask phải bằng `maskCount-1`, vì đề không bắt buộc nhặt đủ chìa.

Có thể kiểm tra lúc sinh một trạng thái đích trong một bản BFS được tổ chức đúng, nhưng cần giữ rõ tính chất khoảng cách theo lớp. Bản kiểm tra khi pop trực tiếp dùng thứ tự không giảm của hàng đợi và tránh trộn việc cập nhật với điều kiện dừng.

### Cửa không phải mục tiêu cần lưu thêm vào mask

Khi qua cửa, nextMask giữ nguyên. Không tắt bit tương ứng, vì chìa được tái sử dụng. Không bật một bit “cửa này từng được mở” vì trạng thái của cửa theo đề không đổi hành vi sau lần đi qua.

Nếu một bài khác cho cửa mở vĩnh viễn sau khi dùng một chìa bị tiêu hao, tình trạng cửa đã mở có thể trở thành thông tin cần giữ. Không dùng nguyên trạng thái hiện tại cho những quy tắc khác đó.

## 9. Lần theo ca cần quay lại vị trí cũ

Với ví dụ:

```text
S.A.T
#.###
#a###
```

Gọi J là ô `(0,1)`, cửa A ở `(0,2)`, chìa a ở `(2,1)`.

| Số bước trên đường tối ưu | Vị trí | Mask | Khả năng quan trọng |
|---:|---|---:|---|
| 0 | S tại `(0,0)` | 0 | Bắt đầu chưa có chìa |
| 1 | J tại `(0,1)` | 0 | Chưa đi vào A được |
| 2 | `(1,1)` | 0 | Đi về phía chìa |
| 3 | a tại `(2,1)` | 1 | Nhặt a trong cùng bước đáp xuống |
| 4 | `(1,1)` | 1 | Trạng thái mới dù cùng ô bước 2 |
| 5 | J tại `(0,1)` | 1 | Bây giờ có thể đi vào A |
| 6 | A tại `(0,2)` | 1 | Chìa vẫn được giữ |
| 7 | `(0,3)` | 1 | Tiếp tục tới đích |
| 8 | T tại `(0,4)` | 1 | Đạt đích |

Nếu visited chỉ theo tọa độ, `(1,1)` đã được đánh dấu ở bước 2. Lượt có chìa ở bước 4 bị loại, khiến đường qua cửa không bao giờ được tìm thấy.

Đây là một phản ví dụ về **mô hình trạng thái**, không phải về cách ưu tiên hướng trong queue. Đổi thứ tự trên,dưới,trái,phải không khôi phục được thông tin đã bị bỏ khỏi khóa visited.

BFS có thể còn thăm một số trạng thái khác trước khi tới đích. Bảng chỉ minh họa một đường tối ưu, không khẳng định toàn bộ lịch queue trùng với các dòng này.

## 10. Tính đúng đắn: đường trong mô hình và đường của đề

### Mỗi bước sinh là một hành động hợp lệ

Mã chỉ đi tới ô trong miền, không phải tường và đáp ứng điều kiện chìa của cửa. NextMask đúng tập chìa sau khi nhận chìa ở ô mới. Cạnh có chi phí 1 đúng với một bước của đề.

Do đó một đường từ nguồn trong đồ thị trạng thái luôn chuyển thành một quá trình đi hợp lệ trong mê cung, với cùng số bước.

### Mọi quá trình hợp lệ được mô hình giữ lại

Lấy một dãy di chuyển hợp lệ của đề. Ở mỗi thời điểm, ghi tọa độ và tập chìa đã giữ. Các bước đó cho một dãy bộ ba.

Mọi di chuyển hợp lệ đều vượt các điều kiện kiểm tra sinh cạnh, nên hai bộ ba liên tiếp có cạnh trong mô hình. Việc nhận chìa tự động khớp đúng phép OR nextMask.

Vì vậy mô hình không bỏ một đường hợp lệ nào chỉ do cách biểu diễn.

### Trạng thái đủ để bỏ các lần tới lại đắt hơn

Hai lần có cùng bộ ba cho cùng các thao tác tương lai và chi phí mỗi thao tác. Giữ lần tới ít bước nhất không làm mất một lời giải tốt hơn về sau.

BFS tính đúng lần tới ngắn nhất của mọi trạng thái mà nó phát hiện. Chọn trạng thái đích đầu tiên được lấy ra vì thế cho số bước tối ưu của đề, nhờ sự tương ứng đường hai chiều ở trên.

Nếu queue hết mà chưa có trạng thái tại T, không có đường tới một đỉnh đích trong mô hình. Sự tương ứng cũng cho biết không có quá trình đi hợp lệ trong mê cung, nên trả -1 đúng.

### Vì sao cần cả mô hình lẫn thuật toán?

BFS có thể hoàn toàn đúng trên một đồ thị bị mô hình sai. Nếu chỉ lưu tọa độ, nó tìm đường ngắn nhất của đồ thị đã gộp mất mask, không phải bài gốc.

Ngược lại, một mô hình đủ trạng thái nhưng dùng DFS đầu tiên để tối ưu số bước cũng có thể trả đường chưa ngắn nhất. Kiểm tra hai tầng riêng giúp xác định đúng nguyên nhân khi gặp WA.

## 11. Phân tích theo số trạng thái, không chỉ số ô

Đặt:

\[
N=HW2^K.
\]

Có nhiều nhất N bộ ba trong miền cấp. Mỗi bộ ba có không quá bốn cạnh đi ra và việc kiểm tra một cạnh có chi phí hằng số theo K<=6.

BFS đưa mỗi trạng thái vào queue tối đa một lần. Cận tổng:

- Đọc lưới: O(HW).
- Khởi tạo distance: O(N).
- Duyệt: O(N) theo cận tối đa bốn phép chuyển mỗi trạng thái.
- Bộ nhớ: O(N) cho distance và hàng đợi, cộng O(HW) lưới.

Nếu chỉ R trạng thái thực sự tới được, phần khám phá có thể chỉ theo O(R), nhưng bản mã vẫn khởi tạo vector N ô. Không bỏ chi phí cấp và khởi tạo khi báo tổng thời gian của cách cài dày này.

Ở giới hạn N<=640000, một vector int 4 byte cho distance cần nhiều nhất 2560000 byte dữ liệu. Queue còn giữ các id đang chờ, cùng phần quản lý container; không tính bộ nhớ toàn chương trình chỉ bằng vector distance.

Một đường ngắn nhất không cần lặp cùng một trạng thái vì mọi cạnh có chi phí dương. Số bước nếu có đáp án không vượt N-1, nên int đủ chứa khoảng cách của bài.

### Không cấp danh sách mọi cạnh

Các ô kề được tính khi trạng thái được lấy ra. Không cần vector kề cho từng bộ ba và không cần lưu bốn cạnh tiềm năng của mọi trạng thái ngay từ đầu.

Điều này tiết kiệm dữ liệu cạnh nhưng không xóa số đỉnh cần phân biệt. Một thuật toán sinh cạnh ngầm vẫn có thể cần thăm rất nhiều trạng thái; gọi nó là “đồ thị ẩn” không tự làm thời gian hằng số hoặc tuyến tính theo số ô vật lý.
## 12. Những chiều trạng thái thường xuất hiện trong đồ thị ẩn

Không dùng `(r,c,mask)` như một mẫu cố định cho mọi mê cung. Hãy thêm hoặc bỏ chiều theo những thông tin thật sự quyết định tương lai.

| Quy tắc của bài | Trạng thái có thể cần | Lý do |
|---|---|---|
| Chỉ đi trên lưới cố định | Vị trí | Khả năng đi tiếp chỉ phụ thuộc ô hiện tại |
| Có chìa giữ vĩnh viễn | Vị trí, tập chìa | Cửa hợp lệ phụ thuộc những loại đã nhặt |
| Phá được không quá B bức tường | Vị trí, số quyền còn lại hoặc đã dùng | Cùng ô nhưng ngân sách khác có thể đi tiếp khác nhau |
| Cửa đổi trạng thái theo chu kỳ P | Vị trí, thời gian modulo P | Cùng ô ở hai pha có thể có các cạnh khác nhau |
| Rẽ trái/phải có quy tắc hoặc chi phí | Vị trí, hướng hiện tại | Chi phí hoặc hành động tiếp theo phụ thuộc hướng |
| Hai đối tượng di chuyển đồng thời | Vị trí của cả hai | Va chạm và đích phụ thuộc cả cấu hình |
| Bước chẵn và bước lẻ có quy tắc khác | Vị trí, parity số bước | Lịch sử cần thiết được tóm bằng hai pha |

Đây là các gợi ý thiết kế, không phải khẳng định mỗi bài phải giữ toàn bộ các chiều trong bảng. Sau khi thêm một chiều, cần chứng minh các lịch sử cùng khóa thật sự tương đương và tính lại tích kích thước.

### Thời gian tuyệt đối có thể rút về pha không?

Nếu mọi quy tắc chỉ phụ thuộc `time mod P`, dùng pha có thể đủ. Một bước đi làm pha thành `(phase+1)%P`.

Nhưng nếu có một sự kiện duy nhất xảy ra ở thời điểm 100 rồi không lặp, chỉ giữ modulo P tùy ý có thể gộp sai thời điểm trước và sau sự kiện. Việc rút gọn thời gian cần theo đúng tính tuần hoàn của quy tắc.

Nếu được đứng chờ một lượt, phải sinh cạnh chờ với chi phí và thay đổi pha tương ứng. Không tự cho phép chờ chỉ vì nó làm lời giải thuận tiện hơn.

### Ngân sách và mặt nạ không phải lúc nào thay thế nhau

Nếu có B lần phá tường giống nhau và những lần sử dụng không để lại thay đổi vĩnh viễn của bản đồ, số lần đã dùng có thể là đủ.

Nếu tường đã phá giữ nguyên trạng thái mở cho những lượt quay lại, khả năng đi sau này có thể phụ thuộc **tường nào** đã phá, không chỉ tổng số lượng. Hai lịch sử dùng một quyền ở hai vị trí khác nhau chưa chắc tương đương.

Tương tự, chìa dùng một lần, cửa mở vĩnh viễn và kho chìa có nhiều bản sao là những thay đổi có thể cần trạng thái khác bài mẫu. Không giữ một bit duy nhất cho một loại nếu số lượng còn lại của loại đó ảnh hưởng tương lai.

### Hai đối tượng làm số đỉnh tăng nhanh

Nếu một đối tượng có M vị trí, hai đối tượng có thể tạo tới M² cặp vị trí trước khi xét các chiều khác. Không tính số trạng thái chỉ bằng 2M vì có hai nhân vật.

Nếu hai nhân vật không phân biệt và mọi quy tắc đối xứng, có thể tìm cách chuẩn hóa cặp vị trí, nhưng phải chứng minh việc đổi tên không làm khác hành động, đích hoặc chi phí. Chỉ vì hai vật trông giống nhau trong hình không đủ để gộp hai trạng thái.

## 13. Chọn BFS, 0-1 BFS hay Dijkstra từ phép chuyển

Đồ thị ẩn thay cách cung cấp cạnh, không thay những điều kiện áp dụng của thuật toán đường đi.

| Chi phí cạnh của mô hình | Thuật toán có thể cân nhắc |
|---|---|
| Mọi cạnh tốn cùng một đơn vị | BFS FIFO |
| Cạnh chỉ có chi phí 0 hoặc 1 | 0-1 BFS với deque và phép nới lỏng |
| Mọi cạnh có trọng số không âm | Dijkstra với cách quản lý khoảng cách phù hợp |
| Đồ thị là DAG đã được chứng minh | DP theo thứ tự tô-pô, có thể xử lý trọng số âm |
| Có cạnh âm trong đồ thị tổng quát | Cần thuật toán và điều kiện riêng, không dùng Dijkstra mặc định |

Ví dụ một ô dịch chuyển tức thời cho phép đi sang ô khác với chi phí 0. Nếu mô hình coi cạnh đó là một bước chi phí 1 rồi chạy BFS thường, kết quả là số cạnh của một bài khác, không phải thời gian thật.

Nếu một thao tác có giá 2 và thao tác khác giá 5, BFS có thể tìm đường ít thao tác nhất nhưng chi phí lớn hơn một đường nhiều thao tác. Phải giữ trọng số cạnh và dùng thuật toán tương ứng.

### Quy tắc đánh dấu cũng phụ thuộc thuật toán

Trong BFS mọi cạnh đơn vị, lần phát hiện đầu của trạng thái đã tối ưu nên có thể đánh dấu lúc đưa vào queue.

Trong Dijkstra hoặc 0-1 BFS, một trạng thái được phát hiện có thể còn được cải thiện qua một cạnh khác. Cần phép nới lỏng `newDistance<distance[next]` và quy tắc xử lý hàng đợi phù hợp.

Không sao chép nguyên điều kiện “đã từng thấy thì bỏ” của BFS đơn vị vào mọi thuật toán chỉ vì chúng cũng có một cấu trúc chứa trạng thái chờ.

### Cạnh có thể sinh nhanh nhưng rất nhiều

Nếu từ một trạng thái được phép thử mọi số từ 1 tới n, số láng giềng có thể là O(n), khác bốn hướng của lưới. Tổng thời gian không còn chỉ theo số trạng thái.

Một cận tổng quát cần tính:

\[
\text{số trạng thái xử lý}+\text{tổng chi phí sinh và xét các phép chuyển}.
\]

Nếu mỗi phép chuyển còn sao chép một chuỗi dài L, chi phí đó cũng phải được tính. Mã ngắn với một vòng sinh không chứng minh việc sinh láng giềng là hằng số.

## 14. Miền hữu hạn phải được chứng minh, không chọn tùy ý

Trên lưới mẫu, miền vị trí và tập chìa có cận rõ. Với một bài biến đổi số nguyên, không gian trạng thái có thể vô hạn nếu cứ cho phép nhân, cộng hoặc tăng mà không chặn.

Ví dụ từ số x được phép tạo `2*x`, `x+1` hoặc một phép khác. Trước khi cấp `visited[limit+1]`, cần trả lời vì sao tồn tại một lời giải tối ưu nằm hoàn toàn trong `[0,limit]`.

Không đặt limit bằng hai lần đích chỉ vì một bài tương tự từng dùng cận đó. Một phép chia, thao tác giảm có điều kiện hoặc điểm thưởng bên ngoài miền có thể khiến đường tối ưu cần vượt cận đã đoán.

Các nguồn để có cận hợp lệ gồm:

- Đề định nghĩa trạng thái chỉ thuộc một miền hữu hạn.
- Có một lập luận biến đổi mọi đường ra ngoài miền thành đường không đắt hơn nằm trong miền.
- Có giới hạn chi phí hoặc số thao tác đủ để chặn những trạng thái cần xét.
- Chỉ có một số cấu hình hữu hạn theo chính các đối tượng của đề.

Cận miền là một phần của chứng minh tính đầy đủ: bỏ trạng thái ngoài cận không được làm mất mọi lời giải tối ưu.

### Trạng thái chỉ được tạo khi tới được vẫn có thể quá nhiều

Dùng map hoặc unordered_map thay vector không làm một không gian vô hạn tự hữu hạn. Nếu BFS có thể đi tới vô số trạng thái mà đích không tới được, chương trình có thể tiếp tục sinh mãi.

Ngay cả trên một miền hữu hạn lớn, trạng thái thưa chỉ tiết kiệm khi lượng thật sự tới được đủ nhỏ. Cần có cận hoặc lý do dự kiến cho lượng đó theo ràng buộc, không chỉ dựa vào một số ca thuận lợi.

### Mã hóa không được làm hai trạng thái khác nhau trùng mã

Với một khóa nguyên nhiều chiều, tính các hệ số nhân từ độ lớn miền hợp lệ của từng chiều. Kiểm tra cả tính một–một và tràn số khi mã hóa.

Nếu lưu một struct làm khóa băm, phép bằng nhau phải so đủ các thành phần trạng thái. Hai khóa bằng nhau phải có cùng hash; hai khóa khác nhau có thể có cùng hash và container còn dùng equality để phân biệt.

Không dùng riêng mã hash như một định danh chắc chắn duy nhất mà bỏ phép kiểm tra trạng thái gốc: va chạm có thể gộp những đỉnh khác nhau.

## 15. Trạng thái trội và thông tin nhiều chìa hơn

Trong bài mẫu, giữ thêm chìa không gây bất lợi: không tăng phí đi, không đóng cửa khác và không giới hạn số chìa mang theo. Từ cùng một ô, một tập chìa lớn hơn cho phép ít nhất mọi hành động của tập nhỏ hơn.

Tuy vậy, không được vì thế chỉ giữ “mask có nhiều bit nhất” cho mỗi ô.

### Hai tập có cùng số chìa chưa chắc so sánh được

Tập `{a}` và `{b}` đều có một phần tử nhưng mở các cửa khác nhau. Số bit 1 không thay thế mask. Ngay cả `{a,b}` và `{a,c}` cũng không có một tập chứa tập còn lại.

Quan hệ có thể dùng là bao hàm tập: mask A chứa mask B khi:

\[
(A\mathbin{\&}B)=B.
\]

### Tài nguyên tốt hơn nhưng tới muộn hơn chưa chắc trội

Giả sử cùng ô, có một cách tới với tập chìa nhỏ trong 2 bước và một cách tới với tập chìa lớn trong 20 bước. Đường từ ô đó tới đích có thể không cần chìa thêm, nên cách 2 bước vẫn tạo đáp án tốt hơn.

Một trạng thái cùng ô với tập chìa A có thể làm trạng thái tập B không cần xét cho mục tiêu đường ngắn nhất khi đồng thời:

- A chứa B.
- Chi phí đã tới A không lớn hơn chi phí đã tới B.
- Các giả thiết “thêm chìa không gây hại” vẫn đúng với mọi phép chuyển và điều kiện đích.

Nếu thiếu một điều kiện, phép loại không được bảo đảm.

### Bản cơ sở giữ mọi mask để dễ kiểm tra

Mã trong bài không áp loại trội giữa hai mask khác nhau. Với K<=6, bảng H*W*2^K đủ nhỏ và biểu diễn trực tiếp mọi khả năng.

Một cơ chế loại trội cần thêm kiểm tra và chứng minh; kiểm tra bao hàm với nhiều mask cũng có chi phí. Không thêm nó chỉ để làm danh sách trạng thái có vẻ ít hơn khi bản đầy đủ đã đáp ứng giới hạn.

Mô hình hóa đúng trước, rồi chỉ tối ưu phần nào có lợi ích rõ ràng và vẫn giữ mọi đường cần thiết.

## 16. Các lỗi thường gặp khi dựng đồ thị ẩn

### Chỉ visited theo vị trí

Ca mê cung có nhánh lấy chìa rồi quay lại làm lỗi xuất hiện. Cùng tọa độ không có cùng tương lai khi tập chìa khác nhau.

### Đưa toàn bộ đường đã đi vào khóa trạng thái

Hai đường tới cùng vị trí và cùng mask bị tách thành nhiều khóa, dù tương lai giống nhau. Các vòng đi lại có thể làm số lịch sử tăng rất lớn.

Khoảng cách hoặc cha truy vết có thể được giữ theo trạng thái, không cần biến chúng thành một chiều của trạng thái chỉ để nhớ kết quả đã đi qua.

### Đánh dấu khi pop mà không ngăn thêm lặp

Nhiều trạng thái tiền nhiệm có thể cùng đưa một trạng thái chưa pop vào queue. Nếu không có cờ lúc enqueue hoặc một cơ chế tránh lặp tương đương, hàng đợi có thể phình lớn và phát sinh xử lý thừa.

Mã BFS đơn vị đánh dấu khi đưa vào queue, đúng với tính chất lần phát hiện đầu tối ưu.

### Quên đặt bit chìa hoặc đặt sau khi tạo id

Nếu nextState được mã hóa bằng mask cũ rồi chỉ cập nhật một biến khác, trạng thái có chìa không thật sự được đưa vào queue. Cửa tiếp theo vẫn bị coi là khóa.

Tạo nextMask trước, rồi dùng chính nó để mã hóa và đánh dấu.

### Tiêu hao chìa trong bài giữ chìa vĩnh viễn

Tắt bit sau khi qua cửa làm lời giải mất quyền qua những cửa cùng loại ở bước sau, giải một mô hình khác.

Một dãy có hai cửa cùng loại sau một chìa là ca trực tiếp để kiểm tra: một chìa của bài được dùng cho cả hai cửa.

### Bắt buộc nhặt đủ chìa dù đề chỉ hỏi tới đích

Đích là một tập trạng thái `(T,mask)`, không phải chỉ `(T,allKeys)`. Có loại chìa không xuất hiện nhưng cũng không cần cho đường tới T; chương trình vẫn phải có thể trả đáp án.

### Tự thêm hành động chưa được cho phép

Một bước đứng chờ, một lần đổi hướng miễn phí hoặc một phép quay về nguồn có thể làm thay đồ thị. Chỉ sinh hành động theo đề, không theo điều người viết nghĩ là hợp lý trong tình huống đời thực.

### Đồng nhất đường đi trong hình với đường đi trạng thái

Một đường trạng thái có thể đi qua cùng ô nhiều lần với những mask khác nhau. Cấm lặp ô như trong một đường đơn vật lý sẽ bỏ lời giải hợp lệ.

### Bỏ chi phí của một phần thao tác

Nhặt chìa trong bài này miễn phí ngoài bước đi, nên không thêm cạnh tốn 1 riêng. Một bài khác bắt thao tác nhặt tốn một lượt cần mô hình chi phí khác. Gộp hoặc tách bước phải giữ tổng phí thật.

### Chọn DFS vì hàm sinh cạnh dễ viết đệ quy

Cách cung cấp láng giềng không quyết định DFS hay BFS. Đề tối thiểu số bước đơn vị cần BFS hoặc một cách đường ngắn nhất tương đương có chứng minh.

### Không kiểm tra ký tự cửa trong miền hợp lệ

Nếu dùng kiểm tra “mọi chữ hoa là cửa”, S và T có thể bị nhận nhầm. Mã dùng đúng K loại A..F, tách khỏi S,T theo giới hạn. Nếu đề có quy ước ký tự rộng hơn, phải giữ việc phân loại rõ ràng tương ứng.

## 17. Ca kiểm tra mô hình với đáp án biết trước

Mỗi hàng là một lưới độc lập. Các hàng lưới trong cùng ô bảng được ngăn bởi dấu `/` để dễ đọc; đầu vào thật ghi mỗi hàng riêng.

| Lưới | K | Kết quả | Điều cần kiểm tra |
|---|---:|---:|---|
| `ST` | 0 | 1 | Sát đích, không có chìa |
| `S.T` | 0 | 2 | K=0 trở về BFS lưới |
| `S#T` | 0 | -1 | Tường chặn hết đường |
| `SaAT` | 1 | 3 | Nhận chìa rồi qua cửa |
| `SAaT` | 1 | -1 | Chìa nằm sau cửa không thể mở từ đầu |
| `SaAAT` | 1 | 4 | Một chìa dùng qua nhiều cửa cùng loại |
| `S.bBT` | 2 | 4 | Không cần có đủ a,b mới tới đích |
| `SAT / ...` | 1 | 4 | Có thể đi vòng mà không cần mở cửa |
| `SaAbBT` | 2 | 5 | Hai loại chìa và cửa |
| `SaaA.T` | 1 | 5 | Nhặt lại cùng loại không tăng số bit |
| `S.A.T / #.### / #a###` | 1 | 8 | Quay lại cùng tọa độ với mask khác |

Trong ca `S.bBT`, hai loại a,b được khai báo, nhưng không có a và không có cửa A. Đích vẫn tới được với riêng b. Đây là dữ liệu hợp lệ theo đề, kiểm tra việc không ép mask đích phải có đủ mọi loại.

Trong ca `SAT / ...`, đường dưới có bốn bước từ S tới T. Không có chìa a nên cửa A không được bước vào, nhưng không cần cửa đó để tới đích.

### Kiểm tra biên lưới và mã hóa

- S hoặc T nằm ở góc và cạnh ngoài.
- H=1 hoặc W=1.
- K=0 và K=6.
- Một chìa có nhiều ô giống nhau.
- Có cửa nhưng chìa tương ứng không xuất hiện.
- Lưới nhiều tường chia thành vùng không tới được.
- Nhiều ô trống cho phép đi vòng, kiểm tra không enqueue cùng bộ ba lặp lại.

Tạo một ca đạt tích H*W*2^K lớn để kiểm tra cấp phát, nhưng không khẳng định mọi tổ hợp trong bảng dày đều tới được. Một lưới không có đường nhặt chìa có thể chỉ phát hiện một phần nhỏ miền mask.

### Không dùng đầu vào ngoài hợp đồng để bác bỏ mã mẫu

Đề đã yêu cầu đúng một S,T và K<=6. Một lưới thiếu S, có ký tự cửa ngoài miền hoặc số hàng bằng 0 không phải test hợp lệ của bài này.

Có thể thêm bước xác thực trong một thư viện dùng rộng hơn, nhưng cần tách việc hỗ trợ dữ liệu lỗi với chứng minh đường ngắn nhất trên đầu vào đã chốt.

## 18. Đối chiếu phần sinh cạnh độc lập với phần BFS

Để gỡ lỗi mô hình, không chỉ nhìn số bước cuối. Trên một lưới rất nhỏ, có thể liệt kê các bộ ba và dựng danh sách cạnh tường minh theo quy tắc rồi so với các trạng thái kế tiếp mà hàm sinh trả ra.

Với từng cạnh `(r,c,mask)->(nr,nc,nextMask)`, kiểm tra trực tiếp:

- Hai tọa độ chênh nhau đúng một bước bốn hướng.
- Ô mới không ra ngoài và không phải tường.
- Nếu là cửa, mask nguồn có chìa.
- nextMask đúng bằng mask nguồn cộng chìa ở ô mới, không tự bật chìa khác.
- Chi phí bằng 1.

Chiều ngược lại cũng cần kiểm tra: mỗi bước hợp lệ theo đề phải có trong danh sách sinh. Một bộ sinh chỉ trả ít cạnh nhưng các cạnh trả ra đều hợp lệ vẫn có thể bỏ mất đường cần thiết.

### Dựng đồ thị nhỏ tường minh có giúp kiểm tra thuật toán không?

Có thể dùng một cách đường ngắn nhất độc lập trên đồ thị tường minh, chẳng hạn Floyd–Warshall khi số trạng thái rất nhỏ, rồi lấy min khoảng cách từ nguồn tới mọi đỉnh có tọa độ T.

Chi phí Floyd theo số đỉnh là bậc ba, nên chỉ thích hợp cho lưới cực nhỏ và ít chìa. Không dựng toàn bộ đồ thị hàng trăm nghìn trạng thái rồi chạy cách đối chiếu này.

Nếu hai cách dùng chung nguyên hàm sinh cạnh có lỗi, chúng vẫn có thể cho cùng đáp án sai. Vì vậy cần cả các ca có đường giải tay như nhánh quay lại lấy chìa, và kiểm tra hợp đồng từng phép chuyển.

### Kiểm tra đường làm chứng

Nếu cần hoặc muốn khôi phục đường, lưu `parentState[next]=current` khi lần đầu phát hiện. Từ trạng thái T đã chọn, đi ngược cha rồi đảo dãy.

Kiểm tra đường từ lưới gốc:

1. Điểm đầu đúng S, mask khởi đầu bằng 0.
2. Mỗi cặp liên tiếp là một bước hợp lệ.
3. Chìa được thêm đúng lúc, không mất sau cửa.
4. Điểm cuối là T.
5. Số bước bằng khoảng cách đã báo.

Đừng chỉ kiểm tra tọa độ liên tiếp: một đường hình học có thể đi qua cửa lúc chưa có chìa. Cũng đừng bỏ mọi lần lặp tọa độ khỏi đường làm chứng vì có thể đang xóa chính lượt quay lại cần thiết.

Cha truy vết không cần nằm trong khóa visited; nó là dữ liệu để giải thích một đường tới trạng thái đã được định nghĩa, không làm thay đổi phép chuyển tương lai.

## 19. Tính chất giúp tự kiểm tra

### Thứ tự thử hướng không đổi khoảng cách tối ưu

Đổi thứ tự bốn hướng có thể đổi đường làm chứng khi có nhiều đường ngắn nhất. Khoảng cách cuối và khả năng tới đích phải giữ nguyên.

Nếu đáp án thay đổi, kiểm tra việc đánh dấu, điều kiện dừng hoặc dữ liệu trạng thái bị dùng chung và sửa sai giữa các nhánh. Không bắt hai đường tối ưu phải có cùng chuỗi tọa độ.

### Đổi tên loại chìa nhất quán

Hoán vị tên a,b,... và các cửa tương ứng trong cùng lưới không đổi số bước tối ưu, nếu phép ánh xạ loại vẫn đúng. Điều này kiểm tra việc dùng bit theo đúng loại thay vì theo một thứ tự nhặt tình cờ.

### Thay một cửa bằng ô trống không làm đường tối ưu tệ hơn

Nó chỉ bỏ một điều kiện đi vào, không loại bước cũ. Nếu trước có đường, đáp án mới không lớn hơn đáp án cũ. Một trường hợp không tới được có thể trở nên tới được; cần so khả năng tới trước khi so số -1 như một khoảng cách thật.

### Thêm chìa mới không gây hại theo quy tắc bài mẫu

Đổi một ô trống thành một ô chìa thuộc một loại đã khai báo không cấm một bước đi cũ, nên không làm mất đường đã có hoặc tăng khoảng cách tối ưu.

Tính chất này dựa vào chìa không có giới hạn mang theo, không tiêu hao và không tạo phí. Nếu một bài khác phạt việc nhặt hoặc bắt chọn bỏ vật, phải suy lại.

### K=0 cho mô hình nền

Khi không có chìa hoặc cửa, cấu trúc phải cho cùng kết quả với BFS vị trí hai chiều thông thường. Đây là cách kiểm tra phần mã hóa maskCount=1 mà không bỏ các ca nhiều mask bắt buộc.

### Khoảng cách của trạng thái đã phát hiện

Với mỗi cạnh sinh từ trạng thái u, đường tới u nối cạnh đó tạo một đường ứng viên tới v dài `distance[u]+1`. Sau khi BFS đầy đủ kết thúc, nếu v tới được thì khoảng cách tối ưu của v không lớn hơn ứng viên ấy.

Nếu dừng ngay tại đích, không áp các kiểm tra đòi toàn bộ trạng thái đã được khám phá cho những vùng BFS chưa chạy. Phạm vi bằng chứng của dữ liệu ghi lại phải khớp với điều kiện dừng thực tế.

Các ca, phép biến đổi và cách đối chiếu trong bài là thiết kế tự thực hành. Bài không khẳng định đã chạy chương trình, benchmark hoặc nhận một verdict AC từ hệ thống chấm.

## 20. Quy trình mô hình hóa trước khi viết hàm duyệt

1. Liệt kê thông tin cần để quyết định hành động tiếp theo và điều kiện đích.
2. Đề xuất khóa trạng thái, rồi tìm hai lịch sử cùng khóa nhưng có tương lai khác nhau để thử bác bỏ nó.
3. Nếu có thông tin dư, chứng minh các lịch sử bị gộp thật sự tương đương hoặc bị trội theo mục tiêu.
4. Viết trạng thái nguồn và tập trạng thái đích chính xác.
5. Viết một phép chuyển có đủ điều kiện hợp lệ, thay đổi dữ liệu và chi phí.
6. Chứng minh mỗi hành động của đề có cạnh mô hình tương ứng và mỗi cạnh mô hình là một hành động hợp lệ.
7. Chọn thuật toán từ trọng số cạnh và cấu trúc phụ thuộc, không từ tên bối cảnh.
8. Chặn số trạng thái, số láng giềng, thời gian sinh cạnh và dung lượng bảng đánh dấu.
9. Chọn mã hóa dày hoặc cấu trúc khóa thưa, kiểm tra kiểu và tính một–một.
10. Tạo ca cần quay lại vị trí cũ với thông tin mới, ca không tới được và ca biên nhỏ; đối chiếu đường làm chứng nếu có.

Nếu chương trình tìm được đường không hợp lệ, kiểm tra bộ sinh cạnh và thứ tự nhận tài nguyên. Nếu bỏ sót đường quay lại sau khi có chìa, kiểm tra khóa visited. Nếu tìm đường hợp lệ nhưng chưa ngắn nhất, kiểm tra thuật toán đường đi, trọng số và thời điểm đánh dấu.

Nếu TLE hoặc MLE, tính lại tích các chiều và chi phí sinh láng giềng trước khi đổi queue hay tăng tốc nhập xuất. Một chiều mask quá lớn hoặc việc sao chép toàn lịch sử không được sửa chỉ bằng một container nhanh hơn.

## 21. Câu hỏi tự kiểm tra

### Câu 1: Tại sao một ô mê cung không luôn tương ứng đúng một đỉnh?

**Gợi ý giải:** Cùng ô nhưng khác tập chìa có các bước vào cửa khác nhau. Cần phân biệt trạng thái đầy đủ, ở bài mẫu là vị trí cùng mask.

### Câu 2: Có cần lưu toàn bộ đường đã đi để chọn hành động sau không?

**Gợi ý giải:** Không theo quy tắc mẫu. Vị trí, tập chìa và lưới cố định đủ quyết định tương lai. Đường hoặc cha có thể lưu riêng để truy vết, không phải chiều trạng thái.

### Câu 3: Vì sao được đánh dấu ngay khi enqueue trong BFS này?

**Gợi ý giải:** Mọi cạnh tốn 1, FIFO khám phá theo số bước không giảm nên lần phát hiện đầu đã tối ưu. Nó còn tránh nhiều tiền nhiệm đưa cùng trạng thái vào queue lặp.

### Câu 4: Đã có thêm một chìa thì có được bỏ mọi trạng thái ít chìa hơn tại cùng ô không?

**Gợi ý giải:** Không tùy ý. Cần ít nhất điều kiện tập mới chứa tập cũ, chi phí tới không lớn hơn và việc thêm chìa không gây hại. Tới muộn hơn với nhiều chìa chưa chắc tốt hơn cho đường tới đích.

### Câu 5: Mask chỉ tăng có chứng minh đồ thị là DAG không?

**Gợi ý giải:** Không. Nó có thể giữ nguyên khi đi qua các ô trống, và vị trí có thể quay lại tạo chu trình trong cùng mask. Cần một đại lượng tăng nghiêm ngặt trên mọi cạnh mới loại được chu trình theo cách đó.

### Câu 6: Nếu dịch chuyển tức thời tốn 0, có dùng nguyên BFS FIFO chi phí 1 không?

**Gợi ý giải:** Không. Phải giữ đúng chi phí cạnh; với các cạnh chỉ 0 hoặc 1 có thể dùng 0-1 BFS và phép nới lỏng phù hợp. BFS thường sẽ tối ưu số cạnh của mô hình sai chi phí.

### Câu 7: Tại sao visited bằng bảng băm không tự giải được miền số nguyên vô hạn?

**Gợi ý giải:** Nó chỉ đổi cách lưu những trạng thái đã tới. Nếu có vô hạn trạng thái sinh được và không tới đích, phép duyệt vẫn có thể không dừng. Cần một cận miền hoặc một lập luận khác phù hợp.

### Câu 8: Query đích có cần mask bằng tất cả bit 1 không?

**Gợi ý giải:** Không trong đề mẫu. Chỉ cần vị trí T, mask nào cũng hợp lệ. Bắt thu đủ chìa là thay đổi mục tiêu của bài.

### Câu 9: Mô hình đủ trạng thái có bảo đảm DFS đầu tiên tìm đường ngắn nhất không?

**Gợi ý giải:** Không. Mô hình và thuật toán là hai tầng riêng. DFS không có bảo đảm ít bước nhất; với cạnh đơn vị, BFS cung cấp bảo đảm đó.

### Câu 10: Khi so hai lời giải, có cần đường làm chứng giống nhau không?

**Gợi ý giải:** Không nếu đề chấp nhận một đường tối ưu bất kỳ. Cần so khả năng tới, độ dài tối ưu và tính hợp lệ từng bước. Thứ tự thử hướng có thể chọn những đường ngắn nhất khác nhau.