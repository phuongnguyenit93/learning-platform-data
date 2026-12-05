# Không gian đầu vào, đầu ra và không gian phụ trợ

*Chương: Không gian và cấp phát*

Trong phân tích thuật toán, thời gian chạy cho biết một giải pháp cần bao nhiêu công việc, còn phân tích không gian cho biết giải pháp cần bao nhiêu bộ nhớ khi kích thước dữ liệu tăng lên. Hai thuật toán có thể cho cùng kết quả và có thời gian chạy gần nhau nhưng yêu cầu bộ nhớ rất khác nhau. Một thuật toán phù hợp với dữ liệu vài nghìn phần tử có thể không còn dùng được khi dữ liệu tăng lên hàng triệu phần tử vì nó tạo thêm nhiều mảng, bảng tra cứu hoặc khung đệ quy.

Bài học này thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Trong phạm vi module, người học đánh giá tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp và đệ quy, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó, xử lý song song, chi phí vào/ra và đo thực nghiệm. Việc tách riêng không gian đầu vào, đầu ra và phụ trợ là bước nền tảng để so sánh các giải pháp một cách công bằng.

## 1. Ba loại không gian cần phân biệt

Giả sử thuật toán nhận một đầu vào có kích thước \(n\), xử lý dữ liệu và tạo ra kết quả. Khi phân tích bộ nhớ, hãy xác định ba phần sau.

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| **Không gian đầu vào** | Bộ nhớ dùng để biểu diễn dữ liệu mà thuật toán nhận được | Mảng gồm \(n\) số, danh sách kề của đồ thị, ma trận đầu vào |
| **Không gian đầu ra** | Bộ nhớ cần để lưu kết quả theo đặc tả | Mảng đã sắp xếp mới, danh sách các phần tử thỏa điều kiện, đường đi tìm được |
| **Không gian phụ trợ** | Bộ nhớ bổ sung mà quá trình tính toán sử dụng ngoài vùng lưu đầu vào và đầu ra | Biến tạm, mảng đánh dấu, hàng đợi, bảng nhớ kết quả, ngăn xếp đệ quy |

**Không gian phụ trợ** (auxiliary space) thường là đại lượng được hỏi khi đề bài yêu cầu phân tích bộ nhớ phụ thêm. Theo quy ước phổ biến, nó không tính vùng đầu vào và vùng đầu ra riêng biệt, nhưng có tính các cấu trúc dữ liệu mà thuật toán tạo ra để làm việc. Một số tài liệu dùng thuật ngữ “không gian thuật toán” theo quy ước bao gồm cả đầu ra hoặc cả đầu vào. Vì vậy, khi trình bày kết quả, cần nói rõ quy ước đang dùng.

Nếu ba vùng lưu trữ tách biệt và cùng tồn tại, có thể viết:

\[
S_{\text{tổng}}(n)
= S_{\text{đầu vào}}(n)
+ S_{\text{đầu ra}}(n)
+ S_{\text{phụ trợ}}(n)
\]

Đây là cách phân loại để kiểm kê bộ nhớ. Nếu đầu ra ghi đè lên đầu vào, hai vùng dùng chung bộ nhớ hoặc một cấu trúc chỉ là góc nhìn (view) trên cấu trúc khác, không được cộng cùng một vùng hai lần. Khi đánh giá mức tiêu thụ thực tế, đại lượng quan trọng là lượng bộ nhớ còn sống đồng thời tại thời điểm cao nhất.

### Vì sao phải tách riêng?

- Đầu vào thường đã được cấp phát bởi bên gọi thuật toán. Tính nó vào bộ nhớ phụ trợ có thể khiến một thuật toán tại chỗ trông tốn bộ nhớ hơn thực tế.
- Đầu ra có thể là yêu cầu bắt buộc của bài toán. Nếu phải trả về một danh sách gồm \(n\) phần tử, bản thân kết quả đã cần \(\Theta(n)\) ô lưu trữ khi được vật chất hóa.
- Không gian phụ trợ phản ánh chi phí bổ sung do cách tổ chức tính toán. Đây là phần thường có thể giảm bằng cách tái sử dụng bộ nhớ, xử lý từng phần hoặc thay đổi cấu trúc dữ liệu.

Ví dụ, thuật toán đảo ngược một mảng ngay trên mảng đó có thể chỉ cần vài biến tạm, trong khi thuật toán tạo một mảng đảo ngược mới cần thêm bộ nhớ tỷ lệ với số phần tử. Cả hai đều xử lý cùng một đầu vào và tạo ra cùng thứ tự kết quả, nhưng cách phân bổ bộ nhớ khác nhau.

## 2. Mô hình đo bộ nhớ và kích thước đầu vào

### 2.1. Xác định kích thước \(n\)

Không gian phải được biểu diễn theo kích thước đầu vào có ý nghĩa đối với bài toán. Một vài ví dụ:

- Mảng có \(n\) phần tử: thường lấy \(n\) là số phần tử.
- Đồ thị có \(V\) đỉnh và \(E\) cạnh: dùng cả \(V\) và \(E\), vì số cạnh ảnh hưởng đến kích thước biểu diễn.
- Ma trận có \(r\) hàng và \(c\) cột: số ô là \(rc\).
- Chuỗi có \(n\) ký tự: cần xác định ký tự được xem là một đơn vị lưu trữ hay có độ dài mã hóa thay đổi.
- Số nguyên lớn: cần xét số bit dùng để biểu diễn giá trị, không chỉ số lượng biến số nguyên.

