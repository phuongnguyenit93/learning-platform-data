# Chứng minh tương đương theo hai chiều

Trong module **Computer Science Mathematical Foundations**, chứng minh toán học giúp xác nhận một kết luận luôn đúng dựa trên các giả thiết. Một kỹ năng quan trọng là chứng minh hai mệnh đề tương đương. Khi nói `P` khi và chỉ khi `Q`, ta phải xác nhận cả hai hướng: `P` đủ để suy ra `Q`, đồng thời `P` cũng cần thiết để `Q` đúng. Vì vậy, chứng minh tương đương luôn gồm hai phép kéo theo độc lập.

## 1. Ý nghĩa của tương đương logic

Cho `P` và `Q` là hai mệnh đề trên cùng miền xác định và cùng hệ giả thiết nền. Ký hiệu:

```text
P ⇔ Q
```

đọc là “P khi và chỉ khi Q”. Theo định nghĩa:

```text
P ⇔ Q  ≡  (P ⇒ Q) ∧ (Q ⇒ P)
```

Điều này có nghĩa hai mệnh đề có cùng giá trị chân lý trong mọi trường hợp thuộc phạm vi đang xét. Khi `P` đúng thì `Q` phải đúng; khi `Q` đúng thì `P` cũng phải đúng.

Ta thường gọi:

- `P ⇒ Q` là chiều thuận nếu ta chọn `P` làm giả thiết và `Q` làm kết luận.
- `Q ⇒ P` là chiều đảo theo cách viết ban đầu.

Tên gọi “thuận” và “đảo” chỉ mô tả thứ tự trình bày. Điều quan trọng là phải chứng minh đủ hai chiều, và mỗi chiều phải có lập luận riêng.

## 2. Quan hệ với điều kiện cần và điều kiện đủ

Trong phát biểu `P ⇔ Q`, mỗi mệnh đề vừa là điều kiện cần, vừa là điều kiện đủ cho mệnh đề còn lại:

| Chiều | Cách diễn đạt | Vai trò của điều kiện |
|---|---|---|
| `P ⇒ Q` | Nếu `P` thì `Q` | `P` là điều kiện đủ để có `Q`; `Q` là điều kiện cần cho `P` |
| `Q ⇒ P` | Nếu `Q` thì `P` | `Q` là điều kiện đủ để có `P`; `P` là điều kiện cần cho `Q` |

Ví dụ, với số nguyên `n`:

```text
n chẵn  ⇔  tồn tại k ∈ ℤ sao cho n = 2k
```

Vế phải là cách diễn đạt theo định nghĩa của số chẵn. Để chứng minh tương đương, ta vẫn cần chỉ ra cả hai hướng:

1. Nếu `n` chẵn thì có một số nguyên `k` sao cho `n = 2k`.
2. Nếu có một số nguyên `k` sao cho `n = 2k` thì `n` chia hết cho `2`, nên `n` chẵn.

Không thể kết luận tương đương chỉ từ một hướng kéo theo. Nếu mới chứng minh `P ⇒ Q`, ta chỉ biết `P` đủ cho `Q`; có thể còn trường hợp `Q` đúng trong khi `P` sai.

## 3. Khuôn mẫu chứng minh hai chiều

Khi cần chứng minh `P ⇔ Q`, hãy tách bài toán thành hai phần rõ ràng:

```text
Chứng minh P ⇔ Q

Chiều 1: P ⇒ Q
Giả sử P đúng.
... suy luận từ giả thiết P ...
Kết luận Q đúng.

Chiều 2: Q ⇒ P
Giả sử Q đúng.
... suy luận từ giả thiết Q ...
Kết luận P đúng.

Vậy P ⇔ Q.
```

Trong mỗi chiều:

- Ghi rõ giả thiết đang được sử dụng.
- Chỉ dùng định nghĩa, định lý đã biết và các giả thiết được phép.
- Không đưa kết luận của chính chiều đó vào làm giả thiết.
- Kiểm tra miền xác định của biến và các điều kiện đi kèm.
- Kết thúc bằng đúng kết luận cần chứng minh của chiều đó.

Hai chiều có thể dùng những kỹ thuật khác nhau. Một chiều có thể chứng minh trực tiếp, chiều còn lại có thể thuận tiện hơn khi dùng phản đảo hoặc phản chứng. Không cần ép hai phần có cùng cách trình bày.

