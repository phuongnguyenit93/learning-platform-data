# Quyết định trực tuyến và khả năng lưu dữ liệu là hai đặc điểm độc lập

Một thuật toán được gọi là **trực tuyến** (online) khi phải xử lý dữ liệu theo thứ tự xuất hiện và đưa ra quyết định khi chưa biết phần dữ liệu sẽ đến trong tương lai. Khái niệm này mô tả thời điểm thuật toán được phép biết thông tin và thời điểm quyết định phải được đưa ra.

Khả năng lưu dữ liệu lại là một thuộc tính khác. Thuật toán có thể lưu toàn bộ lịch sử đã nhận, hoặc chỉ giữ một trạng thái nhỏ; nó cũng có thể được phép đọc lại dữ liệu đã lưu hoặc chỉ được đi qua luồng một lần. Vì vậy, “online” không đồng nghĩa với “không lưu được dữ liệu”, và “offline” cũng không đồng nghĩa với “có bộ nhớ vô hạn”.

Bài học này tách hai trục thời điểm quyết định và khả năng lưu trữ, xây dựng ma trận bốn trường hợp, phân biệt online algorithm với streaming algorithm, và trình bày cách phân tích hiệu năng trực tuyến bằng competitive analysis.

## 1. Thuật toán trực tuyến là gì?

Giả sử đầu vào là một chuỗi yêu cầu:

\[
\sigma=(x_1,x_2,\ldots,x_n).
\]

Ở thời điểm `t`, thuật toán online đã nhận tiền tố:

\[
\sigma_t=(x_1,x_2,\ldots,x_t),
\]

nhưng chưa biết `x_{t+1},...,x_n`. Quyết định tại thời điểm `t` chỉ được dựa trên thông tin đã có, trạng thái hiện tại và các lựa chọn ngẫu nhiên nội bộ nếu thuật toán là randomized.

Một quyết định được gọi là *không thể đảo ngược* (irrevocable) nếu thuật toán không được thay đổi nó sau khi nhận thêm dữ liệu. Nhiều bài toán online có quyết định dạng này, chẳng hạn gán một công việc đến máy ngay khi công việc xuất hiện hoặc chấp nhận/từ chối một yêu cầu đặt chỗ.

Không phải mọi thuật toán online đều phải đưa ra quyết định không thể đảo ngược. Một số thuật toán có thể sửa trạng thái hoặc điều chỉnh kế hoạch, nhưng vẫn không được nhìn thấy tương lai. Tính chất cốt lõi của online là thiếu thông tin về phần đầu vào chưa đến.

## 2. Thuật toán offline là gì?

Thuật toán **offline** được cung cấp toàn bộ đầu vào hoặc được phép biết trước toàn bộ chuỗi yêu cầu trước khi quyết định.

Với cùng chuỗi `σ`, thuật toán offline có thể xem cả:

\[
x_1,x_2,\ldots,x_n
\]

trước khi lập kế hoạch. Nó có thể sắp xếp lại công việc, tối ưu toàn cục hoặc chọn quyết định hiện tại dựa trên việc biết các yêu cầu tương lai.

Offline không có nghĩa là thuật toán phải giữ toàn bộ dữ liệu trong RAM. Đầu vào có thể nằm trên đĩa, được đọc theo từng khối hoặc đọc nhiều lượt. Thuật toán vẫn là offline nếu nó được phép biết toàn bộ dữ liệu và lập kế hoạch dựa trên thông tin đó, dù bộ nhớ làm việc bị giới hạn.

## 3. Khả năng lưu dữ liệu là một trục riêng

Khả năng lưu trữ mô tả thuật toán có thể giữ bao nhiêu dữ liệu đã nhận và có thể truy cập lại dữ liệu đó ra sao.

Một số mô hình thường gặp:

- **Lưu trữ đầy đủ:** có thể giữ toàn bộ lịch sử hoặc toàn bộ đầu vào trong RAM, đĩa hay một kho lưu trữ khác.
- **Bộ nhớ làm việc bị giới hạn:** chỉ giữ được `S` bit hoặc `M` từ tại một thời điểm.
- **Một lượt (one-pass):** mỗi phần tử của luồng chỉ được đọc một lần.
- **Nhiều lượt (multi-pass):** được phép quét lại dữ liệu đã lưu, nhưng số lượt bị giới hạn.
- **Trạng thái tóm tắt:** chỉ giữ một mẫu, bộ đếm, sketch hoặc một cấu trúc nhỏ đại diện cho lịch sử.