Trong nhiều phân tích cơ bản, ta dùng mô hình **word-RAM**: một từ máy có kích thước cố định đủ chứa một chỉ số hoặc một số nguyên trong miền đang xét; đọc, ghi và thao tác trên một từ được tính là chi phí hằng số. Theo mô hình này, một mảng gồm \(n\) từ có không gian \(\Theta(n)\).

Nếu giá trị đầu vào có thể lớn tùy ý, mô hình từ cố định có thể che khuất chi phí thật. Chẳng hạn, một số nguyên có \(b\) bit cần \(\Theta(b)\) bit để lưu; một mảng gồm \(n\) số như vậy cần \(\Theta(nb)\) bit, chưa kể phần quản lý cấu trúc. Khi phân tích số học độ chính xác tùy ý hoặc dữ liệu mã hóa, nên nêu rõ đang đo theo từ máy hay theo bit.

### 2.2. Ký pháp tiệm cận

Không gian thường được mô tả bằng các ký pháp:

- \(O(f(n))\): cận trên tiệm cận; bộ nhớ tăng không nhanh hơn một bội số của \(f(n)\), kể từ một kích thước đủ lớn.
- \(\Omega(f(n))\): cận dưới tiệm cận.
- \(\Theta(f(n))\): cận trên và cận dưới cùng bậc, tức tốc độ tăng được xác định chặt.

Ví dụ, nếu thuật toán luôn giữ một mảng phụ có \(n\) phần tử thì không gian phụ trợ là \(\Theta(n)\). Nếu nó chỉ dùng một số cố định biến và không tạo cấu trúc tăng theo \(n\), không gian phụ trợ là \(\Theta(1)\).

Khi chỉ biết một cận trên, hãy viết \(O(n)\), không tự kết luận \(\Theta(n)\). Muốn khẳng định \(\Theta(n)\), cần có cả lập luận rằng thuật toán dùng tối đa bậc \(n\) và trong trường hợp đang xét nó thực sự cần một lượng bộ nhớ bậc \(n\).

### 2.3. Bộ nhớ cực đại đồng thời và tổng lượng cấp phát

Phân tích không gian thường quan tâm đến **bộ nhớ cực đại còn sống đồng thời** (peak live memory), không phải tổng số byte từng được cấp phát trong toàn bộ quá trình.

Ví dụ, một vòng lặp tạo một mảng tạm kích thước \(n\), dùng xong rồi giải phóng, sau đó mới tạo mảng tạm khác cùng kích thước. Tổng lượng cấp phát trong cả vòng đời có thể là nhiều lần \(n\), nhưng nếu hai mảng không cùng tồn tại thì bộ nhớ phụ trợ cực đại vẫn là \(O(n)\). Ngược lại, nếu giữ lại tất cả các mảng, bộ nhớ có thể tăng theo số vòng lặp.

Tổng lượng cấp phát vẫn có ý nghĩa khi phân tích thời gian cấp phát, áp lực lên bộ thu gom rác hoặc lưu lượng bộ nhớ. Tuy nhiên, không nên nhầm đại lượng đó với không gian cực đại.

## 3. Quy tắc kiểm kê bộ nhớ

Trước khi tính độ phức tạp, hãy xác định dữ liệu nào thực sự được lưu và thời gian tồn tại của nó.

1. **Liệt kê cấu trúc được giữ lại.** Ghi nhận mảng, danh sách, tập hợp, bảng băm, hàng đợi, ngăn xếp, cây, bộ đệm và các biến có kích thước phụ thuộc đầu vào.
2. **Xác định kích thước từng cấu trúc.** Một biến đếm thường cần \(O(1)\) từ; một mảng \(n\) phần tử cần \(O(n)\) từ; ma trận \(n \times n\) cần \(O(n^2)\) ô.
3. **Tính cả ngăn xếp lời gọi.** Mỗi lời gọi đệ quy đang hoạt động giữ một khung lời gọi. Nếu độ sâu tối đa là \(d(n)\) và mỗi khung có kích thước hằng số, ngăn xếp dùng \(O(d(n))\).
4. **Xét thời điểm cùng tồn tại.** Cộng kích thước các vùng còn sống đồng thời; không cộng các vùng đã được giải phóng hoặc không thể tồn tại cùng lúc.
5. **Phân loại đầu vào, đầu ra và phụ trợ.** Nêu rõ vùng nào thuộc mỗi loại và liệu đầu ra có ghi đè lên đầu vào hay không.
6. **Rút gọn theo bậc tăng trưởng.** Nếu có \(O(n)\), \(O(\log n)\) và \(O(1)\) vùng cùng tồn tại, tổng là \(O(n+\log n+1)=O(n)\).

Với nhiều cấu trúc có kích thước khác nhau, hãy giữ biểu thức theo các tham số trước khi rút gọn. Chẳng hạn, một đồ thị có thể cần \(O(V+E)\) ô để biểu diễn đầu vào và \(O(V)\) ô phụ trợ cho tìm kiếm.

## 4. Các ví dụ cơ bản

### 4.1. Tính tổng các phần tử của mảng

