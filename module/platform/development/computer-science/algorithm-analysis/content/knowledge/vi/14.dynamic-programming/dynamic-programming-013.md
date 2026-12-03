# Chi phí biểu diễn và sao chép giá trị trong mỗi ô

Khi phân tích quy hoạch động, ta thường đếm số trạng thái hoặc số ô trong bảng rồi nhân với số phép chuyển tiếp của mỗi ô. Cách tính này chỉ đầy đủ khi việc lưu, đọc và sao chép giá trị trong mỗi ô có chi phí hằng số theo mô hình đang dùng. Trong nhiều bài toán, một ô có thể chứa số nguyên rất lớn, chuỗi, danh sách, tập hợp hoặc cả một lời giải trung gian. Khi đó, chi phí của một ô phụ thuộc vào kích thước dữ liệu mà nó lưu.

Một thuật toán có thể tính đúng `O(nW)` trạng thái nhưng tốn nhiều hơn `O(nW)` thời gian nếu mỗi trạng thái sao chép một danh sách dài. Tương tự, bảng có `O(nW)` ô chưa chắc chỉ dùng `O(nW)` bộ nhớ nếu mỗi ô giữ một bản sao của một đối tượng có kích thước tăng theo đầu vào. Muốn phân tích chính xác, cần tách số trạng thái, số chuyển tiếp, chi phí tính toán và chi phí biểu diễn hoặc sao chép giá trị.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Bài học này tập trung vào cách kích thước giá trị trong từng ô DP ảnh hưởng đến thời gian và bộ nhớ, cách phân biệt tham chiếu với bản sao và cách dùng con trỏ truy vết hoặc cấu trúc chia sẻ để tránh sao chép dữ liệu không cần thiết.

## 1. Mô hình chi phí cho một ô DP

Giả sử thuật toán có tập trạng thái `S`. Với mỗi trạng thái `s`, thuật toán:

- đọc các giá trị của những trạng thái phụ thuộc;
- thực hiện phép tính để tạo kết quả mới;
- biểu diễn kết quả và lưu vào ô tương ứng;
- có thể sao chép một phần hoặc toàn bộ dữ liệu từ trạng thái trước.

Gọi `c_compute(s)` là chi phí tính toán số học hoặc logic, `c_read(s)` là chi phí đọc dữ liệu phụ thuộc, `c_repr(s)` là chi phí tạo biểu diễn kết quả và `c_copy(s)` là chi phí sao chép dữ liệu. Tổng thời gian có thể mô hình hóa:

\[
T = \sum_{s\in S}\left(c_{compute}(s)+c_{read}(s)+c_{repr}(s)+c_{copy}(s)\right)
\]

Nếu các trạng thái có số chuyển tiếp khác nhau, có thể tách riêng chi phí duyệt chuyển tiếp. Gọi `E` là tổng số chuyển tiếp được xét, và `c_edge(e)` là chi phí xử lý một chuyển tiếp `e`, ta có mô hình tổng quát:

\[
T = \sum_{s\in S} c_{state}(s) + \sum_{e\in E} c_{edge}(e)
\]

Trong mô hình RAM đơn giản, một phép gán hoặc đọc một tham chiếu thường được xem là `O(1)`. Nhưng tạo bản sao của một danh sách có `k` phần tử thường cần `O(k)` thao tác; cộng hai số nguyên có `b` bit cần thời gian phụ thuộc `b`; sao chép một chuỗi dài `L` ký tự cần thời gian tỷ lệ với `L`.

Vì vậy, phát biểu “mỗi ô DP tốn `O(1)`” chỉ đúng khi kích thước dữ liệu mỗi ô bị chặn bởi một hằng số hoặc mô hình chủ động coi thao tác đó là đơn vị. Nếu kích thước giá trị tăng theo `n`, phải đưa kích thước đó vào phân tích.

## 2. Gán tham chiếu không giống sao chép đối tượng

Trong nhiều ngôn ngữ, biến có thể lưu trực tiếp giá trị nhỏ hoặc lưu tham chiếu đến một đối tượng. Hai thao tác sau có ý nghĩa và chi phí khác nhau:

```python
current = previous       # gán tham chiếu đến cùng đối tượng
copied = previous.copy() # tạo danh sách mới và sao chép các phần tử
```

Với danh sách Python có `k` phần tử, phép gán `current = previous` chỉ gán một tham chiếu, thường có chi phí `O(1)`. `previous.copy()` tạo một danh sách mới và sao chép `k` tham chiếu, nên có chi phí `O(k)` và dùng thêm `O(k)` bộ nhớ cho danh sách mới.

