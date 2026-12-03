# Chi phí sinh ngẫu nhiên và cách công bố giả định

Thuật toán ngẫu nhiên sử dụng các lựa chọn được sinh từ một nguồn ngẫu nhiên, chẳng hạn chọn pivot, lấy mẫu phần tử, xáo trộn dữ liệu hoặc tung đồng xu để quyết định nhánh xử lý. Phân tích thời gian của thuật toán vì thế cần tính cả công việc xử lý dữ liệu lẫn chi phí tạo ra các lựa chọn ngẫu nhiên. Nếu coi mỗi lần gọi bộ sinh số ngẫu nhiên là miễn phí, kết quả phân tích có thể bỏ sót một phần đáng kể của thời gian chạy.

Chi phí sinh ngẫu nhiên phụ thuộc mô hình tính toán. Trong mô hình word-RAM, có thể giả định một từ ngẫu nhiên được tạo trong thời gian hằng số; trong mô hình bit, tạo một số ngẫu nhiên có `k` bit cần sinh và xử lý `k` bit. Ngoài ra, một thuật toán thường cần số nguyên đều trong một khoảng `[0, N)`, trong khi nguồn ngẫu nhiên cơ bản thường cung cấp bit hoặc từ máy. Việc chuyển đổi này phải tránh thiên lệch và có thể cần lấy mẫu lại.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, một phân tích thuật toán ngẫu nhiên cần công bố nguồn ngẫu nhiên, phân phối, giả định độc lập, mô hình chi phí và loại bảo đảm. Bài này trình bày chi phí tạo bit và số nguyên có giới hạn, thiên lệch modulo, rejection sampling, Fisher–Yates, chọn pivot ngẫu nhiên, PRNG và nguồn ngẫu nhiên mật mã, cùng mẫu giả định nên ghi rõ trong báo cáo.

## 1. Hai lớp chi phí trong thuật toán ngẫu nhiên

Xét thuật toán thực hiện một chuỗi thao tác xử lý dữ liệu và thao tác ngẫu nhiên. Tổng thời gian có thể tách thành:

- **Chi phí xử lý:** so sánh, đổi chỗ, duyệt cạnh, cập nhật cấu trúc dữ liệu hoặc các phép toán chính của thuật toán.
- **Chi phí sinh và sử dụng ngẫu nhiên:** lấy bit, tạo từ ngẫu nhiên, chuyển đổi thành chỉ số trong một khoảng, kiểm tra điều kiện chấp nhận, lấy mẫu lại và quản lý trạng thái bộ sinh.

Gọi `T_data` là thời gian xử lý dữ liệu và `T_random` là thời gian dành cho ngẫu nhiên. Khi các công việc được thực hiện tuần tự, tổng thời gian là `T = T_data + T_random`. Nếu một thao tác ngẫu nhiên được gọi nhiều lần, cần nhân với số lần gọi hoặc lấy kỳ vọng số lần gọi khi số lần gọi là biến ngẫu nhiên.

Không phải mọi mô hình đều tính cùng một loại chi phí. Phân tích có thể đếm số lời gọi RNG, số từ ngẫu nhiên, số bit ngẫu nhiên, số phép toán máy hoặc thời gian thực đo. Cần nêu rõ đại lượng được đếm trước khi kết luận một thuật toán có thời gian tuyến tính hay không.

## 2. Mô hình word-RAM và mô hình bit

Trong mô hình word-RAM, một từ máy có `w` bit và các phép toán trên một số hằng từ được xem là thời gian `O(1)`. Nếu bộ sinh cung cấp một từ ngẫu nhiên đều trong `[0, 2^w)`, một lần lấy từ có thể được mô hình hóa là `O(1)` thao tác.

Giả định này hữu ích khi dữ liệu và chỉ số đều vừa trong một từ máy. Ví dụ, chọn một chỉ số ngẫu nhiên cho mảng có tối đa `2^w` phần tử có thể dùng một từ ngẫu nhiên làm đầu vào cho phép chuyển đổi phù hợp.

Trong mô hình bit, chi phí phụ thuộc số bit cần sinh và xử lý. Sinh một số ngẫu nhiên `k` bit thường cần `Θ(k)` bit ngẫu nhiên và ít nhất `Ω(k)` công việc nếu phải xuất toàn bộ biểu diễn. Nếu thuật toán tạo `n` số nguyên `k` bit, chi phí bit có thể là `Θ(nk)` dù số lời gọi hàm RNG chỉ là `n`.