~~~python
def tinh_tong(a):
    tong = 0
    for x in a:
        tong += x
    return tong
~~~

Giả sử đầu vào là mảng gồm \(n\) số và mỗi số chiếm một từ trong mô hình đang dùng:

- Đầu vào: mảng \(a\), chiếm \(\Theta(n)\).
- Đầu ra: một giá trị tổng, chiếm \(O(1)\) từ trong mô hình từ máy.
- Phụ trợ: biến **tong** và biến lặp, số lượng không tăng theo \(n\), nên là \(\Theta(1)\).

Vì vậy, không gian phụ trợ là \(\Theta(1)\). Nếu tính cả vùng đầu vào, bộ nhớ tổng thể có bậc \(\Theta(n)\). Nếu số nguyên có thể tăng độ dài theo \(n\), cần phân tích thêm số bit của biến tổng.

### 4.2. Đảo mảng tại chỗ

~~~python
def dao_nguoc_tai_cho(a):
    trai = 0
    phai = len(a) - 1
    while trai < phai:
        a[trai], a[phai] = a[phai], a[trai]
        trai += 1
        phai -= 1
~~~

Thuật toán hoán đổi phần tử ở hai đầu rồi tiến dần vào giữa. Nó không tạo mảng mới có kích thước phụ thuộc \(n\). Các chỉ số và giá trị tạm dùng số lượng từ hằng số, nên không gian phụ trợ là \(\Theta(1)\). Mảng đầu vào đã chứa kết quả sau khi xử lý; nếu đặc tả cho phép sửa đổi đầu vào, không cần tính một vùng đầu ra riêng.

Đây là một ví dụ của thuật toán **tại chỗ** (in-place). Trong nhiều bài toán, “tại chỗ” có nghĩa thuật toán dùng lượng bộ nhớ phụ trợ hằng số hoặc rất nhỏ so với đầu vào. Cần đọc định nghĩa cụ thể của bài toán vì một số tài liệu vẫn cho phép \(O(\log n)\) bộ nhớ ngăn xếp khi gọi thuật toán là tại chỗ.

### 4.3. Sao chép mảng

~~~python
def sao_chep(a):
    ket_qua = []
    for x in a:
        ket_qua.append(x)
    return ket_qua
~~~

Mảng **ket_qua** chứa tối đa \(n\) phần tử. Nếu coi nó là đầu ra, không gian đầu ra là \(O(n)\); phần biến lặp và biến tạm là \(O(1)\). Nếu đề bài định nghĩa mọi bộ nhớ mới được tạo là không gian phụ trợ, kết quả được báo là \(O(n)\) bộ nhớ bổ sung. Hai cách diễn đạt không mâu thuẫn: chúng đang dùng hai quy ước phân loại khác nhau. Điều quan trọng là ghi rõ mảng kết quả được tính vào đầu ra hay phụ trợ.

### 4.4. Lọc phần tử

~~~python
def loc(a, dieu_kien):
    ket_qua = []
    for x in a:
        if dieu_kien(x):
            ket_qua.append(x)
    return ket_qua
~~~

Gọi \(k\) là số phần tử thỏa điều kiện, với \(0 \leq k \leq n\). Đầu ra cần \(O(k)\) phần tử. Ngoài danh sách kết quả, vòng lặp chỉ cần một lượng bộ nhớ hằng số. Do đó:

- Không gian đầu ra: \(O(k)\).
- Không gian phụ trợ ngoài đầu ra: \(O(1)\).
- Nếu tính mọi bộ nhớ mới tạo là bộ nhớ bổ sung: \(O(k)\), và cận trên theo \(n\) là \(O(n)\).

Nếu kết quả được gửi dần đến một luồng ghi (stream) và bên nhận không giữ lại toàn bộ phần tử, thuật toán có thể duy trì \(O(1)\) bộ nhớ phụ trợ. Bộ nhớ mà bên nhận sử dụng thuộc phạm vi của bên nhận, trừ khi bài toán yêu cầu phân tích toàn bộ hệ thống.

### 4.5. Tìm kiếm nhị phân lặp và đệ quy

Phiên bản lặp chỉ duy trì hai biên và một vị trí giữa:

~~~python
def tim_nhi_phan(a, x):
    trai, phai = 0, len(a) - 1
    while trai <= phai:
        giua = (trai + phai) // 2
        if a[giua] == x:
            return giua
        if a[giua] < x:
            trai = giua + 1
        else:
            phai = giua - 1
    return -1
~~~

Không gian phụ trợ của phiên bản lặp là \(\Theta(1)\). Nếu viết thành lời gọi đệ quy, mỗi bước giảm kích thước đoạn tìm kiếm xuống khoảng một nửa. Độ sâu đệ quy tối đa là \(\Theta(\log n)\), nên ngăn xếp lời gọi dùng \(O(\log n)\) bộ nhớ. Hai cách cài đặt có cùng bậc thời gian \(O(\log n)\), nhưng yêu cầu bộ nhớ phụ trợ khác nhau.

## 5. Đệ quy và bộ nhớ ngăn xếp

Mỗi lời gọi hàm đang hoạt động có thể cần lưu tham số, biến cục bộ, địa chỉ quay về và trạng thái thực thi. Các thông tin này được giữ trong khung lời gọi (stack frame). Vì vậy, không gian của thuật toán đệ quy phải tính cả độ sâu lời gọi, ngay cả khi mỗi lời gọi chỉ chứa vài biến.