## 4. Ví dụ 1: Số nguyên chẵn khi và chỉ khi bình phương chẵn

Ta chứng minh với mọi số nguyên `n`:

```text
n chẵn  ⇔  n² chẵn
```

**Chiều 1: Nếu `n` chẵn thì `n²` chẵn.**

Vì `n` chẵn, tồn tại `k ∈ ℤ` sao cho `n = 2k`. Khi đó:

```text
n² = (2k)²
   = 4k²
   = 2(2k²)
```

Do `2k²` là số nguyên, `n²` chia hết cho `2`; vậy `n²` chẵn.

**Chiều 2: Nếu `n²` chẵn thì `n` chẵn.**

Ta chứng minh bằng phản đảo. Phản đảo của “nếu `n²` chẵn thì `n` chẵn” là “nếu `n` không chẵn thì `n²` không chẵn”. Với số nguyên, không chẵn có nghĩa là lẻ.

Giả sử `n` lẻ. Khi đó tồn tại `k ∈ ℤ` sao cho `n = 2k + 1`. Bình phương hai vế:

```text
n² = (2k + 1)²
   = 4k² + 4k + 1
   = 2(2k² + 2k) + 1
```

Vì `2k² + 2k` là số nguyên, `n²` có dạng `2m + 1`, nên `n²` lẻ. Ta đã chứng minh phản đảo, do đó chiều `n²` chẵn `⇒` `n` chẵn cũng đúng.

Hai chiều đều đúng, vậy `n` chẵn khi và chỉ khi `n²` chẵn.

## 5. Ví dụ 2: Tập hợp bằng nhau khi và chỉ khi bao hàm hai chiều

Với hai tập hợp bất kỳ `A` và `B`, ta có:

```text
A = B  ⇔  (A ⊆ B và B ⊆ A)
```

**Chiều 1: Nếu `A = B` thì `A ⊆ B` và `B ⊆ A`.**

Nếu hai tập bằng nhau, chúng có cùng phần tử. Do đó mọi phần tử của `A` đều thuộc `B`, và mọi phần tử của `B` đều thuộc `A`. Hai quan hệ bao hàm đều đúng.

**Chiều 2: Nếu `A ⊆ B` và `B ⊆ A` thì `A = B`.**

Lấy một phần tử tùy ý `x`. Nếu `x ∈ A` thì từ `A ⊆ B` suy ra `x ∈ B`. Ngược lại, nếu `x ∈ B` thì từ `B ⊆ A` suy ra `x ∈ A`. Vì vậy:

```text
∀x, (x ∈ A ⇔ x ∈ B)
```

Hai tập có chính xác cùng phần tử, nên `A = B`.

Ví dụ này cho thấy chứng minh hai chiều thường xuất hiện ngay trong định nghĩa và là công cụ cơ bản khi chứng minh các đẳng thức tập hợp.

## 6. Ví dụ 3: Chia hết cho 6 khi và chỉ khi chia hết cho 2 và 3

Với số nguyên `n`, chứng minh:

```text
6 | n  ⇔  (2 | n và 3 | n)
```

Ở đây, `a | n` nghĩa là tồn tại số nguyên `k` sao cho `n = ak`.

**Chiều 1: Nếu `6 | n` thì `2 | n` và `3 | n`.**

Vì `6 | n`, tồn tại `k ∈ ℤ` sao cho `n = 6k`. Ta viết:

```text
n = 2(3k) = 3(2k)
```

`3k` và `2k` đều là số nguyên, nên `n` chia hết cho cả `2` và `3`.

**Chiều 2: Nếu `2 | n` và `3 | n` thì `6 | n`.**

Vì `2 | n`, tồn tại `k ∈ ℤ` sao cho `n = 2k`. Đồng thời `3 | n`, nên `3 | 2k`. Do `gcd(2, 3) = 1`, theo tính chất Euclid, từ `3 | 2k` suy ra `3 | k`. Vì vậy tồn tại `m ∈ ℤ` sao cho `k = 3m`. Thay vào:

```text
n = 2k
  = 2(3m)
  = 6m
```

Do đó `6 | n`. Hai chiều đã được chứng minh, nên mệnh đề tương đương đúng. Điều kiện `gcd(2, 3) = 1` là lý do phép chia hết cho cả hai số nguyên tố cùng nhau có thể kết hợp thành chia hết cho tích của chúng.