Vì vậy, khi khóa hoặc chỉ số tăng theo kích thước đầu vào, giả định mỗi lần sinh ngẫu nhiên có chi phí hằng số có thể không còn phù hợp. Một báo cáo nên nói rõ đang dùng word-RAM hay bit complexity.

## 3. Tạo số nguyên đều trong một khoảng

Nhiều thuật toán cần một số nguyên `X` phân bố đều trên `[0, N)`, nghĩa là:

`Pr(X = j) = 1/N` với mọi `j = 0, 1, ..., N-1`.

Nếu nguồn cung cấp một số nguyên đều trong `[0, 2^w)`, ta cần ánh xạ miền có `2^w` kết quả sang miền có `N` kết quả. Phép ánh xạ phải bảo đảm mỗi giá trị đích có cùng số tiền ảnh để kết quả đều.

### Vì sao phép modulo có thể bị thiên lệch?

Một cách viết thường gặp là `X = U mod N`, với `U` đều trong `[0, 2^w)`. Đặt `M = 2^w`, `q = floor(M/N)` và `r = M mod N`. Khi chia `M` kết quả nguồn cho `N` phần dư:

- Các giá trị `0` đến `r-1` có `q+1` tiền ảnh.
- Các giá trị `r` đến `N-1` có `q` tiền ảnh.

Nếu `r` khác 0, các phần dư đầu có xác suất lớn hơn các phần dư còn lại. Ví dụ, nếu nguồn có 8 kết quả và `N=3`, các phần dư lần lượt xuất hiện 3, 3 và 2 lần; phân phối không đều.

Phép modulo không thiên lệch khi `N` chia hết `2^w`, nhưng điều kiện này không đúng với mọi `N`. Do đó, không nên mặc định `random_word % N` luôn tạo chỉ số đều.

## 4. Rejection sampling để tránh modulo bias

Một phương pháp tổng quát là rejection sampling. Chọn `k = ceil(log2 N)`, sinh `k` bit để tạo `X` đều trong `[0, 2^k)`. Nếu `X < N`, chấp nhận; nếu không, bỏ mẫu đó và sinh lại.

```text
UNIFORM-BELOW(N):
    if N == 1:
        return 0
    k = ceil(log2(N))
    repeat:
        x = RANDOM-k-BITS(k)
    until x < N
    return x
```

Mỗi giá trị trong `[0, N)` có đúng một biểu diễn được chấp nhận, nên kết quả là đều nếu các bit nguồn độc lập và công bằng. Xác suất chấp nhận trong một lần thử là `N / 2^k`.

Với `N > 1` và `k = ceil(log2 N)`, ta có `2^(k-1) < N ≤ 2^k`, nên xác suất chấp nhận lớn hơn `1/2`. Số lần thử có phân phối hình học với kỳ vọng:

`E[attempts] = 2^k / N < 2`.

Vì thế, số lần thử kỳ vọng là hằng số và số bit ngẫu nhiên kỳ vọng nhỏ hơn `2k`. Tuy nhiên, số lần thử không bị chặn trên bởi một hằng số tuyệt đối: một chuỗi từ chối dài vẫn có xác suất dương. Do đó, phát biểu đúng là thời gian kỳ vọng `O(k)` bit cho một số trong `[0,N)`, với giả định bit nguồn độc lập và đều.

Trường hợp `N=1` trả về 0 mà không cần sinh bit. Trong cài đặt thực tế, các thư viện thường dùng kỹ thuật tương đương dựa trên từ máy, ngưỡng từ chối hoặc phép nhân rộng để vừa hiệu quả vừa giữ phân phối đều.

## 5. Chi phí sinh ngẫu nhiên trong Fisher–Yates shuffle

Fisher–Yates tạo một hoán vị đều của `n` phần tử bằng cách duyệt từ cuối mảng về đầu. Ở bước `i`, chọn đều một chỉ số `j` trong `[0,i]` rồi đổi chỗ phần tử tại `i` và `j`.

```python
def fisher_yates(a, randbelow):
    for i in range(len(a) - 1, 0, -1):
        j = randbelow(i + 1)  # đều trong [0, i]
        a[i], a[j] = a[j], a[i]
```

Thuật toán thực hiện `n-1` lần chọn số nguyên có giới hạn và `n-1` lần đổi chỗ. Nếu `randbelow` là thao tác `O(1)` theo mô hình word-RAM, tổng thời gian là `O(n)` và cần `n-1` lần gọi bộ sinh. Nếu mỗi lần chọn chỉ số dùng rejection sampling với giới hạn thay đổi từ `n` xuống 2, số bit ngẫu nhiên kỳ vọng là:

`Σ(i=1..n-1) O(log(i+1)) = O(n log n)`.

Fisher–Yates cho hoán vị đều nếu ở mỗi bước `j` được chọn đều trong `[0,i]` và các lựa chọn có phân phối đúng theo điều kiện của bước đó. Nếu dùng một phép modulo thiên lệch, một số hoán vị sẽ có xác suất lớn hơn các hoán vị khác.

## 6. Chi phí chọn pivot ngẫu nhiên

Trong QuickSort, mỗi lời gọi trên đoạn có `s` phần tử cần chọn một pivot. Nếu chọn bằng một số nguyên đều trong `[0,s)`, chi phí lấy pivot phụ thuộc bộ sinh số nguyên có giới hạn.

Với mô hình word-RAM và RNG cung cấp phép lấy chỉ số đều trong `O(1)`, chi phí ngẫu nhiên là một hằng số cho mỗi lời gọi phân hoạch. QuickSort có `O(n)` lời gọi phân hoạch trong cách cài đặt chuẩn, nên tổng số lần chọn pivot là `O(n)`; chi phí phân hoạch vẫn chi phối ở mức `Θ(n log n)` kỳ vọng.

Nếu mỗi lần chọn chỉ số trong đoạn kích thước `s` cần `O(log s)` bit ngẫu nhiên kỳ vọng, mỗi lời gọi phân hoạch dùng không quá `O(log n)` bit kỳ vọng vì `s ≤ n`. QuickSort có không quá `n` lời gọi phân hoạch không rỗng, nên một cận tổng quát là `O(n log n)` bit ngẫu nhiên kỳ vọng cho việc chọn pivot. Có thể thu được cận chặt hơn bằng cách cộng `O(log s)` theo kích thước thực tế của từng đoạn trong cây đệ quy. Điều quan trọng là số phép toán và số bit ngẫu nhiên là hai thước đo khác nhau.

Trong QuickSort có thể xáo trộn mảng một lần bằng Fisher–Yates rồi dùng phiên bản chọn pivot cố định. Khi đó thuật toán dùng `n-1` lần chọn chỉ số trong bước shuffle, cộng chi phí shuffle `O(n)`. Cách này cho phân phối thứ tự đầu vào đều nếu shuffle không thiên lệch; phân tích phải ghi rõ ngẫu nhiên được dùng ở bước shuffle hay ở từng lời gọi.

## 7. PRNG, nguồn entropy và nguồn ngẫu nhiên mật mã

Trong chương trình thực tế, bộ sinh thường là bộ sinh giả ngẫu nhiên (PRNG). PRNG nhận seed và trạng thái hiện tại, sau đó tạo ra dãy bit xác định. Cùng thuật toán và cùng seed thường tạo cùng dãy kết quả.

Điều này có lợi cho kiểm thử và tái lập lỗi: lưu seed cho phép chạy lại cùng một chuỗi lựa chọn. Tuy nhiên, dãy PRNG là xác định khi seed cố định; tính độc lập và phân phối đều là giả định về chất lượng bộ sinh hoặc mô hình trừu tượng, không tự động đúng với mọi PRNG.

Phân biệt ba khái niệm:

- **Nguồn ngẫu nhiên lý tưởng:** mô hình toán học cung cấp bit độc lập, mỗi bit 0 hoặc 1 với xác suất `1/2`.
- **PRNG thông thường:** mở rộng seed thành dãy giả ngẫu nhiên, thường nhanh và phù hợp cho mô phỏng, thuật toán ngẫu nhiên không có đối thủ khai thác.
- **CSPRNG:** bộ sinh giả ngẫu nhiên an toàn mật mã, được thiết kế để khó dự đoán đầu ra khi quan sát một phần dãy; phù hợp khi lựa chọn ngẫu nhiên có liên quan đến bảo mật.

CSPRNG có chi phí cao hơn một số PRNG thông thường và có thể phải lấy entropy từ hệ điều hành hoặc thiết bị. Khi bảo mật là yêu cầu, không được thay CSPRNG bằng PRNG nhanh chỉ để giảm thời gian. Ngược lại, trong thí nghiệm thuật toán thông thường, PRNG có seed cố định thường giúp tái lập và so sánh công bằng.

## 8. Những giả định xác suất cần công bố

Một kết quả như `O(n log n)` kỳ vọng không tự mô tả đầy đủ mô hình. Báo cáo cần nêu ít nhất:

1. **Nguồn ngẫu nhiên:** bit lý tưởng, PRNG cụ thể, CSPRNG hay API lấy số ngẫu nhiên của môi trường.
2. **Phân phối:** lựa chọn có đều không; ví dụ pivot có xác suất `1/s` cho từng vị trí trong đoạn dài `s`.
3. **Độc lập:** các lần lấy mẫu độc lập hoàn toàn, độc lập có điều kiện theo trạng thái, hay có tương quan.
4. **Seed:** seed cố định để tái lập, seed lấy từ môi trường hay không công bố seed vì lý do bảo mật.
5. **Mô hình đối thủ:** đầu vào cố định trước khi ngẫu nhiên được sinh (oblivious adversary), hay đối thủ có thể quan sát kết quả trung gian và thích nghi.
6. **Mô hình chi phí:** word-RAM, bit complexity, số lần gọi RNG, số bit ngẫu nhiên, thời gian thực đo hoặc kết hợp.
7. **Loại bảo đảm:** worst-case, expected, high probability hay xác suất đúng của thuật toán Monte Carlo.

Không nên viết chỉ rằng thuật toán chọn pivot ngẫu nhiên. Cần ghi pivot được chọn đều trên các phần tử hiện tại, và nêu việc chọn mới được thực hiện ở từng lời gọi hay mảng được shuffle trước.

## 9. Đầu vào cố định và đối thủ thích nghi

Phân tích QuickSort ngẫu nhiên thường xét một đầu vào cố định, sau đó lấy kỳ vọng theo các lựa chọn pivot. Khi đầu vào cố định trước khi thuật toán sinh ngẫu nhiên, ta có thể nói thời gian kỳ vọng là `O(n log n)` cho mọi thứ tự đầu vào có khóa phân biệt.

Trong mô hình đối thủ thích nghi, đối thủ có thể quan sát một phần lựa chọn ngẫu nhiên rồi quyết định dữ liệu hoặc yêu cầu tiếp theo. Khi đó, lập luận dựa trên đầu vào cố định có thể không còn áp dụng trực tiếp. Một thuật toán có thể cần nguồn ngẫu nhiên bí mật hoặc một chứng minh mạnh hơn để chống lại đối thủ thích nghi.

Ví dụ, nếu một dịch vụ công khai dùng PRNG dễ đoán để chọn pivot hoặc phân bổ tài nguyên, người dùng có thể suy đoán seed hoặc trạng thái và tạo đầu vào khiến hiệu năng xấu đi. Với ứng dụng chịu đầu vào thù địch, cần xem xét CSPRNG, seed khó đoán, giới hạn tài nguyên và phân tích theo mô hình đối thủ phù hợp.

## 10. Bảng tổng hợp chi phí thường gặp

| Tác vụ ngẫu nhiên | Số lần gọi điển hình | Chi phí word-RAM khi API phù hợp | Ghi chú bit complexity hoặc giả định |
|---|---:|---:|---|
| Lấy một từ `w` bit | 1 | `O(1)` | Cần `w` bit ngẫu nhiên |
| Lấy số đều trong `[0,N)` | 1 yêu cầu; có thể nhiều lần thử | `O(1)` kỳ vọng nếu từ máy cố định | Rejection sampling dùng `O(log N)` bit kỳ vọng |
| Fisher–Yates | `n-1` | `O(n)` tổng | `O(n log n)` bit ngẫu nhiên kỳ vọng với lấy chỉ số từng bước |
| Chọn pivot mỗi phân hoạch | Một lần mỗi lời gọi | `O(1)` mỗi lời gọi theo giả định word-RAM | Cần phân phối đều trên đoạn hiện tại |
| Tạo `n` bit độc lập | `n` bit | Có thể xem `O(n/w)` lần lấy từ | `Θ(n)` bit đầu ra là cận tự nhiên |

Bảng này là mô hình khái quát. Thời gian thực tế phụ thuộc thư viện, phần cứng, cách lấy entropy, kích thước từ máy và chi phí chuyển đổi sang miền giá trị cần dùng.

## 11. Ví dụ công bố giả định cho một thí nghiệm

Giả sử đánh giá QuickSort ngẫu nhiên trên các mảng có `n` khóa phân biệt. Một mô tả đủ rõ có thể viết:

> Mỗi lời gọi phân hoạch chọn pivot bằng một số nguyên đều trong `[0,s)`, trong đó `s` là số phần tử của đoạn hiện tại. Các lựa chọn được tạo bởi PRNG có seed cố định cho mỗi lần chạy; seed được lưu để tái lập. Phân tích lý thuyết giả định các lựa chọn pivot độc lập và đều có điều kiện theo đoạn hiện tại. Đầu vào được cố định trước khi thuật toán chạy. Thời gian được phân tích theo word-RAM, trong đó lấy số nguyên có giới hạn được xem là `O(1)` kỳ vọng; kết quả thực nghiệm cũng báo riêng số lần gọi RNG.

