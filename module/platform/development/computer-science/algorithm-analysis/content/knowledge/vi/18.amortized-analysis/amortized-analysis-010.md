# Điều kiện khoản tín dụng hợp lệ khi kết thúc mọi tiền tố thao tác

Trong phương pháp kế toán của phân tích khấu hao, ta có thể thu nhiều hơn chi phí thực tế ở một thao tác rẻ, giữ phần dư thành **tín dụng**, rồi dùng tín dụng đó để trả cho một thao tác đắt trong tương lai. Cách lập luận này chỉ hợp lệ nếu tài khoản không bao giờ âm. Điều kiện phải đúng sau mỗi tiền tố của chuỗi thao tác, bởi chuỗi có thể kết thúc ở bất kỳ thời điểm nào.

Chỉ kiểm tra số dư sau thao tác cuối cùng là chưa đủ. Một khoản tín dụng được tạo ra ở tương lai không thể thanh toán ngược cho chi phí đã phát sinh. Vì vậy, một chứng minh khấu hao bằng tín dụng phải chỉ rõ tín dụng được tạo ở thao tác nào, được giữ ở đâu, được tiêu vào công việc nào và vì sao mọi lần tiêu đều có đủ số dư.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phân tích khấu hao giúp chặn tổng chi phí của một chuỗi thao tác dù một vài thao tác riêng lẻ có thể rất đắt. Bài này phát biểu điều kiện số dư không âm cho mọi tiền tố, liên hệ khoản tín dụng với hàm thế năng, trình bày cách chứng minh bằng quy nạp và minh họa bằng ngăn xếp có `multipop`, cùng một ví dụ sai chỉ cân bằng ở cuối chuỗi.

## 1. Tiền tố của chuỗi thao tác là gì?

Xét một chuỗi thao tác hợp lệ:

\[
\sigma=(op_1,op_2,\ldots,op_m).
\]

Một **tiền tố độ dài `t`** là phần đầu gồm `t` thao tác:

\[
\sigma_t=(op_1,op_2,\ldots,op_t),\qquad 0\le t\le m.
\]

Tiền tố `t=0` là trạng thái ban đầu; tiền tố `t=m` là toàn bộ chuỗi. Khi phân tích khấu hao, ta cần bảo đảm tài khoản tín dụng hợp lệ tại mọi mốc `t`, không chỉ ở `m`.

Điều này quan trọng vì:

- Người dùng có thể dừng chuỗi sau bất kỳ thao tác nào.
- Một thao tác đắt có thể xuất hiện trước các thao tác rẻ được dự định dùng để bù chi phí.
- Một chứng minh chỉ đúng với chuỗi hoàn chỉnh có thể dựa vào khoản thu chưa tồn tại tại thời điểm cần thanh toán.
- Một thuật toán trực tuyến phải xử lý từng thao tác khi nó đến, không biết chắc các thao tác tương lai.

Do đó, điều kiện hợp lệ là một bất biến theo thời gian: sau mỗi tiền tố hợp lệ, số tín dụng còn lại phải không âm.

## 2. Mô hình tài khoản tín dụng

Gọi:

- `c_i ≥ 0`: chi phí thực tế của thao tác thứ `i`.
- `a_i`: khoản phí khấu hao được thu cho thao tác thứ `i`.
- `B_0 ≥ 0`: số tín dụng ban đầu, nếu có.
- `B_t`: số dư tín dụng sau khi hoàn tất `t` thao tác.

Khi thực hiện thao tác `i`, khoản phí khấu hao `a_i` được dùng để trả chi phí thực tế `c_i`. Phần chênh lệch được cộng vào tài khoản; nếu `a_i < c_i`, phần thiếu phải được rút từ tín dụng đã tích lũy:

\[
B_i=B_{i-1}+a_i-c_i.
\]

Khai triển theo `t`:

\[
B_t=B_0+\sum_{i=1}^{t}(a_i-c_i).
\]

**Điều kiện tín dụng hợp lệ:**