Các giới hạn này khác nhau. Một thuật toán có thể dùng ít RAM nhưng lưu toàn bộ dữ liệu trên đĩa; một thuật toán khác có thể dùng RAM lớn nhưng không được biết các yêu cầu tương lai.

## 4. Ma trận hai trục: thời điểm quyết định và lưu trữ

Hai câu hỏi độc lập cần được đặt ra:

1. Thuật toán phải quyết định khi dữ liệu đến hay được xem toàn bộ đầu vào trước?
2. Thuật toán có thể lưu toàn bộ dữ liệu hay chỉ giữ bộ nhớ làm việc hạn chế?

Kết hợp hai trục tạo ra bốn trường hợp:

| Thời điểm quyết định | Lưu trữ đầy đủ | Lưu trữ/bộ nhớ hạn chế |
| --- | --- | --- |
| Online | Nhận từng yêu cầu, quyết định ngay, nhưng vẫn có thể ghi toàn bộ lịch sử vào đĩa | Nhận luồng, cập nhật trạng thái nhỏ, không giữ toàn bộ lịch sử |
| Offline | Biết toàn bộ đầu vào và có thể giữ dữ liệu trong RAM | Biết toàn bộ đầu vào nhưng xử lý bằng bộ nhớ giới hạn, nhiều lượt hoặc bộ nhớ ngoài |

Không ô nào mâu thuẫn về mặt khái niệm. Online/offline nói về thông tin tương lai; lưu trữ nói về khả năng giữ và đọc lại dữ liệu.

## 5. Ví dụ online nhưng vẫn lưu toàn bộ lịch sử

Giả sử một hệ thống nhận yêu cầu đặt lịch theo thời gian. Mỗi yêu cầu mới phải được chấp nhận hoặc từ chối ngay vì khách hàng cần phản hồi tức thì.

Hệ thống có thể:

- Đưa ra quyết định dựa trên lịch hiện tại và yêu cầu vừa đến.
- Ghi mọi yêu cầu, quyết định và trạng thái vào cơ sở dữ liệu.
- Truy vấn lại toàn bộ lịch sử khi cần thống kê hoặc kiểm toán.

Thuật toán vẫn là online vì khi quyết định cho yêu cầu hiện tại, nó không biết các yêu cầu sẽ đến ngày mai. Việc lưu toàn bộ lịch sử không tạo ra thông tin về tương lai.

Ví dụ khác là online scheduling: công việc được gán cho một máy ngay khi xuất hiện, nhưng hệ thống vẫn có thể lưu toàn bộ danh sách công việc đã đến và quyết định đã thực hiện.

## 6. Ví dụ online với bộ nhớ nhỏ: reservoir sampling

Giả sử một luồng có `N` phần tử nhưng thuật toán chỉ muốn giữ một mẫu ngẫu nhiên gồm `k` phần tử, không biết trước `N`. Mô tả dưới đây giả sử `N≥k`; nếu luồng kết thúc sớm hơn, thuật toán trả về toàn bộ phần tử đã nhận.

Reservoir sampling duy trì một mẫu có kích thước `k`:

1. Giữ `k` phần tử đầu tiên.
2. Khi nhận phần tử thứ `i` (`i>k`), chọn ngẫu nhiên một chỉ số trong `1,...,i`.
3. Nếu chỉ số được chọn không vượt `k`, thay phần tử tương ứng trong mẫu bằng phần tử mới.
4. Nếu chỉ số lớn hơn `k`, bỏ phần tử mới khỏi mẫu.

Pseudocode:

```text
reservoirSample(stream, k):
    reservoir = first k items
    i = k

    for each new item x in stream:
        i = i + 1
        j = randomInteger(1, i)
        if j <= k:
            reservoir[j] = x

    return reservoir
```

Thuật toán chỉ giữ `O(k)` phần tử, dùng bộ nhớ `O(k)` và xử lý mỗi phần tử khi nó đến. Mỗi phần tử trong `N` phần tử có xác suất `k/N` được giữ trong mẫu cuối cùng.

Đây là ví dụ online đồng thời có bộ nhớ làm việc hạn chế. Nó không đại diện cho mọi thuật toán online; nó là một lựa chọn phù hợp khi chỉ cần mẫu thay vì toàn bộ lịch sử.