Đây là sao chép nông (shallow copy): các phần tử bên trong nếu là đối tượng có thể thay đổi thì bản sao và danh sách gốc vẫn tham chiếu đến cùng các đối tượng đó. Sao chép sâu (deep copy) còn duyệt và sao chép các đối tượng lồng nhau; chi phí phụ thuộc tổng kích thước đồ thị đối tượng được sao chép và có thể lớn hơn nhiều so với `O(k)`.

Trong phân tích DP, cần hỏi chính xác mỗi ô lưu gì:

- Một số nguyên hoặc boolean có kích thước cố định trong mô hình RAM?
- Một tham chiếu đến đối tượng được chia sẻ?
- Một danh sách hoặc chuỗi mới được tạo cho từng trạng thái?
- Một cấu trúc lồng nhau cần sao chép sâu?
- Một đối tượng bất biến được chia sẻ an toàn giữa nhiều trạng thái?

Chỉ đếm số phép gán trong mã nguồn có thể bỏ qua phần lớn công việc nếu phép gán đó kích hoạt sao chép hoặc tạo đối tượng mới.

## 3. Ví dụ: lưu cả chuỗi con trong mỗi ô LCS

Bài toán dãy con chung dài nhất (Longest Common Subsequence, LCS) nhận hai chuỗi `A` và `B`, có độ dài lần lượt là `n` và `m`. Ta muốn tìm dãy con dài nhất xuất hiện theo đúng thứ tự trong cả hai chuỗi.

Một cách định nghĩa DP là:

\[
dp[i][j] = \text{độ dài LCS của } A[0:i] \text{ và } B[0:j]
\]

Trạng thái độ dài có truy hồi:

\[
dp[i][j]=\begin{cases}
dp[i-1][j-1]+1 & \text{nếu } A[i-1]=B[j-1]\\
\max(dp[i-1][j],dp[i][j-1]) & \text{nếu khác nhau}
\end{cases}
\]

Mỗi ô chỉ lưu một số nguyên độ dài. Có `(n+1)(m+1)` ô, mỗi ô thực hiện số phép so sánh và phép lấy max hằng số. Vì vậy, thời gian là `O(nm)` và bộ nhớ bảng là `O(nm)` từ máy.

### Cách lưu toàn bộ chuỗi trong từng ô

Một cách viết trực quan nhưng tốn kém là lưu chính chuỗi LCS tại mỗi ô:

```python
def lcs_strings(A, B):
    n, m = len(A), len(B)
    dp = [[""] * (m + 1) for _ in range(n + 1)]

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            if A[i - 1] == B[j - 1]:
                dp[i][j] = dp[i - 1][j - 1] + A[i - 1]
            else:
                dp[i][j] = max(dp[i - 1][j], dp[i][j - 1], key=len)

    return dp[n][m]
```

Phép nối chuỗi tạo chuỗi mới. Phép chọn `max` trả về một chuỗi đã có; trong Python, phép gán đó thường chỉ sao chép tham chiếu. Tuy nhiên, ở các ô có ký tự trùng, biểu thức `dp[i-1][j-1] + A[i-1]` phải tạo chuỗi mới có độ dài có thể lên đến `O(min(n,m))`.

Có `O(nm)` ô, mỗi lần tạo chuỗi mới có thể tốn `O(min(n,m))` thời gian và bộ nhớ cho đối tượng mới. Một cận trên đơn giản cho thời gian là `O(nm·min(n,m))`; tổng dung lượng các chuỗi được giữ trong bảng cũng có thể lên đến `O(nm·min(n,m))` ký tự. Kết quả này lớn hơn đáng kể so với bảng chỉ lưu độ dài.

Ví dụ minh họa một nguyên tắc chung: nếu mỗi ô lưu một kết quả có thể dài theo kích thước đầu vào, chi phí tạo và giữ kết quả có thể chi phối toàn bộ DP.

## 4. Lưu giá trị nhỏ và truy vết lời giải sau

Thay vì lưu cả chuỗi LCS trong mỗi ô, ta chỉ lưu độ dài và thông tin hướng truy vết. Sau khi điền bảng, ta lần ngược từ ô `(n,m)` để dựng lại một dãy con chung.