\[
\boxed{B_t\ge 0\quad\text{với mọi tiền tố hợp lệ }t=0,1,\ldots,m.}
\]

Nếu bắt đầu không có tín dụng, `B_0=0`, điều kiện tương đương:

\[
\boxed{\sum_{i=1}^{t}c_i\le\sum_{i=1}^{t}a_i\quad\text{với mọi }t.}
\]

Vế trái là tổng chi phí thực tế đã phát sinh; vế phải là tổng khoản phí khấu hao đã thu cho đến thời điểm đó. Bất đẳng thức phải đúng ở từng tiền tố.

Khoản `a_i` thường được chọn không âm và có thể diễn giải là số đơn vị được thu từ thao tác `i`. Trong phép phân tích đại số tổng quát, `a_i` có thể được xem là chi phí khấu hao; điều quan trọng là phần chênh lệch `a_i-c_i` phải được tài trợ từ một số dư hợp lệ.

## 3. Vì sao chỉ kiểm tra tiền tố cuối là không đủ?

Giả sử một chuỗi có hai thao tác với chi phí thực tế:

\[
(c_1,c_2)=(4,1),
\]

và ta đề xuất thu phí khấu hao:

\[
(a_1,a_2)=(0,5).
\]

Tổng chi phí thực tế là `5`, tổng phí khấu hao cũng là `5`. Nếu chỉ kiểm tra sau thao tác cuối, ta thấy số dư bằng 0 và tưởng rằng phép tính cân bằng.

Nhưng sau thao tác đầu:

\[
B_1=0+0-4=-4.
\]

Tài khoản âm 4 đơn vị. Khoản thu 5 ở thao tác thứ hai đến quá muộn để trả cho thao tác đầu. Phương án phân bổ này không phải một chứng minh tín dụng hợp lệ.

Đây là lý do điều kiện cuối chuỗi:

\[
\sum_{i=1}^{m}a_i\ge\sum_{i=1}^{m}c_i
\]

chỉ là điều kiện cần cho tổng thể theo cách phân bổ đã chọn, nhưng không đủ để chứng minh một tài khoản có thể thanh toán tuần tự. Cần kiểm tra tất cả các tiền tố.

## 4. Chứng minh bất biến bằng quy nạp

Để chứng minh một chính sách tín dụng hợp lệ cho mọi chuỗi thao tác được phép, ta thường dùng quy nạp theo độ dài tiền tố.

**Bước cơ sở:** trước khi có thao tác nào, chứng minh `B_0 ≥ 0`. Trong mô hình không cấp tín dụng ban đầu, `B_0=0`.

**Bước quy nạp:** giả sử sau `t-1` thao tác, `B_{t-1} ≥ 0`. Xét thao tác hợp lệ tiếp theo `op_t`. Chứng minh rằng phần tín dụng cần rút để trả chi phí thực tế không vượt số dư có sẵn cộng khoản thu của chính thao tác đó, tức:

\[
c_t\le B_{t-1}+a_t.
\]

Khi đó:

\[
B_t=B_{t-1}+a_t-c_t\ge 0.
\]

Suy ra số dư không âm sau mọi tiền tố. Vì bước quy nạp áp dụng cho mọi thao tác hợp lệ kế tiếp, bất biến đúng với mọi chuỗi hợp lệ, kể cả chuỗi dừng ngay sau tiền tố hiện tại.

Nếu một thao tác gồm nhiều bước nguyên thủy và tín dụng được sử dụng giữa các bước, cần bảo đảm thứ tự thanh toán bên trong thao tác cũng hợp lệ: không được tiêu một khoản tín dụng trước khi khoản đó được tạo ra. Có thể gộp chi phí thành một thao tác nguyên tử khi mô hình cho phép thanh toán đồng thời ở ranh giới thao tác; nếu không, hãy theo dõi số dư ở từng bước nguyên thủy.

## 5. Ví dụ hợp lệ: ngăn xếp với push, pop và multipop

Xét ngăn xếp hỗ trợ ba thao tác:

- `push(x)`: thêm một phần tử vào đỉnh ngăn xếp.
- `pop()`: lấy một phần tử khỏi đỉnh nếu ngăn xếp không rỗng.
- `multipop(k)`: lấy tối đa `k` phần tử khỏi ngăn xếp, dừng khi đủ `k` phần tử hoặc ngăn xếp rỗng.

Giả sử mỗi lần thêm hoặc loại bỏ một phần tử có chi phí thực tế 1. Khi đó:

\[
c(push)=1,\qquad c(pop)=1,
\]

và với `multipop(k)` khi ngăn xếp đang có `s` phần tử:

\[
c(multipop(k))=\min(k,s).
\]

Chi phí của một `multipop` có thể lớn, nhưng mỗi phần tử chỉ được đưa vào ngăn xếp một lần và lấy ra tối đa một lần.

### Gán tín dụng

Ta thu 2 đơn vị phí khấu hao cho mỗi `push` và 0 đơn vị cho `pop` hoặc `multipop`:

| Thao tác | Chi phí thực tế | Phí khấu hao | Thay đổi số dư |
|---|---:|---:|---:|
| `push` | 1 | 2 | `+1` |
| `pop` không rỗng | 1 | 0 | `-1` |
| `pop` rỗng | 0 | 0 | `0` |
| `multipop(k)` lấy `r` phần tử | `r` | 0 | `-r` |

Một đơn vị trong hai đơn vị thu ở `push` trả cho thao tác thêm phần tử; đơn vị còn lại được gắn với phần tử mới như một khoản dự phòng để trả cho lần loại bỏ phần tử đó trong tương lai.

Khi `pop` hoặc `multipop` loại bỏ một phần tử, ta tiêu đúng một tín dụng gắn với phần tử đó. Một phần tử chỉ bị loại bỏ một lần, nên khoản tín dụng của nó không bị tiêu hai lần.

### Bất biến số dư

Với trạng thái ban đầu là ngăn xếp rỗng, sau mỗi tiền tố:

\[
B_t=\text{số phần tử hiện còn trong ngăn xếp}.
\]

Thật vậy:

- `push` làm số phần tử tăng 1 và số dư tăng 1.
- `pop` hợp lệ làm số phần tử giảm 1 và tiêu 1 tín dụng.
- `multipop(k)` lấy `r` phần tử thì số phần tử giảm `r` và tiêu `r` tín dụng.
- Thao tác trên ngăn xếp rỗng không làm thay đổi số dư.

Vì số phần tử trong ngăn xếp luôn không âm, `B_t ≥ 0` sau mọi tiền tố. Đây là chứng minh trực tiếp rằng khoản tín dụng hợp lệ.

### Cận tổng chi phí

Gọi `P` là số thao tác `push` trong một chuỗi. Tổng phí khấu hao không vượt `2P`; vì số dư cuối cùng không âm:

\[
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}a_i-B_m
\le 2P.
\]

Vậy tổng chi phí thực tế của mọi chuỗi thao tác là `O(P)`, hay `O(m)` vì `P≤m`. Chi phí khấu hao trung bình trên mỗi thao tác là `O(1)`, dù một lần `multipop` riêng lẻ có thể tốn `Θ(k)`.

## 6. Tín dụng tổng và tín dụng gắn với từng đối tượng

**Tài khoản tổng:** mọi tín dụng có thể dùng để trả cho mọi chi phí tương lai. Chỉ cần bất biến tổng `B_t ≥ 0`.

**Tài khoản gắn với đối tượng:** tín dụng được đặt trên một phần tử, nút, ô hoặc tài nguyên cụ thể và chỉ dùng để trả cho công việc liên quan đến đối tượng đó. Khi ấy, ngoài tổng số dư không âm, phải bảo đảm từng tài khoản được phép tiêu không âm tại thời điểm sử dụng.

Ví dụ ngăn xếp dùng tín dụng gắn với từng phần tử: mỗi phần tử mới nhận một đồng tín dụng; khi phần tử bị lấy ra, đồng đó trả chi phí xóa. Tổng tín dụng không âm là hệ quả của việc mọi phần tử còn trong ngăn xếp vẫn giữ khoản dự phòng.