## 7. Ví dụ offline nhưng bộ nhớ RAM bị giới hạn

Giả sử cần sắp xếp một tệp có `N` bản ghi, trong khi RAM chỉ chứa được `M` bản ghi với `N>M`.

External merge sort có thể:

1. Đọc từng đoạn tối đa `M` bản ghi.
2. Sắp xếp từng đoạn trong RAM và ghi thành các run.
3. Đọc nhiều run cùng lúc bằng các buffer.
4. Trộn các run qua nhiều lượt cho đến khi có một tệp đã sắp xếp.

Thuật toán có thể truy cập toàn bộ tệp và lập kế hoạch cho việc sắp xếp, nhưng không giữ toàn bộ dữ liệu trong RAM. Đây là thuật toán offline với bộ nhớ trong giới hạn và bộ nhớ ngoài làm nơi lưu trữ.

Một ví dụ khác là thuật toán xử lý dữ liệu đã lưu trên đĩa theo nhiều lượt: nó có thể biết trước toàn bộ tệp nhưng chỉ nạp từng khối vào RAM.

## 8. Ví dụ offline với khả năng lưu trữ đầy đủ

Nếu toàn bộ dữ liệu nằm trong RAM và được cung cấp trước, thuật toán có thể:

- Sắp xếp toàn bộ công việc theo thời hạn.
- Xây dựng kế hoạch tối ưu sau khi xem tất cả yêu cầu.
- Chạy dynamic programming trên bảng trạng thái đầy đủ.
- Tính một lịch phân công dựa trên cả đầu vào hiện tại và tương lai.

Đây là trường hợp quen thuộc trong nhiều bài toán tối ưu. Thuật toán không bị buộc phải quyết định trước khi biết phần còn lại của đầu vào.

## 9. Online algorithm không đồng nghĩa với streaming algorithm

Hai khái niệm có liên quan nhưng không giống nhau.

**Online algorithm** bị giới hạn về thông tin tương lai: nó phải xử lý yêu cầu khi yêu cầu xuất hiện. Nó có thể lưu lịch sử, dùng bộ nhớ lớn hoặc truy vấn dữ liệu đã lưu.

**Streaming algorithm** thường được mô hình hóa bằng một luồng dữ liệu lớn, bộ nhớ làm việc nhỏ hơn nhiều so với đầu vào và một số lượt quét cố định. Thuật toán cập nhật trạng thái tóm tắt khi đọc từng phần tử.

Một thuật toán streaming một lượt thường xử lý phần tử theo thứ tự đến, nhưng không phải mọi thuật toán online đều là streaming. Online scheduling có thể ghi toàn bộ lịch sử vào đĩa; nó vẫn online nhưng không phải thuật toán streaming bộ nhớ nhỏ theo nghĩa thường dùng.

Ngược lại, một thuật toán streaming có thể đọc toàn bộ luồng rồi mới xuất câu trả lời cuối cùng. Nếu nó không phải đưa ra quyết định cho từng phần tử khi phần tử đến, cần phân biệt tính một lượt của luồng với tính online của quyết định.

## 10. Streaming có thể được phân loại thêm theo số lượt

Với dữ liệu đầu vào rất lớn, số lượt đọc là một giới hạn quan trọng:

- **One-pass:** mỗi phần tử được xem một lần.
- **Constant-pass:** được xem một số lượt cố định, chẳng hạn `2` hoặc `3` lượt.
- **Multi-pass:** số lượt có thể tăng theo kích thước đầu vào hoặc tham số khác.

Một thuật toán nhiều lượt có thể dùng ít bộ nhớ hơn vì nó tái sử dụng dữ liệu đã lưu trên đĩa. Tuy nhiên, mỗi lượt bổ sung có thể làm tăng I/O đáng kể.

Vì vậy, mô tả một thuật toán là “streaming” nên nêu rõ ít nhất:

- Bộ nhớ làm việc tối đa.
- Số lượt đọc.
- Có được phép lưu dữ liệu ngoài RAM không.
- Kết quả được xuất dần hay chỉ xuất sau khi đọc xong.

## 11. Competitive analysis cho thuật toán online

Vì thuật toán online không biết tương lai, một chuỗi yêu cầu có thể khiến quyết định cục bộ trở nên bất lợi. Competitive analysis so sánh chi phí của thuật toán online với một thuật toán offline tối ưu biết toàn bộ chuỗi.