Nếu mỗi khung có kích thước \(O(1)\) và độ sâu tối đa là \(d(n)\), không gian ngăn xếp là \(O(d(n))\). Một số trường hợp thường gặp:

| Dạng đệ quy | Độ sâu tối đa | Không gian ngăn xếp |
|---|---:|---:|
| Đệ quy giảm \(n\) đi 1 | \(O(n)\) | \(O(n)\) |
| Đệ quy chia đôi kích thước | \(O(\log n)\) | \(O(\log n)\) |
| Đệ quy có nhánh nhưng xử lý tuần tự từng nhánh | Phụ thuộc đường đi sâu nhất | Theo số lời gọi đồng thời, không phải tổng số lời gọi |

Điểm cuối của bảng rất quan trọng. Một cây đệ quy có thể tạo ra tổng cộng \(O(n)\) lời gọi nhưng không giữ tất cả chúng trên ngăn xếp cùng lúc. Nếu mỗi nhánh được xử lý xong rồi mới xử lý nhánh kế tiếp, bộ nhớ ngăn xếp thường phụ thuộc độ sâu lớn nhất. Nếu các nhánh được chạy song song hoặc kết quả trung gian của mọi nhánh đều được giữ lại, bộ nhớ có thể lớn hơn.

### Ví dụ: sắp xếp trộn

Sắp xếp trộn chia mảng thành hai nửa, sắp xếp từng nửa rồi trộn kết quả. Với cách cài đặt dùng một mảng tạm để trộn:

- Mảng đầu vào: \(\Theta(n)\).
- Mảng tạm dùng khi trộn: \(\Theta(n)\).
- Ngăn xếp đệ quy: \(O(\log n)\), vì mỗi lần kích thước bài toán giảm một nửa.

Không gian phụ trợ là \(\Theta(n+\log n)=\Theta(n)\). Không nên chỉ nhìn độ sâu đệ quy rồi kết luận toàn bộ thuật toán cần \(O(\log n)\): mảng tạm mới là phần chiếm nhiều bộ nhớ hơn.

### Ví dụ: sắp xếp nhanh

Sắp xếp nhanh có thể phân hoạch mảng ngay trên vùng đầu vào. Phần phân hoạch thường chỉ cần \(O(1)\) biến tạm, nhưng các lời gọi đệ quy vẫn dùng ngăn xếp:

- Với cách chọn chốt và dữ liệu thuận lợi, độ sâu thường có bậc \(O(\log n)\).
- Trong trường hợp xấu, phân hoạch rất mất cân bằng có thể làm độ sâu thành \(O(n)\).

Do đó, cách cài đặt đệ quy thông thường có không gian ngăn xếp kỳ vọng \(O(\log n)\) với giả thiết chọn chốt ngẫu nhiên phù hợp, nhưng cận xấu nhất có thể là \(O(n)\). Một số cài đặt giảm độ sâu bằng cách luôn đệ quy vào phân đoạn nhỏ hơn và lặp trên phân đoạn lớn hơn; kỹ thuật này giúp giới hạn ngăn xếp ở \(O(\log n)\), dù thời gian chạy xấu nhất vẫn cần được phân tích riêng.

## 6. Không gian của cấu trúc dữ liệu thường gặp

| Cấu trúc phụ trợ | Kích thước điển hình | Lưu ý |
|---|---:|---|
| Một số cố định biến và biến đếm | \(O(1)\) | Không tăng theo kích thước đầu vào |
| Mảng hoặc danh sách \(n\) phần tử | \(O(n)\) | Cần phân biệt dung lượng đã cấp phát và số phần tử đang dùng |
| Ma trận \(n \times n\) | \(O(n^2)\) | Có thể quá lớn khi \(n\) tăng |
| Bảng băm chứa \(k\) khóa | \(O(k)\) | Còn có dung lượng dự phòng và chi phí quản lý |
| Ngăn xếp hoặc hàng đợi tối đa \(n\) phần tử | \(O(n)\) | Kích thước thực tế phụ thuộc số phần tử đồng thời |
| Cây có \(n\) nút | \(O(n)\) | Bao gồm nút và liên kết; độ sâu còn ảnh hưởng ngăn xếp khi duyệt đệ quy |

### Đồ thị: danh sách kề và ma trận kề

Với đồ thị có \(V\) đỉnh và \(E\) cạnh:

- Danh sách kề lưu các đỉnh và các liên kết cạnh, cần \(O(V+E)\) bộ nhớ.
- Ma trận kề cần \(O(V^2)\) ô, kể cả khi đồ thị thưa và có ít cạnh.
- Tìm kiếm theo chiều rộng (BFS) thường cần mảng đánh dấu và hàng đợi có tối đa \(O(V)\) phần tử. Nếu đồ thị đã được cấp phát sẵn, phần phụ trợ của BFS là \(O(V)\).
- Tìm kiếm theo chiều sâu (DFS) cần mảng đánh dấu và trạng thái duyệt. Cài đặt đệ quy có thể cần ngăn xếp \(O(V)\) trong trường hợp sâu nhất; cài đặt lặp cũng có thể cần một ngăn xếp \(O(V)\).