```python
def lcs(A, B):
    n, m = len(A), len(B)
    dp = [[0] * (m + 1) for _ in range(n + 1)]

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            if A[i - 1] == B[j - 1]:
                dp[i][j] = dp[i - 1][j - 1] + 1
            else:
                dp[i][j] = max(dp[i - 1][j], dp[i][j - 1])

    i, j = n, m
    result = []
    while i > 0 and j > 0:
        if A[i - 1] == B[j - 1]:
            result.append(A[i - 1])
            i -= 1
            j -= 1
        elif dp[i - 1][j] >= dp[i][j - 1]:
            i -= 1
        else:
            j -= 1

    return "".join(reversed(result))
```

Mỗi ô lưu một số nguyên độ dài, nên việc cập nhật có chi phí hằng số theo mô hình RAM. Điền bảng tốn `O(nm)` thời gian và `O(nm)` bộ nhớ. Truy vết đi lùi tối đa `n+m` bước, nên tốn `O(n+m)` thời gian và `O(L)` bộ nhớ cho kết quả, với `L` là độ dài LCS.

Nếu chỉ cần độ dài LCS, có thể dùng hai hàng để giảm bộ nhớ bảng xuống `O(min(n,m))`. Nếu cần khôi phục chuỗi, có thể lưu bảng hướng hoặc dùng phương pháp chia để trị như thuật toán Hirschberg để giảm bộ nhớ phụ mà vẫn dựng được lời giải. Lựa chọn phụ thuộc việc đầu ra yêu cầu giá trị tối ưu hay cả cấu hình đạt tối ưu.

## 5. Ví dụ: lưu cả danh sách đường đi trong mỗi trạng thái

Giả sử một DP tìm đường đi tốt nhất trên đồ thị có hướng không chu trình. Một trạng thái `best[v]` lưu đường đi tốt nhất từ nguồn đến đỉnh `v` dưới dạng danh sách các đỉnh. Khi xét cạnh `u → v`, ta tạo đường đi ứng viên bằng cách nối đường đi tốt nhất đến `u` với `v`:

```python
candidate = best[u] + [v]
```

Nếu đường đi có thể dài `O(V)`, phép nối danh sách có thể sao chép `O(V)` phần tử. Nếu có `O(E)` cạnh được xét, chi phí sao chép có thể lên đến `O(EV)` trong trường hợp xấu, ngoài chi phí duyệt cạnh.

Ta có thể lưu cho mỗi đỉnh:

- giá trị tối ưu `dist[v]`;
- đỉnh trước đó `parent[v]`.

Khi xét cạnh, chỉ cập nhật giá trị và một tham chiếu/định danh đỉnh cha. Sau khi tính xong, truy vết từ đích về nguồn qua mảng `parent` để dựng đường đi. Cách này thường xử lý các cạnh trong `O(E)` thời gian nếu phép toán trên trọng số có chi phí hằng số, rồi dựng đường đi trong `O(V)` thời gian.

Lưu ý: cách dùng `parent` chỉ đúng khi bài toán có cấu trúc cho phép lưu một tiền nhiệm tối ưu cho mỗi trạng thái và các cập nhật tuân theo thứ tự hợp lệ, chẳng hạn xử lý trên DAG theo thứ tự topo. Với bài toán cần giữ nhiều phương án tối ưu hoặc có ràng buộc đường đi phức tạp, một con trỏ đơn có thể không đủ.

## 6. Giá trị số học lớn cũng có chi phí biểu diễn

Nhiều DP lưu số đếm, tổng trọng số, số cách hoặc giá trị tối ưu. Trong mô hình RAM với số nguyên vừa một từ máy, ta thường coi phép cộng, so sánh và lưu một số nguyên là `O(1)`. Nếu kết quả vượt kích thước từ máy và cần số nguyên độ chính xác tùy ý, chi phí phụ thuộc số bit.

Gọi `b_s` là số bit của giá trị lưu ở trạng thái `s`. Bộ nhớ để lưu các giá trị số nguyên có thể tỷ lệ với:

\[
M_{values}=\Theta\left(\sum_{s\in S} b_s\right)
\]

Nếu mỗi trạng thái lưu số có tối đa `B` bit, cận trên đơn giản là `O(|S|B)` bit. Phép cộng hai số có tối đa `B` bit thường cần `O(B)` thao tác bit; so sánh cũng có cận `O(B)` trong trường hợp xấu nhất.

Ví dụ, DP đếm số đường đi trong DAG có thể tạo ra số lượng đường đi rất lớn dù số đỉnh và cạnh không quá lớn. Nếu mỗi ô lưu một số nguyên lớn, thời gian cộng và bộ nhớ lưu kết quả không còn được mô tả đầy đủ chỉ bằng số trạng thái và số cạnh chuyển tiếp.