Với bài toán tối thiểu hóa, gọi:

- `ALG(σ)`: chi phí thuật toán online trên chuỗi `σ`.
- `OPT(σ)`: chi phí của thuật toán offline tối ưu trên cùng chuỗi.

Thuật toán `ALG` là `c`-competitive nếu tồn tại hằng số `α` sao cho với mọi chuỗi hợp lệ:

\[
\boxed{ALG(\sigma)\le c\,OPT(\sigma)+\alpha.}
\]

`c` là competitive ratio; `α` hấp thụ chi phí khởi tạo hoặc sai khác cố định. Với bài toán cực đại hóa, cách định nghĩa tỷ số được đảo lại cho phù hợp.

Competitive analysis không yêu cầu biết phân phối xác suất của đầu vào. Nó xét chuỗi bất lợi nhất trong lớp chuỗi hợp lệ, thường thông qua adversary.

## 12. Ví dụ: ski rental

Một người cần dùng thiết bị trong một số ngày chưa biết trước. Có hai lựa chọn:

- Thuê mỗi ngày với chi phí `1`.
- Mua thiết bị với chi phí `B` và sau đó không phải trả tiền thuê.

Nếu biết trước số ngày `T`, thuật toán offline chọn phương án rẻ hơn:

\[
OPT(T)=\min(T,B).
\]

Thuật toán online không biết `T`. Một chiến lược tự nhiên là thuê trong `B` ngày, rồi mua nếu vẫn cần dùng vào ngày tiếp theo.

Nếu người dùng dừng trước khi mua, chi phí là `T`, bằng `OPT(T)` khi `T≤B`. Nếu người dùng tiếp tục đủ lâu, chi phí thuê `B` ngày cộng tiền mua `B`, tổng `2B`; trong khi offline chỉ cần mua với chi phí `B`.

Do đó:

\[
ALG(T)\le2\,OPT(T)
\]

với mọi `T`, nên chiến lược này là `2`-competitive trong mô hình đơn giản đã nêu.

Ví dụ này cho thấy thiếu thông tin tương lai có thể làm chi phí tăng ngay cả khi thuật toán có thể lưu số ngày đã thuê bằng một bộ đếm rất nhỏ. Hạn chế nằm ở thông tin, không nằm ở khả năng lưu dữ liệu.

## 13. Adversary và thứ tự đầu vào

Một thuật toán online có thể hoạt động tốt trên một thứ tự yêu cầu và kém trên thứ tự khác. Adversary method xây dựng chuỗi yêu cầu bất lợi để đánh giá giới hạn của thuật toán.

Trong phân tích cạnh tranh, cần làm rõ adversary:

- **Oblivious adversary:** chọn toàn bộ chuỗi trước khi biết các lựa chọn ngẫu nhiên của thuật toán.
- **Adaptive adversary:** có thể chọn yêu cầu tiếp theo dựa trên những quyết định đã quan sát.

Đối với thuật toán tất định, adversary có thể chọn chuỗi bất lợi dựa trên chiến lược cố định của thuật toán. Với thuật toán ngẫu nhiên, loại adversary được phép quan sát gì có thể làm thay đổi competitive ratio.

Không nên tuyên bố một tỷ số cạnh tranh nếu chưa nêu mô hình adversary và loại thuật toán đang xét.

## 14. Lưu trữ nhiều hơn không tự động làm thuật toán online thành offline

Giả sử một hệ thống online ghi toàn bộ lịch sử yêu cầu vào đĩa. Khi yêu cầu mới đến, nó có thể truy vấn mọi yêu cầu cũ, tính thống kê hoặc mô phỏng lại một phần lịch sử.

Nhưng nó vẫn không biết:

- Có bao nhiêu yêu cầu sẽ đến trong tương lai.
- Yêu cầu tiếp theo là gì.
- Một quyết định hiện tại có khiến tài nguyên không còn cho yêu cầu tương lai hay không.

Lưu trữ giải quyết vấn đề giữ lại thông tin quá khứ. Nó không tạo ra thông tin tương lai. Muốn chuyển thành offline, hệ thống phải được cung cấp toàn bộ chuỗi hoặc một dự báo được mô hình hóa riêng; dự báo không đồng nghĩa với biết chắc tương lai.

## 15. Giới hạn bộ nhớ cũng không tự động làm thuật toán online