Khi báo cáo BFS trên danh sách kề, nên ghi rõ: đầu vào chiếm \(O(V+E)\), bộ nhớ phụ trợ là \(O(V)\), và nếu lưu thứ tự duyệt thành một danh sách kết quả riêng thì đầu ra có thể chiếm \(O(V)\). Cách ghi này giúp người đọc hiểu chính xác phần nào đang được tính.

## 7. Đầu ra lớn và cách xử lý theo luồng

Một số bài toán có đầu ra lớn hơn nhiều so với lượng trạng thái cần để tính kết quả. Ví dụ, liệt kê mọi cặp có thứ tự từ \(n\) phần tử có thể tạo ra \(\Theta(n^2)\) kết quả. Nếu phải giữ toàn bộ danh sách cặp trong bộ nhớ, riêng đầu ra đã cần \(\Theta(n^2)\) ô.

Nếu đặc tả cho phép phát từng cặp đến tệp hoặc luồng đầu ra, thuật toán có thể tạo và ghi từng cặp rồi bỏ qua, chỉ giữ vài chỉ số vòng lặp. Khi đó, không gian phụ trợ có thể là \(O(1)\), dù tổng lượng dữ liệu được xuất vẫn là \(\Theta(n^2)\).

Sự khác biệt nằm ở yêu cầu của giao diện:

- **Vật chất hóa kết quả:** toàn bộ kết quả phải cùng tồn tại trong một cấu trúc có thể truy cập lại; cần tính bộ nhớ đầu ra.
- **Phát kết quả theo luồng:** mỗi phần tử được chuyển cho bên nhận khi sẵn sàng; thuật toán có thể chỉ cần giữ trạng thái nhỏ.
- **Trả về bộ sinh hoặc iterator:** trạng thái nội bộ có thể nhỏ, nhưng nếu bên gọi chuyển iterator thành danh sách thì bộ nhớ của danh sách thuộc về bên gọi.

Không gian đầu ra là một phần của đặc tả bài toán. Không thể tuyên bố thuật toán dùng \(O(1)\) bộ nhớ cho một yêu cầu phải giữ \(n^2\) kết quả trong RAM bằng cách bỏ qua vùng lưu kết quả. Ngược lại, nếu đầu ra được ghi ra thiết bị ngoài theo luồng, cần mô tả rõ phạm vi đo là bộ nhớ trong của thuật toán.

## 8. Bộ nhớ động và phân tích khấu hao

Mảng động thường có dung lượng lớn hơn số phần tử hiện có để hỗ trợ thêm phần tử nhanh. Khi dung lượng đầy, cấu trúc có thể cấp phát vùng lớn hơn và sao chép các phần tử cũ.

Giả sử mảng động tăng dung lượng theo một hệ số cố định lớn hơn 1, chẳng hạn nhân đôi. Với \(n\) phần tử đang lưu:

- Số phần tử có ý nghĩa là \(n\).
- Dung lượng đã cấp phát vẫn có bậc \(O(n)\).
- Khi thay vùng cũ bằng vùng mới, trong thời gian sao chép có thể tồn tại đồng thời cả hai vùng. Tổng bộ nhớ đỉnh vẫn là \(O(n)\), dù hệ số hằng số tăng.

Phân tích khấu hao thường được dùng để chứng minh chi phí thời gian trung bình trên mỗi thao tác thêm phần tử là \(O(1)\) trong một chuỗi thao tác. Kết quả về thời gian khấu hao không có nghĩa cấu trúc chỉ dùng \(O(1)\) bộ nhớ: khi chứa \(n\) phần tử, nó vẫn cần \(O(n)\) bộ nhớ. Hai câu hỏi cần được trả lời riêng:

1. Một chuỗi thao tác tốn bao nhiêu thời gian tổng cộng?
2. Tại một thời điểm, cấu trúc giữ tối đa bao nhiêu dữ liệu và dung lượng?

Ngoài ra, một số ngôn ngữ có bộ thu gom rác hoặc bộ cấp phát giữ lại vùng nhớ đã giải phóng để tái sử dụng. Bộ nhớ mà tiến trình đang giữ từ hệ điều hành có thể không giảm ngay sau khi đối tượng hết được tham chiếu. Phân tích thuật toán thường đếm vùng dữ liệu còn sống theo mô hình trừu tượng; đo mức dùng RAM của tiến trình có thể phản ánh thêm hành vi của runtime và bộ cấp phát.

## 9. Không gian trong thuật toán xác suất

Với thuật toán ngẫu nhiên, lượng bộ nhớ có thể phụ thuộc vào kết quả của các lựa chọn ngẫu nhiên. Khi đó, cần nói rõ đang xét:

- **Không gian xấu nhất:** mức bộ nhớ lớn nhất có thể xảy ra.
- **Không gian kỳ vọng:** giá trị trung bình theo phân phối ngẫu nhiên đã nêu.
- **Cận với xác suất cao:** một cận mà thuật toán thỏa mãn với xác suất rất gần 1, theo tham số và giả thiết cụ thể.

Ví dụ, sắp xếp nhanh chọn chốt ngẫu nhiên có độ sâu ngăn xếp kỳ vọng \(O(\log n)\), trong khi một chuỗi phân hoạch cực kỳ mất cân bằng vẫn có thể dẫn đến độ sâu \(O(n)\). Nếu chỉ ghi “bộ nhớ \(O(\log n)\)” mà không nói đó là kỳ vọng dưới giả thiết nào, báo cáo đã bỏ mất trường hợp xấu nhất.