Khi báo cáo độ phức tạp, hãy nói rõ đang dùng mô hình từ máy hay mô hình bit. Hai kết quả có thể khác nhau nhưng đều đúng trong giả định tương ứng.

## 7. Chi phí sao chép chuỗi, mảng và cấu trúc lồng nhau

Một số thao tác thường gặp có chi phí phụ thuộc kích thước dữ liệu:

| Thao tác | Chi phí điển hình | Điều cần lưu ý |
|---|---:|---|
| Gán một tham chiếu | `O(1)` | Không tạo bản sao nội dung |
| Sao chép danh sách có `k` phần tử | `O(k)` | Tạo danh sách mới và sao chép các tham chiếu |
| Nối hai chuỗi tổng độ dài `L` | `O(L)` | Thường tạo chuỗi mới và sao chép ký tự |
| Sao chép mảng có `k` phần tử | `O(k)` | Tùy kiểu phần tử và API |
| Sao chép sâu đồ thị đối tượng | `O(N+R)` trong mô hình duyệt | `N` là số đối tượng, `R` là số tham chiếu được duyệt; có thể cần xử lý chu trình |
| Lưu một chỉ số hoặc con trỏ cha | `O(1)` | Có thể truy vết sau, nếu trạng thái cha đủ để khôi phục lời giải |

Các mức chi phí trên là mô hình phổ biến, không phải cam kết cho mọi ngôn ngữ hoặc mọi thư viện. Cần xem hợp đồng của API và cách biểu diễn thực tế. Ví dụ, một mảng số nguyên cố định có thể sao chép bằng thao tác khối tối ưu; thời gian vẫn tỷ lệ với lượng dữ liệu nhưng hằng số có thể nhỏ.

## 8. Chia sẻ cấu trúc thay vì sao chép toàn bộ

Khi nhiều trạng thái cùng dùng chung một phần kết quả, có thể biểu diễn dữ liệu theo cách chia sẻ để tránh sao chép toàn bộ nội dung.

### Dùng chỉ số hoặc con trỏ cha

Thay vì lưu cả đường đi trong mỗi trạng thái, lưu `parent[state]` hoặc chỉ số của lựa chọn trước đó. Mỗi cập nhật chỉ ghi một giá trị có kích thước cố định. Sau khi tìm được trạng thái đích, lần theo chuỗi cha để dựng kết quả.

### Dùng cấu trúc bất biến được chia sẻ

Nếu dữ liệu không bị sửa tại chỗ, nhiều trạng thái có thể cùng tham chiếu đến một phần cấu trúc. Ví dụ, một nút mới của danh sách liên kết bất biến có thể trỏ đến phần đuôi đã tồn tại, thay vì sao chép toàn bộ đuôi. Cách biểu diễn này thường được gọi là structural sharing hoặc persistent data structure.

### Dùng biểu diễn bitset

Với DP tập hợp, có thể lưu tập trạng thái bằng bitset. Phép hợp hoặc dịch bit có thể xử lý nhiều trạng thái trong một thao tác từ máy, nhưng chi phí thực tế phụ thuộc số từ máy mà bitset chiếm. Nếu miền trạng thái có `W` bit, một phép toán bitset thường cần `O(W / word_size)` thao tác từ máy, không phải `O(1)` khi `W` tăng.

Những kỹ thuật này giảm chi phí sao chép hoặc số đối tượng, nhưng có thể làm việc truy cập hoặc truy vết phức tạp hơn. Cần phân tích cả chi phí cập nhật, truy xuất và giải phóng bộ nhớ.

## 9. Mô hình thời gian và bộ nhớ khi giá trị mỗi ô dài theo n

Giả sử có `S(n)` trạng thái và mỗi trạng thái lưu một giá trị có kích thước tối đa `L(n)`. Nếu mỗi trạng thái cần tạo hoặc sao chép toàn bộ giá trị, cận tổng quát cho phần chi phí đó là:

\[
T_{copy}(n)=O(S(n)L(n))
\]

Nếu tất cả giá trị được giữ đồng thời, bộ nhớ có thể là:

\[
M(n)=O(S(n)L(n))
\]

Đây là cận đơn giản khi mỗi trạng thái có tối đa một bản sao dài `L(n)`. Nếu giá trị của từng trạng thái có độ dài khác nhau `L_s`, có thể dùng tổng:

\[
M(n)=\Theta\left(\sum_{s\in S}L_s\right)
\]

và tổng số phần tử hoặc bit thực sự được sao chép để ước lượng thời gian.