Đoạn mô tả này nói rõ đầu vào, nguồn ngẫu nhiên, phân phối, seed, độc lập, mô hình đối thủ và cách tính chi phí. Nếu phép lấy số nguyên của thư viện dùng rejection sampling, số lần thử và thời gian thực tế có thể được đo thêm để kiểm tra overhead.

## 12. Những lỗi thường gặp

**Coi sinh ngẫu nhiên là miễn phí.** Cần nêu rõ đang bỏ qua chi phí RNG hay tính nó vào mô hình.

**Dùng modulo mà không kiểm tra độ chia hết.** Nếu `N` không chia hết số kết quả nguồn, modulo có thể làm một số chỉ số xuất hiện thường xuyên hơn.

**Nói rejection sampling có số lần thử tối đa hằng số.** Nó có số lần thử kỳ vọng nhỏ hơn 2 trong cách chọn `k=ceil(log2 N)`, nhưng không có cận trên tuyệt đối hằng số.

**Đồng nhất PRNG với bit ngẫu nhiên lý tưởng.** PRNG là xác định theo seed; phân tích lý thuyết cần công bố giả định về chất lượng dãy.

**Không nêu seed hoặc chính sách tái lập.** Khi seed không được lưu, một kết quả lỗi có thể khó tái hiện; khi seed công khai trong môi trường đối kháng, lựa chọn có thể bị dự đoán.

**Bỏ qua mô hình đối thủ.** Bảo đảm cho đầu vào cố định không tự động áp dụng khi đối thủ thích nghi theo kết quả ngẫu nhiên.

**Nhầm số lần gọi RNG với số bit ngẫu nhiên.** Một lần gọi có thể sinh một từ hoặc nhiều bit; chi phí phụ thuộc độ rộng và cách dùng.

**Dùng nguồn ngẫu nhiên không phù hợp yêu cầu bảo mật.** PRNG nhanh không thay thế CSPRNG khi kết quả cần khó đoán.

## 13. Quy trình phân tích và báo cáo chi phí sinh ngẫu nhiên

Khi viết phân tích hoặc báo cáo thực nghiệm cho thuật toán ngẫu nhiên, hãy thực hiện:

1. **Liệt kê mọi điểm dùng ngẫu nhiên:** pivot, shuffle, sampling, tie-breaking, hash seed hoặc quyết định nhánh.
2. **Xác định miền đầu ra:** cần bit, từ máy, số nguyên trong `[0,N)`, hoán vị hay mẫu từ một phân phối khác.
3. **Kiểm tra tính đúng của phân phối:** xác định phép ánh xạ có thiên lệch không; dùng rejection sampling hoặc phương pháp đã chứng minh nếu cần.
4. **Chọn mô hình chi phí:** word-RAM hay bit complexity; ghi số lần gọi, số từ và số bit ngẫu nhiên.
5. **Tính số lần gọi:** đếm chính xác hoặc xây dựng biến ngẫu nhiên cho số lần gọi và lấy kỳ vọng.
6. **Nêu nguồn và seed:** PRNG/CSPRNG, cách khởi tạo, lưu seed và chính sách tái lập.
7. **Nêu giả định độc lập và đối thủ:** đầu vào cố định hay thích nghi; các lần lấy mẫu độc lập hay độc lập có điều kiện.
8. **Tách các loại bảo đảm:** expected time, worst-case, high-probability và xác suất thuật toán trả kết quả đúng.
9. **Đo overhead thực tế:** nếu hiệu năng quan trọng, đo riêng RNG, chuyển đổi miền, rejection và thao tác xử lý dữ liệu.
10. **Công bố giới hạn:** nêu rõ giả định nào đến từ mô hình lý thuyết và giả định nào phụ thuộc thư viện hoặc môi trường chạy.

Chi phí sinh ngẫu nhiên là một phần của chi phí thuật toán khi lựa chọn ngẫu nhiên được thực hiện trong lúc chạy. Trong mô hình word-RAM, một từ ngẫu nhiên có thể được xem là chi phí hằng số; trong mô hình bit, phải tính số bit được tạo và xử lý. Để phân tích có thể kiểm chứng, cần bảo đảm phép lấy mẫu đúng phân phối, tính cả số lần thử khi có rejection, và công bố nguồn ngẫu nhiên, seed, giả định độc lập, mô hình đối thủ cùng loại bảo đảm đang phát biểu.