## 7. Chọn kỹ thuật phù hợp cho từng chiều

Không phải chiều nào cũng dễ chứng minh trực tiếp. Có thể chọn phương pháp dựa trên dạng của giả thiết và kết luận.

| Kỹ thuật | Cách dùng | Khi nào hữu ích |
|---|---|---|
| Chứng minh trực tiếp | Giả sử vế trái đúng rồi biến đổi đến vế phải | Khi định nghĩa hoặc phép biến đổi dẫn đến kết luận tự nhiên |
| Phản đảo | Thay `P ⇒ Q` bằng `¬Q ⇒ ¬P` | Khi giả sử phủ định kết luận giúp suy ra phủ định giả thiết dễ hơn |
| Phản chứng | Giả sử kết luận sai rồi dẫn đến mâu thuẫn | Khi phủ định kết luận tạo ra cấu trúc dễ khai thác |
| Dựa vào định nghĩa | Khai triển hai vế theo định nghĩa chính xác | Khi một hoặc cả hai vế là cách mô tả khác nhau của cùng khái niệm |

Ví dụ ở phần số chẵn dùng chứng minh trực tiếp cho chiều thuận và phản đảo cho chiều còn lại. Cách làm này hoàn toàn hợp lệ vì phản đảo tương đương logic với mệnh đề kéo theo ban đầu.

### Phân biệt phản đảo và mệnh đề đảo

Với mệnh đề `P ⇒ Q`:

- Mệnh đề đảo là `Q ⇒ P`; nó không luôn tương đương với mệnh đề ban đầu.
- Mệnh đề phản đảo là `¬Q ⇒ ¬P`; nó luôn tương đương với mệnh đề ban đầu.

Muốn chứng minh `P ⇔ Q`, ta phải chứng minh `P ⇒ Q` và `Q ⇒ P`. Chứng minh phản đảo có thể thay thế một trong hai chiều, nhưng chứng minh mệnh đề đảo không tự động hoàn thành chiều còn lại.

## 8. Dùng bảng chân trị để kiểm tra tương đương

Với các mệnh đề logic hữu hạn, bảng chân trị có thể xác nhận hai chiều cùng đúng. Ta lập cột `P`, `Q` và `P ⇔ Q`:

| `P` | `Q` | `P ⇒ Q` | `Q ⇒ P` | `P ⇔ Q` |
|---|---|---|---|---|
| T | T | T | T | T |
| T | F | F | T | F |
| F | T | T | F | F |
| F | F | T | T | T |

`P ⇔ Q` đúng khi hai mệnh đề có cùng giá trị chân lý. Bảng cũng cho thấy nếu chỉ có `P ⇒ Q`, ta vẫn có thể gặp trường hợp `P` sai và `Q` đúng; trường hợp đó làm chiều ngược `Q ⇒ P` sai.

Bảng chân trị là cách kiểm tra ngữ nghĩa của biểu thức logic, nhưng với định lý toán học trên miền vô hạn, ta thường cần một chứng minh tổng quát dựa trên định nghĩa và các tính chất toán học.

## 9. Ứng dụng trong khoa học máy tính

**Đặc tả điều kiện hợp lệ.** Giả sử `i` là chỉ số nguyên của mảng có độ dài `n`. Điều kiện chỉ số hợp lệ được mô tả chính xác bằng:

```text
ValidIndex(i, n)  ⇔  (i ∈ ℤ và 0 ≤ i < n)
```

Chiều thuận: nếu chỉ số hợp lệ thì nó phải là số nguyên, không âm và nhỏ hơn độ dài mảng. Chiều ngược: nếu `i` là số nguyên và `0 ≤ i < n`, nó nằm trong miền chỉ số hợp lệ. Hai chiều bảo đảm đặc tả vừa đủ chặt, không loại nhầm giá trị hợp lệ và không nhận giá trị ngoài phạm vi.

**Chứng minh tính đúng của phép biến đổi.** Khi tối ưu một biểu thức Boolean hoặc thay một thuật toán bằng phiên bản khác, ta thường cần chứng minh đầu ra tương đương theo định nghĩa. Chứng minh hai chiều cho thấy mỗi kết quả được phiên bản này chấp nhận cũng được phiên bản kia chấp nhận, và ngược lại.