Ví dụ, bảng DP có `n²` ô, mỗi ô lưu một chuỗi dài tối đa `n`, có thể cần `O(n³)` ký tự. Nếu mỗi ô chỉ lưu một số nguyên hoặc chỉ số cha có kích thước hằng số theo mô hình RAM, bảng cần `O(n²)` ô nhớ. Sự khác biệt nằm ở kích thước giá trị mỗi ô, không phải số ô.

Nếu thuật toán chỉ giữ một lớp trạng thái, hoặc chia sẻ cùng một phần dữ liệu giữa các ô, bộ nhớ có thể thấp hơn tổng kích thước của mọi kết quả độc lập. Khi đó, phải mô hình hóa thời gian sống và cấu trúc chia sẻ thay vì nhân máy móc `S` với `L`.

## 10. Cách kiểm tra chi phí biểu diễn trong mã DP

Khi xem một triển khai, hãy rà soát những thao tác sau trong vòng lặp cập nhật trạng thái:

1. **Khởi tạo ô:** tạo một giá trị mới có kích thước bao nhiêu? Khởi tạo cả bảng có thực hiện thao tác trên toàn miền không?
2. **Đọc trạng thái phụ thuộc:** đọc một số nguyên cố định, tham chiếu hay cấu trúc lớn?
3. **Tạo ứng viên:** phép nối chuỗi, ghép danh sách, sao chép mảng hoặc phép toán số học có tạo đối tượng mới không?
4. **So sánh ứng viên:** so sánh hai chuỗi hoặc hai cấu trúc có thể cần duyệt nhiều phần tử.
5. **Lưu kết quả:** gán tham chiếu hay sao chép nội dung? Giá trị cũ có còn được giữ ở nơi khác không?
6. **Truy vết:** có thể lưu lựa chọn hoặc chỉ số cha thay vì lưu toàn bộ lời giải trong mỗi ô không?
7. **Thời gian sống:** các đối tượng tạm có được giải phóng sớm hay tất cả đều được giữ đến cuối thuật toán?

Sau đó, tách số trạng thái `S`, số chuyển tiếp `E`, chi phí tính toán trên mỗi chuyển tiếp và kích thước dữ liệu được tạo hoặc sao chép. Một mô hình có thể viết:

\[
T=O\left(S+E+\sum_{e\in E}L_e\right)
\]

trong đó `L_e` là lượng dữ liệu cần sao chép hoặc duyệt khi xử lý chuyển tiếp `e`, với giả định phần chi phí còn lại của mỗi trạng thái là hằng số. Nếu có số học lớn, cần cộng thêm chi phí theo độ dài bit của toán hạng.

## 11. Những lỗi thường gặp

- **Đếm số ô nhưng bỏ qua kích thước giá trị:** `O(S)` ô có thể chứa tổng cộng `O(SL)` phần tử hoặc bit.
- **Nhầm gán tham chiếu với sao chép:** hai thao tác có chi phí và ngữ nghĩa khác nhau.
- **Không tính phép nối chuỗi hoặc danh sách:** tạo giá trị mới có thể phải sao chép toàn bộ nội dung cũ.
- **Coi mọi phép toán số nguyên là hằng số:** chỉ hợp lý trong mô hình từ máy với giá trị vừa một từ.
- **Lưu cả lời giải trong mỗi ô:** có thể tạo nhiều bản sao dài; lưu giá trị tối ưu và thông tin cha thường tiết kiệm hơn.
- **Giả định shallow copy sao chép toàn bộ đối tượng lồng nhau:** sao chép nông chỉ tạo container mới và sao chép tham chiếu ở lớp ngoài.
- **Cho rằng chia sẻ cấu trúc miễn phí:** vẫn có chi phí tạo nút, giữ tham chiếu, truy cập và giải phóng.
- **Bỏ qua số bit của kết quả:** số đếm hoặc tổng tối ưu có thể lớn hơn miền số nguyên máy.

Khi phân tích quy hoạch động, hãy xác định không chỉ có bao nhiêu trạng thái mà còn mỗi trạng thái lưu dữ liệu gì và dữ liệu đó dài bao nhiêu. Nếu mỗi ô chỉ giữ một giá trị kích thước cố định hoặc một tham chiếu, mô hình đếm ô có thể phù hợp. Nếu mỗi ô tạo bản sao của chuỗi, danh sách, mảng hoặc số nguyên lớn, chi phí biểu diễn và sao chép có thể chi phối cả thời gian lẫn bộ nhớ. Lưu giá trị gọn, dùng thông tin truy vết và chia sẻ cấu trúc khi phù hợp sẽ giúp giữ chi phí gần với số trạng thái và số chuyển tiếp thực sự cần xử lý.