Nếu tín dụng bị ràng buộc theo đối tượng, một tài khoản khác đang dư không tự động thanh toán được khoản nợ của đối tượng hiện tại. Chỉ được cộng gộp khi mô hình cho phép chuyển tín dụng giữa các tài khoản. Vì vậy, chứng minh phải nêu rõ tín dụng có thể hoán đổi hay được gắn riêng cho một loại công việc nhất định.

Một tài khoản tổng có thể che giấu việc một đối tượng riêng lẻ thiếu tín dụng nếu quy tắc của cấu trúc dữ liệu không cho phép chuyển tiền giữa các đối tượng. Khi ấy, số dư tổng không âm chưa đủ; cần duy trì bất biến theo từng đối tượng hoặc chứng minh cơ chế chuyển tín dụng hợp lệ.

## 7. Liên hệ với phương pháp thế năng

Phương pháp thế năng biểu diễn tổng tín dụng còn lại bằng một hàm `Φ(D)` của trạng thái cấu trúc dữ liệu `D`. Gọi `D_i` là trạng thái sau thao tác `i`, `c_i` là chi phí thực tế và `\hat c_i` là chi phí khấu hao. Ta định nghĩa:

\[
\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

Cộng từ thao tác 1 đến `t`, các số hạng thế năng triệt tiêu theo kiểu telescoping:

\[
\sum_{i=1}^{t}\hat c_i
=\sum_{i=1}^{t}c_i+\Phi(D_t)-\Phi(D_0).
\]

Nếu chọn `Φ(D_0)=0`, thì số dư tín dụng sau tiền tố `t` chính là:

\[
B_t=\Phi(D_t)=\sum_{i=1}^{t}(\hat c_i-c_i).
\]

Do đó, điều kiện tín dụng không âm với mọi tiền tố tương đương điều kiện:

\[
\boxed{\Phi(D_t)\ge 0\quad\text{với mọi trạng thái }D_t\text{ có thể đạt tới}.}
\]

Đây là lý do phương pháp thế năng yêu cầu hàm thế năng không âm trên mọi trạng thái có thể xuất hiện, và thường chọn thế năng ban đầu bằng 0. Khi điều kiện này đúng, tổng chi phí thực tế của bất kỳ tiền tố nào không vượt tổng chi phí khấu hao của tiền tố đó:

\[
\sum_{i=1}^{t}c_i\le\sum_{i=1}^{t}\hat c_i.
\]

Nếu `Φ(D_0)>0`, cấu trúc bắt đầu với một khoản dự trữ có sẵn. Khoản này phải được xem là tín dụng ban đầu và nêu rõ trong mô hình; không được dùng nó như một nguồn tài trợ miễn phí mà không giải thích.

## 8. Phân biệt điều kiện tiền tố với cận tổng thể

Phân tích khấu hao thường kết luận tổng chi phí của `m` thao tác là `O(m)`. Cần phân biệt hai mức phát biểu:

- **Cận cho chuỗi hoàn chỉnh:** chỉ khẳng định tổng chi phí của chuỗi được xét không vượt một giới hạn.
- **Bất biến tín dụng theo tiền tố:** khẳng định tài khoản đủ trả chi phí sau mỗi tiền tố, nên có thể dừng chuỗi ở bất kỳ thời điểm nào mà không phát sinh số dư âm.

Trong chứng minh phương pháp tín dụng, bất biến tiền tố là cơ sở để suy ra cận tổng thể. Nếu chỉ biết một cận cuối chuỗi cho một phân phối phí cụ thể, ta chưa chứng minh được cách thanh toán tuần tự.

Đối với một cấu trúc dữ liệu, ta thường muốn cận đúng với mọi chuỗi thao tác hợp lệ. Vì vậy, phải chứng minh bất biến cho mọi trạng thái có thể đạt tới, chứ không chỉ cho một chuỗi mẫu hoặc một chuỗi có độ dài đặc biệt.

## 9. Những lỗi thường gặp

**Chỉ kiểm tra số dư cuối cùng.** Một khoản thu ở tương lai không thể thanh toán chi phí đã phát sinh trong tiền tố trước đó.

**Dùng tín dụng chưa được tạo.** Mỗi khoản chi phải được tài trợ bằng tín dụng có sẵn hoặc khoản thu được phép ghi nhận trong cùng thao tác theo mô hình đã nêu.

**Tiêu cùng một tín dụng nhiều lần.** Mỗi đơn vị tín dụng chỉ được dùng một lần; cần xác định khoản nào trả cho công việc nào.

**Không chứng minh bất biến cho mọi loại thao tác.** Một chứng minh cho `push` và `pop` chưa đủ nếu cấu trúc còn có `multipop`, xóa hàng loạt hoặc thao tác gộp.

**Bỏ qua trạng thái ban đầu.** Nếu có tín dụng ban đầu, phải khai báo `B_0` hoặc `Φ(D_0)` và giải thích nguồn của nó.

**Chỉ kiểm tra tổng tín dụng khi tín dụng bị gắn với đối tượng.** Nếu tín dụng không thể chuyển giữa các đối tượng, cần chứng minh từng tài khoản liên quan đủ tiền.

**Nhầm chi phí khấu hao với chi phí thực tế.** `a_i` là khoản được thu để phân bổ chi phí; `c_i` là lượng công việc thực sự xảy ra. Phần chênh lệch tạo hoặc tiêu tín dụng.

**Quên chuỗi có thể kết thúc sớm.** Bất biến phải đúng ngay cả khi người dùng dừng sau một thao tác đắt, không chờ các thao tác rẻ trong tương lai.

## 10. Quy trình kiểm tra một chính sách tín dụng

Khi xây dựng chứng minh khấu hao bằng tín dụng, hãy thực hiện lần lượt:

1. **Định nghĩa chuỗi thao tác hợp lệ:** nêu rõ các thao tác và điều kiện trạng thái cho phép chúng.
2. **Tính chi phí thực tế:** xác định `c_i` cho từng loại thao tác, kể cả trường hợp thao tác xử lý nhiều phần tử.
3. **Chọn khoản phí khấu hao:** định nghĩa `a_i` hoặc lượng tín dụng được tạo ở mỗi thao tác.
4. **Xác định nơi giữ tín dụng:** tài khoản tổng hay tài khoản gắn với từng đối tượng.
5. **Nêu các khoản chi trong tương lai:** chỉ rõ thao tác nào sẽ tiêu tín dụng và mỗi đơn vị được dùng tối đa một lần.
6. **Viết số dư sau tiền tố:** `B_t=B_0+Σ_{i=1}^{t}(a_i-c_i)`.
7. **Chứng minh bất biến:** cơ sở `B_0≥0`; bước quy nạp chứng minh thao tác tiếp theo không làm số dư âm.
8. **Kiểm tra mọi thao tác:** bao gồm thao tác rẻ, thao tác đắt, thao tác rỗng, thao tác hàng loạt và mọi nhánh điều kiện.
9. **Suy ra cận tổng:** dùng `B_t≥0` để kết luận tổng chi phí thực tế không vượt tổng phí khấu hao cộng tín dụng ban đầu.
10. **Kiểm tra điểm dừng:** thử kết thúc chuỗi sau mỗi loại thao tác, đặc biệt ngay sau thao tác có chi phí lớn.

Một chính sách tín dụng hợp lệ phải luôn có đủ tiền tại thời điểm cần trả chi phí. Điều kiện cốt lõi là số dư không âm sau mọi tiền tố của mọi chuỗi thao tác hợp lệ; nếu tín dụng gắn với từng đối tượng, từng tài khoản được dùng cũng phải đủ số dư. Bất biến này bảo đảm chi phí của thao tác đắt đã được tài trợ bởi công việc thu phí trước đó, và cho phép suy ra cận khấu hao mà không dựa vào những khoản thu chưa xảy ra.