**Định nghĩa một cấu trúc dữ liệu.** Một phần tử thuộc giao hai tập khi và chỉ khi nó thuộc cả hai tập:

```text
x ∈ A ∩ B  ⇔  (x ∈ A và x ∈ B)
```

Chứng minh hai chiều làm rõ cả yêu cầu cần có và điều kiện đủ để một phần tử được xem là thuộc giao.

**Kiểm thử dựa trên đặc tả.** Khi đặc tả nói `P ⇔ Q`, có thể thiết kế kiểm thử cho cả hai hướng: trường hợp `P` đúng phải dẫn đến `Q` đúng, và mọi trường hợp `Q` đúng cũng phải thỏa `P`. Kiểm thử hữu ích để phát hiện lỗi triển khai, còn chứng minh toán học cung cấp bảo đảm cho toàn bộ miền đã nêu.

## 10. Những lỗi thường gặp

1. **Chỉ chứng minh một chiều:** từ `P ⇒ Q` kết luận `P ⇔ Q`. Cần chứng minh thêm `Q ⇒ P`.
2. **Dùng kết luận làm giả thiết:** trong chiều `P ⇒ Q`, không được giả sử `Q` đúng nếu chưa chứng minh được điều đó.
3. **Không nêu miền xác định:** kết luận có thể đúng với số nguyên nhưng sai với số thực hoặc tập đối tượng khác.
4. **Nhầm mệnh đề đảo với phản đảo:** phản đảo tương đương với kéo theo ban đầu; mệnh đề đảo thì không nhất thiết.
5. **Bỏ qua điều kiện phụ:** trong ví dụ chia hết cho tích, phải kiểm tra tính nguyên tố cùng nhau hoặc sử dụng điều kiện phù hợp; không phải cứ chia hết cho từng thừa số là luôn chia hết cho tích.
6. **Viết “vậy tương đương” khi hai phần chưa đủ:** sau khi trình bày, hãy kiểm tra có kết luận rõ ràng của cả hai chiều hay không.
7. **Dựa vào nhiều ví dụ số:** các ví dụ chỉ minh họa; muốn chứng minh cho mọi phần tử của miền vô hạn, cần lập luận tổng quát.

## 11. Quy trình tự kiểm tra một chứng minh tương đương

Trước khi hoàn tất, hãy tự hỏi:

- Đã viết rõ hai chiều kéo theo chưa?
- Mỗi chiều có giả thiết và kết luận riêng chưa?
- Có dùng đúng miền xác định và điều kiện phụ không?
- Các phép biến đổi có giữ nguyên tương đương không?
- Nếu dùng phản đảo hoặc phản chứng, đã chỉ ra mệnh đề tương đương được dùng chưa?
- Kết luận cuối cùng có dựa trên cả hai chiều không?

## 12. Tự kiểm tra

1. Muốn chứng minh `P ⇔ Q`, cần chứng minh những mệnh đề nào? Đáp án: `P ⇒ Q` và `Q ⇒ P`.
2. Nếu chỉ chứng minh `P ⇒ Q`, ta biết gì? `P` là điều kiện đủ cho `Q`, nhưng chưa biết `P` có cần cho `Q` hay không.
3. Mệnh đề nào tương đương với `P ⇒ Q`: `Q ⇒ P` hay `¬Q ⇒ ¬P`? Đáp án: phản đảo `¬Q ⇒ ¬P`.
4. Vì sao cần kiểm tra `gcd(2, 3) = 1` trong chứng minh chia hết cho `6`? Vì tính nguyên tố cùng nhau cho phép suy ra từ `3 | 2k` rằng `3 | k`.
5. Trong chứng minh hai tập bằng nhau, hai chiều bao hàm tương ứng với điều gì? Mọi phần tử của `A` thuộc `B`, và mọi phần tử của `B` thuộc `A`.
6. Bảng chân trị chứng minh `P ⇔ Q` đúng ở những trường hợp nào? Khi `P` và `Q` cùng đúng hoặc cùng sai.

Chứng minh tương đương là một cấu trúc lập luận có hai hướng rõ ràng. Hãy tách hai chiều, chọn kỹ thuật phù hợp cho từng chiều và chỉ kết luận tương đương sau khi cả hai đều hoàn tất. Cách làm này giúp các định nghĩa, định lý và đặc tả trong khoa học máy tính được diễn đạt chính xác.