Một ví dụ khác là thuật toán lấy mẫu ngẫu nhiên \(k\) phần tử từ luồng dữ liệu dài \(n\). Nếu chỉ cần giữ mẫu, nó có thể dùng \(O(k)\) bộ nhớ dù luồng có \(n\) phần tử. Nếu yêu cầu giữ thêm toàn bộ dữ liệu đã đọc, bộ nhớ sẽ khác. Phân tích phải bám vào trạng thái thực sự cần duy trì.

## 10. Không gian trong thuật toán song song

Khi một thuật toán chạy song song, cần phân biệt:

- **Không gian tổng:** tổng bộ nhớ của các tác vụ, luồng hoặc bộ xử lý đang hoạt động.
- **Không gian trên mỗi bộ xử lý:** lượng bộ nhớ mà một bộ xử lý hoặc worker sử dụng.
- **Bộ nhớ cực đại đồng thời:** tổng lượng trạng thái còn sống tại thời điểm hệ thống dùng nhiều bộ nhớ nhất.

Chia một bài toán thành nhiều tác vụ có thể tăng bộ nhớ vì mỗi tác vụ cần trạng thái riêng, hàng đợi công việc hoặc vùng lưu kết quả trung gian. Chẳng hạn, một phép tính đệ quy song song tạo trước nhiều tác vụ con có thể giữ đồng thời nhiều khung trạng thái và kết quả chưa được ghép. Phiên bản tuần tự xử lý từng nhánh xong mới chuyển sang nhánh kế tiếp có thể dùng ít bộ nhớ đỉnh hơn.

Vì vậy, tăng số worker không đảm bảo giảm tổng bộ nhớ. Khi phân tích một thuật toán song song, hãy xác định số tác vụ có thể đang hoạt động cùng lúc, dữ liệu nào được chia sẻ, dữ liệu nào bị sao chép và kết quả trung gian được giữ đến khi nào. Nếu nhiều worker cùng đọc một vùng dữ liệu bất biến, không nhất thiết phải tính vùng đó nhiều lần; nếu mỗi worker tạo bản sao riêng, phải tính từng bản sao.

## 11. Không gian bộ nhớ và chi phí vào/ra

Trong hệ thống xử lý dữ liệu lớn, toàn bộ dữ liệu có thể không vừa RAM. Khi đó, phân tích cần tách:

- **Bộ nhớ trong:** RAM hoặc vùng làm việc mà thuật toán truy cập trực tiếp.
- **Bộ nhớ ngoài:** tệp, đĩa hoặc hệ thống lưu trữ dùng để giữ dữ liệu vượt quá RAM.
- **Bộ đệm:** các khối dữ liệu được giữ tạm trong RAM để giảm số lần đọc/ghi thiết bị ngoài.

Phân tích I/O thường dùng \(M\) để chỉ dung lượng bộ nhớ trong và \(B\) để chỉ số phần tử hoặc byte trong một khối truyền. Một thuật toán có thể dùng \(O(M)\) RAM nhưng xử lý tổng dữ liệu lớn hơn nhiều bằng cách đọc và ghi từng khối. Số lần truyền khối là một đại lượng chi phí khác với số ô RAM đang dùng.

Ví dụ, một thuật toán lọc dữ liệu theo luồng có thể đọc một khối vào bộ đệm, kiểm tra từng bản ghi rồi ghi bản ghi phù hợp ra tệp. Nó không cần nạp toàn bộ tệp vào RAM. Nếu thay bằng cách đọc toàn bộ tệp thành một mảng, yêu cầu bộ nhớ trong sẽ tăng theo kích thước dữ liệu.

Khi so sánh hai giải pháp cho dữ liệu lớn, hãy báo cáo riêng không gian RAM, dung lượng lưu trữ ngoài nếu có và chi phí I/O. Một giải pháp tiết kiệm RAM nhưng phải đọc/ghi quá nhiều lần vẫn có thể chậm; một giải pháp dùng thêm bộ đệm có thể giảm số lần I/O và cải thiện thời gian.

## 12. Đo không gian trong thực nghiệm

Phân tích tiệm cận cho biết xu hướng khi đầu vào tăng. Đo thực nghiệm giúp kiểm tra hành vi của một chương trình cụ thể trên runtime, máy và bộ dữ liệu cụ thể. Hai cách tiếp cận bổ sung cho nhau.

Một quy trình đo có thể thực hiện như sau:

1. **Chọn đại lượng cần đo.** Phân biệt bộ nhớ heap đang dùng, bộ nhớ cực đại của tiến trình, vùng cấp phát theo đối tượng và dung lượng dữ liệu đầu vào/đầu ra.
2. **Tạo bộ dữ liệu có kích thước tăng dần.** Giữ kiểu phân phối và cấu trúc dữ liệu nhất quán khi so sánh.
3. **Đo mốc nền.** Ghi nhận mức bộ nhớ của tiến trình trước khi chạy thuật toán để nhận biết phần chi phí của runtime và môi trường.
4. **Đo đỉnh trong lúc chạy.** Công cụ đo nên ghi nhận bộ nhớ cực đại, vì giá trị cuối chương trình có thể thấp hơn đỉnh khi vùng tạm đã được giải phóng.
5. **Lặp lại và kiểm soát điều kiện.** Dùng cùng phiên bản chương trình, cùng cấu hình và dữ liệu tương đương; tránh để tác vụ khác làm sai lệch số đo.
6. **Đối chiếu với dự đoán.** Nếu dự đoán \(O(n)\), hãy quan sát bộ nhớ tăng gần tuyến tính khi \(n\) tăng. Nếu dự đoán \(O(n^2)\), mức tăng thường nhanh hơn đáng kể.