Một thuật toán offline có thể chỉ dùng `O(1)` hoặc `O(log N)` bộ nhớ làm việc nếu đầu vào nằm trên đĩa và được phép đọc nhiều lượt. Nó có thể biết trước kích thước tệp, phân phối dữ liệu hoặc toàn bộ chuỗi yêu cầu, dù không nạp tất cả vào RAM.

Ngược lại, thuật toán online có thể dùng `O(N)` bộ nhớ nếu cần lưu toàn bộ lịch sử. Nó vẫn không được nhìn thấy phần đầu vào chưa đến.

Do đó, không thể suy ra:

- Bộ nhớ nhỏ ⇒ online.
- Bộ nhớ lớn ⇒ offline.
- Một lượt đọc ⇒ nhất thiết phải quyết định ngay.
- Có thể lưu lịch sử ⇒ biết trước tương lai.

Các kết luận này nhầm lẫn hai trục độc lập.

## 16. Ma trận ví dụ bốn trường hợp

| Trường hợp | Ví dụ | Thông tin tương lai | Khả năng lưu |
| --- | --- | --- | --- |
| Online + lưu đầy đủ | Gán việc khi đến, đồng thời ghi toàn bộ lịch sử vào đĩa | Không biết yêu cầu chưa đến | Có thể lưu toàn bộ quá khứ |
| Online + bộ nhớ nhỏ | Reservoir sampling hoặc thuật toán streaming một lượt | Không biết phần còn lại của luồng | Chỉ giữ mẫu/trạng thái tóm tắt |
| Offline + lưu đầy đủ | Sắp xếp và tối ưu lịch khi toàn bộ đầu vào nằm trong RAM | Biết toàn bộ đầu vào | Có thể giữ toàn bộ dữ liệu |
| Offline + RAM giới hạn | External merge sort trên tệp lớn | Biết toàn bộ tệp | RAM nhỏ, dữ liệu nằm trên đĩa |

Các ví dụ này cho thấy online/offline và lưu trữ đầy đủ/hạn chế là hai lựa chọn riêng. Một hệ thống thực tế còn có thể nằm giữa các ô, chẳng hạn biết trước một phần tương lai hoặc dùng bộ nhớ ngoài có giới hạn.

## 17. Phân tích thời gian và bộ nhớ cho thuật toán online

Khi phân tích một thuật toán online, cần tách ít nhất ba đại lượng:

- `T(n)`: tổng thời gian xử lý `n` yêu cầu.
- `S(n)`: bộ nhớ làm việc hoặc kích thước trạng thái được giữ.
- `C(σ)`: chi phí quyết định trên chuỗi yêu cầu `σ`, dùng trong competitive analysis.

Ví dụ reservoir sampling với mẫu kích thước `k`:

\[
T(n)=O(n),\qquad S(n)=O(k).
\]

Ví dụ online scheduling có lưu lịch sử:

\[
S(n)=O(n)
\]

nếu giữ toàn bộ yêu cầu; nhưng quyết định cho từng việc vẫn phải dựa trên tiền tố đã đến.

Competitive ratio là một đại lượng khác: nó so sánh tổng chi phí với offline optimum, không phải số byte bộ nhớ.

## 18. Online với dự báo hoặc lookahead

Một số mô hình cho phép thuật toán online biết trước một phần tương lai, gọi là `lookahead`.

Ví dụ, tại thời điểm `t`, thuật toán có thể nhìn thấy thêm `ℓ` yêu cầu tiếp theo nhưng chưa biết phần còn lại. Khi `ℓ=0`, ta có mô hình online cơ bản. Khi `ℓ` đủ lớn để thấy toàn bộ phần còn lại, thuật toán có thông tin tương đương offline cho chuỗi đó.

Lookahead không phải là lưu trữ. Nó là quyền quan sát một phần tương lai. Một thuật toán có thể có bộ nhớ lớn nhưng `lookahead=0`, hoặc bộ nhớ nhỏ nhưng được cung cấp một cửa sổ lookahead.

Khi phát biểu bảo đảm, cần ghi rõ độ dài lookahead, cách dự báo được tạo và liệu dự báo có chính xác hay có sai số.

## 19. Cách chọn mô hình phù hợp với bài toán

Trước khi chọn thuật toán, hãy xác định:

1. Đầu vào đến một lần hay từng phần theo thời gian?
2. Quyết định phải được đưa ra ngay khi dữ liệu đến hay có thể trì hoãn?
3. Quyết định có thể được sửa sau khi nhận thêm dữ liệu không?
4. Thuật toán có được lưu toàn bộ lịch sử không?
5. Bộ nhớ làm việc tối đa là bao nhiêu bit hoặc từ?
6. Có được đọc lại dữ liệu đã lưu không; nếu có, tối đa bao nhiêu lượt?
7. Có biết trước kích thước đầu vào hoặc một phần tương lai không?
8. Mục tiêu là tối ưu worst-case, kỳ vọng hay competitive ratio?
9. Adversary được phép quan sát những gì?
10. Kết quả cần xuất ngay hay chỉ cần sau khi luồng kết thúc?

```mermaid
flowchart TD
    A[Đầu vào đến theo cách nào?] --> B{Quyết định trước khi biết toàn bộ?}
    B -->|Có| C[Online]
    B -->|Không| D[Offline]
    C --> E{Lưu được toàn bộ lịch sử?}
    D --> F{RAM đủ chứa toàn bộ?}
    E -->|Có| G[Online với lưu trữ đầy đủ]
    E -->|Không| H[Online với bộ nhớ hạn chế / streaming]
    F -->|Có| I[Offline với lưu trữ đầy đủ]
    F -->|Không| J[Offline với RAM giới hạn / external memory]
```

## 20. Những lỗi thường gặp

- **Đồng nhất online với streaming:** online chỉ giới hạn thông tin tương lai; streaming thường thêm giới hạn bộ nhớ và số lượt.
- **Cho rằng online không được lưu lịch sử:** thuật toán có thể ghi toàn bộ quá khứ vào RAM hoặc đĩa.
- **Cho rằng offline cần RAM vô hạn:** thuật toán offline có thể dùng bộ nhớ ngoài và xử lý nhiều lượt.
- **Cho rằng bộ nhớ nhỏ đồng nghĩa với online:** bộ nhớ và thời điểm quyết định là hai thuộc tính riêng.
- **Cho rằng lưu được dữ liệu sẽ biết tương lai:** lưu trữ chỉ giữ thông tin đã nhận.
- **Nhầm số lượt đọc với thời điểm quyết định:** thuật toán streaming một lượt có thể chỉ xuất kết quả sau khi đọc hết luồng.
- **Dùng competitive ratio mà không nêu OPT:** phải so sánh trên cùng chuỗi yêu cầu và cùng mô hình chi phí.
- **Bỏ qua adversary:** bảo đảm cho thuật toán ngẫu nhiên phụ thuộc loại adversary.
- **Coi dự báo là thông tin chắc chắn:** lookahead và prediction cần được mô hình hóa riêng.
- **Chỉ báo cáo thời gian:** thuật toán online và streaming cần nêu thêm bộ nhớ, số lượt và chính sách lưu trữ.

## 21. Danh sách kiểm tra

Khi mô tả một thuật toán trực tuyến, hãy tự hỏi:

- Thuật toán có nhìn thấy toàn bộ đầu vào trước khi quyết định không?
- Quyết định được đưa ra ở thời điểm nào?
- Quyết định có thể thay đổi sau đó không?
- Thuật toán có lưu toàn bộ dữ liệu đã nhận không?
- Bộ nhớ làm việc là `O(1)`, `O(k)`, `O(n)` hay một giới hạn bit cụ thể?
- Có được phép đọc lại dữ liệu đã lưu không?
- Thuật toán đi qua luồng một lượt hay nhiều lượt?
- Có lookahead hoặc dự báo không?
- Đang dùng worst-case, expected cost hay competitive ratio?
- Đối thủ được phép chọn đầu vào hoặc quan sát ngẫu nhiên ở mức nào?
- Đã phân biệt chi phí thời gian với khả năng lưu trữ chưa?

Online mô tả việc thuật toán phải quyết định khi chưa biết dữ liệu tương lai; khả năng lưu trữ mô tả lượng dữ liệu quá khứ mà nó có thể giữ và đọc lại. Một thuật toán online vẫn có thể lưu toàn bộ lịch sử, còn thuật toán offline vẫn có thể bị giới hạn RAM và phải xử lý dữ liệu trên đĩa. Streaming là một mô hình hẹp hơn, thường giới hạn bộ nhớ và số lượt đọc. Khi phân tích, cần nêu riêng thời điểm quyết định, bộ nhớ, số lượt, khả năng lookahead và tiêu chí cạnh tranh với lời giải offline.