Ví dụ, có thể đo mức dùng bộ nhớ đỉnh của một chương trình Python bằng công cụ theo dõi cấp phát của runtime hoặc công cụ theo dõi bộ nhớ tiến trình của hệ điều hành. Các công cụ này có phạm vi quan sát khác nhau: bộ theo dõi cấp phát của runtime có thể không bao gồm mọi vùng native; số liệu RSS của tiến trình lại có thể bao gồm thư viện, bộ cấp phát và vùng nhớ được giữ để tái sử dụng. Khi công bố kết quả, hãy nêu công cụ, đơn vị, cách đo và phạm vi bộ nhớ.

Không nên suy ra độ phức tạp chỉ từ một lần chạy hoặc một kích thước đầu vào. Hãy kết hợp nhiều kích thước, kiểm tra dạng tăng trưởng và giải thích sai khác giữa mô hình lý thuyết với số đo thực tế.

## 13. Quy trình phân tích một thuật toán

Khi gặp yêu cầu “phân tích độ phức tạp không gian”, có thể làm theo trình tự sau:

**Bước 1 — Nêu mô hình và kích thước.** Xác định đầu vào là gì, dùng \(n\), \(V\), \(E\), \(r\), \(c\) hay số bit nào để mô tả kích thước. Nêu giả thiết về kích thước một phần tử.

**Bước 2 — Chọn quy ước.** Cho biết đang tính không gian phụ trợ hay tổng không gian; đầu ra có được tính vào bộ nhớ phụ trợ hay không; đầu vào có được sửa đổi tại chỗ hay không.

**Bước 3 — Liệt kê vùng nhớ.** Ghi lại cấu trúc dữ liệu, biến tạm, bộ đệm, khung đệ quy và kết quả trung gian.

**Bước 4 — Tính kích thước từng vùng.** Ví dụ: mảng \(n\) phần tử là \(O(n)\), ma trận \(n \times n\) là \(O(n^2)\), ngăn xếp sâu \(d\) là \(O(d)\).

**Bước 5 — Xét tính đồng thời.** Cộng các vùng sống cùng lúc; với các vùng được giải phóng hoặc dùng chung, tránh cộng trùng. Với xử lý song song, xét số tác vụ đồng thời.

**Bước 6 — Tách kết quả.** Trình bày riêng đầu vào, đầu ra và phụ trợ. Sau đó mới đưa ra tổng nếu bài toán cần.

**Bước 7 — Xét trường hợp và giả thiết.** Nếu kích thước phụ thuộc nhánh thực thi hoặc lựa chọn ngẫu nhiên, phân biệt cận xấu nhất, trung bình, kỳ vọng hoặc cận xác suất cao.

**Bước 8 — Kiểm tra bằng trực giác và đo đạc.** Thử các kích thước nhỏ, tìm cấu trúc nào chiếm nhiều bộ nhớ nhất và đối chiếu với số đo đỉnh khi có thể.

Một kết luận tốt không chỉ ghi “\(O(n)\)”. Nó giải thích vùng nhớ nào tăng theo \(n\), vì sao vùng đó tồn tại và quy ước nào được sử dụng.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách phân tích đúng |
|---|---|
| Có hai vòng lặp lồng nhau nên không gian là \(O(n^2)\) | Số vòng lặp thường ảnh hưởng thời gian. Nếu chỉ dùng vài biến và không lưu ma trận kết quả, không gian có thể là \(O(1)\). |
| Thuật toán đệ quy chỉ dùng các biến cục bộ nên không gian là \(O(1)\) | Phải tính tất cả khung lời gọi đang hoạt động và độ sâu tối đa. |
| Đầu ra không phải bộ nhớ của thuật toán | Nếu thuật toán phải tạo và giữ kết quả trong RAM, đầu ra vẫn tiêu thụ bộ nhớ; chỉ có thể tách nó thành một hạng mục riêng. |
| Tổng số byte từng cấp phát bằng bộ nhớ đỉnh | Bộ nhớ đỉnh phụ thuộc lượng dữ liệu còn sống đồng thời; vùng đã giải phóng không nhất thiết còn được tính là dữ liệu sống. |
| Một thuật toán tại chỗ tuyệt đối không dùng thêm bộ nhớ | Nó có thể dùng biến tạm hoặc ngăn xếp; cần nêu định nghĩa tại chỗ đang áp dụng. |
| Mảng động có dung lượng lớn hơn kích thước logic nên độ phức tạp khác bậc | Với hệ số tăng dung lượng cố định, dung lượng vẫn có bậc tuyến tính theo số phần tử. |
| Đo RSS chính là đo không gian phụ trợ lý thuyết | RSS còn phản ánh runtime, thư viện, bộ cấp phát và môi trường; cần xác định phạm vi đo. |
| \(O(n)\) luôn có nghĩa thuật toán thực sự cần \(\Theta(n)\) | \(O(n)\) chỉ là cận trên. Cần chứng minh cận dưới để kết luận \(\Theta(n)\). |

## 15. Ví dụ phân tích tổng hợp

Xét thuật toán duyệt danh sách kề để tìm tất cả đỉnh có thể đi tới từ đỉnh bắt đầu. Thuật toán dùng:

- Một mảng đánh dấu **da_tham** gồm \(V\) giá trị Boolean.
- Một hàng đợi chứa các đỉnh đang chờ xử lý, tối đa \(V\) đỉnh.
- Một danh sách **ket_qua** ghi thứ tự các đỉnh đã thăm.
- Đồ thị đầu vào biểu diễn bằng danh sách kề, chứa \(V\) đỉnh và \(E\) cạnh.

Phân loại bộ nhớ:

| Vùng nhớ | Kích thước | Phân loại |
|---|---:|---|
| Danh sách kề | \(O(V+E)\) | Đầu vào |
| Mảng **da_tham** | \(O(V)\) | Phụ trợ |
| Hàng đợi | \(O(V)\) | Phụ trợ |
| Danh sách **ket_qua** | \(O(V)\) | Đầu ra, nếu được trả về riêng |

Không gian phụ trợ là \(O(V+V)=O(V)\). Đầu ra có cận trên \(O(V)\). Nếu tính cả đồ thị đầu vào, tổng không gian có bậc \(O(V+E)\). Nếu danh sách kết quả được dùng luôn làm cấu trúc lưu các đỉnh đã thăm, không được cộng hai vùng đó như thể chúng độc lập; khi ấy cần mô tả cấu trúc dùng chung và cập nhật cách kiểm kê.

Ví dụ này cho thấy cùng một thuật toán có thể được mô tả bằng ba con số khác nhau mà không mâu thuẫn: đầu vào \(O(V+E)\), phụ trợ \(O(V)\), đầu ra \(O(V)\). Mỗi con số trả lời một câu hỏi khác nhau.

## 16. Bài tập tự kiểm tra

### Bài 1

Một thuật toán nhận mảng \(n\) phần tử, duyệt một lần và chỉ giữ biến đếm số phần tử dương. Nó trả về một số nguyên. Hãy nêu không gian đầu vào, đầu ra và phụ trợ theo mô hình từ máy.

**Đáp án:** Đầu vào \(\Theta(n)\), đầu ra \(O(1)\), phụ trợ \(\Theta(1)\). Nếu tính cả đầu vào, tổng có bậc \(\Theta(n)\).

### Bài 2

Một thuật toán tạo ma trận mới kích thước \(n \times n\), sau đó ghi từng ô bằng cách tính từ dữ liệu đầu vào. Không kể đầu vào, riêng ma trận kết quả cần bao nhiêu không gian?

**Đáp án:** \(\Theta(n^2)\) ô. Nếu ma trận là kết quả được trả về, đây là không gian đầu ra; nếu đề bài xếp mọi vùng mới tạo vào không gian phụ trợ, cần ghi rõ quy ước đó.

### Bài 3

Một hàm đệ quy gọi chính nó với \(n-1\) cho đến khi \(n=0\). Mỗi lời gọi chỉ giữ một số cố định biến cục bộ. Ngăn xếp có bậc không gian nào?

**Đáp án:** Có tối đa \(O(n)\) lời gọi đang hoạt động, mỗi khung \(O(1)\), nên ngăn xếp cần \(O(n)\) không gian.

### Bài 4

Một chương trình đọc tệp có \(n\) bản ghi, kiểm tra từng bản ghi rồi ghi ngay các bản ghi đạt điều kiện sang tệp khác. Nó không giữ các bản ghi đã xử lý. Nếu bộ đệm có kích thước cố định, bộ nhớ trong phụ trợ tăng theo \(n\) hay không?

**Đáp án:** Không. Bộ nhớ phụ trợ là \(O(1)\) theo \(n\), giả sử số lượng và kích thước bộ đệm cố định. Dung lượng tệp đầu vào và đầu ra thuộc bộ nhớ ngoài, còn số lần đọc/ghi cần được phân tích bằng chi phí I/O.

## 17. Kết luận cần nhớ

Khi phân tích bộ nhớ, trước tiên hãy xác định rõ dữ liệu đầu vào, kết quả đầu ra và trạng thái bổ sung mà thuật toán tạo ra. Không gian phụ trợ thường tính các biến tạm, cấu trúc dữ liệu làm việc, bộ đệm và ngăn xếp đệ quy; đầu vào và đầu ra được báo riêng theo quy ước đã chọn.

Độ phức tạp không gian phụ thuộc vào lượng dữ liệu còn sống đồng thời, không chỉ số lần cấp phát hay số vòng lặp. Với đệ quy, phải xét độ sâu; với thuật toán ngẫu nhiên, phải nêu loại cận; với xử lý song song, phải xét trạng thái của các tác vụ đồng thời; với dữ liệu ngoài RAM, phải tách bộ nhớ trong và chi phí I/O. Khi kết hợp lập luận tiệm cận với đo đỉnh bộ nhớ, ta có thể đánh giá liệu một thuật toán có tiếp tục hoạt động tốt khi quy mô đầu vào tăng hay không.
