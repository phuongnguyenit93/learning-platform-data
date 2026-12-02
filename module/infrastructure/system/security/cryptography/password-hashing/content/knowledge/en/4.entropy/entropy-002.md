# Độ dài và không gian tìm kiếm

Mật khẩu dài có thường khó đoán hơn mật khẩu ngắn không? **Có, khi các ký tự được chọn ngẫu nhiên và độc lập từ cùng một bộ ký tự.** Tuy nhiên, một chuỗi dài do con người nghĩ ra vẫn có thể dễ đoán nếu nó là câu quen thuộc, tên riêng, mẫu bàn phím hoặc một mật khẩu cũ chỉ được nối thêm năm hiện tại. Vì vậy, muốn đánh giá sức chống dò đoán của mật khẩu, chúng ta cần hiểu cả **độ dài**, **không gian tìm kiếm** và **cách sinh mật khẩu**.

Bài học thuộc chương **Entropy** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module hướng đến việc lưu và xác minh mật khẩu an toàn trước tấn công dò đoán ngoại tuyến, phân biệt password hashing với mã hóa có thể giải mã, đánh giá Argon2id, bcrypt, scrypt, PBKDF2, sử dụng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Kiến thức trong bài giúp trả lời một câu hỏi quan trọng: *Một mật khẩu cung cấp bao nhiêu khả năng cần thử, và password hashing làm thay đổi chi phí thử đoán như thế nào?*

## 1. Độ dài, bộ ký tự và không gian tìm kiếm

**Độ dài** (`L`) là số vị trí ký tự trong mật khẩu. **Bộ ký tự** (*alphabet*) là tập các ký tự được phép xuất hiện ở mỗi vị trí, có kích thước `A`. **Không gian tìm kiếm** (*search space*) là tổng số chuỗi ứng viên có thể được tạo theo quy tắc đó.

Nếu mỗi vị trí được chọn **độc lập, ngẫu nhiên và đồng đều** từ cùng một bộ `A` ký tự, và mật khẩu luôn dài đúng `L` ký tự, thì:

```text
N = A^L

N : số mật khẩu khác nhau có thể được tạo
A : số ký tự có thể chọn ở mỗi vị trí
L : số vị trí ký tự
```

Ví dụ, một mã PIN gồm sáu chữ số, cho phép chữ số 0 ở đầu và mỗi chữ số được chọn ngẫu nhiên, có `10^6 = 1.000.000` khả năng. Một mật khẩu tám ký tự thường `a–z`, nếu các ký tự được chọn ngẫu nhiên, có `26^8 = 208.827.064.576` khả năng.

Công thức `A^L` **không** tự động áp dụng cho mật khẩu mà con người tự nghĩ ra. Nó đếm số chuỗi *có thể tạo*, không chứng minh rằng người dùng đã chọn đều từ tất cả các chuỗi ấy. Nếu người dùng luôn chọn từ một tập nhỏ các mẫu quen thuộc, tập ứng viên thực tế của kẻ tấn công có thể nhỏ hơn rất nhiều.

Khi độ dài được phép thay đổi từ `L_min` đến `L_max`, với cùng alphabet và giả định không có quy tắc bổ sung, tổng số chuỗi là:

```text
N = A^L_min + A^(L_min + 1) + ... + A^L_max
```

Ví dụ các PIN chỉ dùng chữ số, dài từ 4 đến 6 chữ số và cho phép số 0 ở đầu: `10^4 + 10^5 + 10^6 = 1.110.000` chuỗi. Đây là **đếm số khả năng**, chưa phải một đánh giá entropy của thói quen chọn PIN của người dùng.

## 2. Quy đổi không gian tìm kiếm sang bit entropy

Đối với biến ngẫu nhiên có `N` kết quả **đều xác suất**, entropy bằng `log2(N)` bit. Với cách sinh ký tự độc lập, ngẫu nhiên và đồng đều ở trên:

```text
H = log2(N) = L × log2(A)   (bit)

Tăng thêm 1 ký tự:
  Số khả năng tăng A lần.
  Entropy tăng log2(A) bit.
```

Bit entropy là cách đo **độ khó dự đoán của quá trình sinh bí mật**, không phải số bit vật lý trong chuỗi UTF-8, không phải kích thước hash và cũng không phải “điểm mạnh” mà ta có thể suy ra chính xác chỉ bằng nhìn một mật khẩu bất kỳ.

| Cách sinh bí mật | Không gian tìm kiếm `N` | Entropy lý thuyết `H` |
| --- | ---: | ---: |
| PIN 6 chữ số, chọn đều và độc lập | `10^6 = 1.000.000` | ≈ **19,9 bit** |
| 8 chữ thường `a–z`, chọn đều | `26^8 ≈ 2,09 × 10^11` | ≈ **37,6 bit** |
| 12 ký tự từ 62 chữ/số, chọn đều | `62^12 ≈ 3,23 × 10^21` | ≈ **71,5 bit** |
| 5 từ chọn độc lập từ danh sách 7.776 từ | `7.776^5 ≈ 2,84 × 10^19` | ≈ **64,6 bit** |
| 20 ký tự chọn độc lập từ 64 ký hiệu | `64^20 = 2^120` | **120 bit** |

Các con số trong bảng là **giới hạn của mô hình sinh ngẫu nhiên đã nêu**. Chúng không phải ước lượng cho các mật khẩu người dùng tự đặt như `NguyenVanA2026!` hay một câu tiếng Việt tự nghĩ. Bảng cũng không hàm ý có thể đạt cùng tốc độ thử đoán đối với mọi thuật toán hash.

### Điều gì xảy ra khi tăng độ dài?

Giả sử cùng bộ 62 ký tự gồm chữ thường, chữ hoa và chữ số:

- Từ 11 lên 12 ký tự, số chuỗi tăng **62 lần**.
- Mỗi ký tự ngẫu nhiên bổ sung tăng khoảng **5,95 bit**.
- Từ 12 lên 16 ký tự, số khả năng tăng `62^4` lần, tức khoảng **14,8 triệu lần**.

Với giả định ngẫu nhiên, tăng độ dài làm không gian tìm kiếm lớn theo **hàm mũ**, chứ không tăng tuyến tính. Đây là lý do độ dài có ảnh hưởng mạnh. Nhưng nếu việc thêm ký tự chỉ là nối `1234` hoặc `!2026` theo thói quen phổ biến, không thể coi bốn ký tự bổ sung đó đã được chọn độc lập và đồng đều.

## 3. Không gian tìm kiếm không đồng nhất với sức chống đoán thực tế

Kẻ tấn công thường **không** thử mọi chuỗi theo thứ tự bảng chữ cái. Khi đoán mật khẩu do con người đặt, họ có thể ưu tiên ứng viên thường gặp, biến thể ngôn ngữ, mẫu bàn phím, các chuỗi xuất hiện trong những vụ rò rỉ trước đây và những quy luật mà người dùng hay áp dụng.

Hãy so sánh:

| Mật khẩu hoặc cách tạo | Nhận xét |
| --- | --- |
| Một chuỗi 16 ký tự sinh bằng bộ tạo số ngẫu nhiên mật mã từ alphabet đã biết | Có thể tính entropy theo mô hình chọn đều, độc lập |
| Một chuỗi dài chứa tên người dùng và năm sinh | Các phần có cấu trúc dễ dự đoán; không được dùng công thức `A^L` để khẳng định entropy tương ứng |
| Một cụm gồm 5 từ được **rút ngẫu nhiên độc lập** từ danh sách 7.776 từ | Mô hình có `7.776^5` khả năng; nếu chọn đều thì khoảng 64,6 bit |
| Một câu có nghĩa do người dùng tự đặt | Có thể rất dài nhưng chịu quy luật ngôn ngữ; không thể áp dụng trực tiếp `W^k` nếu các từ không được rút ngẫu nhiên |
| Một mật khẩu duy nhất được tái sử dụng ở nhiều dịch vụ | Dù khó đoán, có thể bị lộ ở một dịch vụ và dùng để đăng nhập dịch vụ khác mà không cần đoán |

Về mặt thống kê, entropy phụ thuộc **phân phối xác suất** của nguồn sinh mật khẩu. Với kết quả không đồng đều, công thức entropy Shannon là:

```text
H(X) = - Σ p(x) × log2(p(x))

p(x) : xác suất nguồn sinh ra mật khẩu x
```

Đối với việc đoán các mật khẩu nhiều khả năng nhất trước, còn cần xem xét xác suất của từng ứng viên và **xác suất thành công sau một ngân sách số lần thử**, chứ không chỉ một con số entropy trung bình. Một khái niệm khác là *min-entropy* `H∞ = −log2(max p(x))`, phản ánh kết quả có xác suất lớn nhất. Không nên diễn giải entropy Shannon hoặc min-entropy như một phép đo chính xác có thể suy ra từ một chuỗi mật khẩu đơn lẻ do người dùng tự nghĩ ra.

**Kết luận thực hành:** để gán mức entropy theo `A^L` hoặc `W^k`, phải biết **quy trình sinh** đã chọn đều và độc lập. Những “bộ đo độ mạnh” chỉ dựa vào độ dài và số nhóm ký tự có thể đánh giá quá cao các mật khẩu có cấu trúc.

## 4. Số lần thử và xác suất đoán đúng

Giả sử một mật khẩu được chọn đều từ `N` khả năng, kẻ tấn công thử `q` ứng viên **khác nhau**. Nếu không có thông tin bổ sung về lựa chọn của người dùng:

```text
P(đoán đúng sau q lần thử) = min(q / N, 1)

Số lần thử tối đa để bao phủ mọi khả năng: N
Số lần thử trung bình để tìm đúng (nếu duyệt hết khi cần): (N + 1) / 2
```

Với PIN sáu chữ số được chọn đều, nếu thử được 1.000 PIN **khác nhau**, xác suất gặp đúng là `1.000 / 1.000.000 = 0,1%`. Muốn thử hết cần một triệu ứng viên, nhưng hệ thống thực tế phải hạn chế những lượt thử qua giao diện đăng nhập để tránh điều đó xảy ra.

Đối với mật khẩu **không được chọn đều**, công thức `q/N` có thể không phản ánh thực tế. Kẻ tấn công đoán các mật khẩu phổ biến trước có thể đạt xác suất thành công cao hơn rất nhiều sau cùng số lần thử. Nếu họ có dữ liệu rò rỉ trước đó hoặc biết các quy tắc đặt mật khẩu trong tổ chức, thứ tự ứng viên cũng có thể tốt hơn phép thử ngẫu nhiên.

### Tốc độ thử là biến số khác với entropy

Không gian tìm kiếm cho biết **bao nhiêu ứng viên có thể tồn tại**. Tốc độ thử cho biết **mỗi giây có thể kiểm tra bao nhiêu ứng viên** trong một môi trường cụ thể. Nếu chỉ để minh họa và giả sử tốc độ ổn định `r` lần thử/giây:

```text
Thời gian duyệt hết N ứng viên ≈ N / r (giây)
Thời gian trung bình nếu mật khẩu được chọn đều ≈ (N + 1) / (2r)
```

Ví dụ giả định: một triệu ứng viên với `r = 1.000` phép kiểm tra/giây cần khoảng **1.000 giây** để duyệt hết, trung bình khoảng **500 giây** để tìm ra một giá trị được chọn đều. Đây chỉ là bài toán số học; **1.000 phép/giây không phải tốc độ mặc định của Argon2id, bcrypt, scrypt, PBKDF2 hay của bất kỳ phần cứng cụ thể nào**.

Khi xem xét hệ thống thật, không thể đưa ra thời gian crack chỉ từ độ dài mật khẩu. Phải biết thuật toán lưu mật khẩu, tham số chi phí, phần cứng, số mục tiêu, ngân sách và chiến lược đoán của đối tượng tấn công.

## 5. Online và offline: cùng entropy nhưng khác chi phí tấn công

```mermaid
flowchart TD
    A[Đối tượng muốn đoán mật khẩu] --> B{Có lấy được verifier lưu trữ không?}
    B -->|Không| C[Thử qua API đăng nhập]
    C --> D[Rate limiting, MFA, phát hiện bất thường]
    B -->|Có| E[Thử ứng viên ngoại tuyến trên phần cứng riêng]
    E --> F[Hash theo salt, thuật toán và cost đã lưu]
    F --> G{Kết quả trùng verifier?}
    G -->|Không| E
    G -->|Có| H[Ứng viên đoán đúng]
```

- **Tấn công trực tuyến (online):** ứng viên được gửi tới ứng dụng. Máy chủ có thể áp dụng giới hạn tốc độ, theo dõi hành vi bất thường và xác thực đa yếu tố. Những biện pháp này giới hạn hoặc làm giảm giá trị của việc thử mật khẩu trên đường đăng nhập.
- **Tấn công ngoại tuyến (offline):** khi hash, salt và tham số đã bị sao chép, đối tượng tấn công có thể tự kiểm tra ứng viên. Rate limiting của API không kiểm soát được số phép tính trên máy của họ.

Nếu cơ sở dữ liệu lưu mật khẩu rõ, không cần đoán. Nếu chỉ lưu hash nhanh như `SHA-256(password)`, mỗi lần thử có thể rẻ, nhất là khi không có salt. Với password hashing chuyên dụng như **Argon2id, bcrypt, scrypt hoặc PBKDF2** ở tham số phù hợp, việc kiểm tra mỗi ứng viên phải tốn thêm tài nguyên.

Đây là quan hệ **hai yếu tố độc lập nhưng bổ trợ**:

1. **Entropy của mật khẩu** quyết định mức độ khó đoán của bí mật do cách chọn mật khẩu.
2. **Chi phí xác minh mỗi ứng viên** quyết định tài nguyên đối tượng tấn công phải bỏ ra khi đã có verifier.

Một mật khẩu dễ đoán vẫn dễ bị tìm ra nếu thử vài ứng viên đầu tiên, dù thuật toán hash chậm. Ngược lại, mật khẩu ngẫu nhiên có không gian rất lớn vẫn cần lưu bằng password hashing phù hợp vì không thể giả định dữ liệu lưu trữ sẽ không bao giờ bị sao chép.

## 6. Salt, pepper và work factor có làm entropy tăng không?

Ba khái niệm này thường bị trộn lẫn với độ mạnh của mật khẩu:

| Cơ chế | Thay đổi gì? | Có làm mật khẩu người dùng ngẫu nhiên hơn không? |
| --- | --- | --- |
| **Salt** riêng, ngẫu nhiên cho từng lần hash | Làm hash của các tài khoản khác nhau khó dùng chung kết quả đoán/tính sẵn; thường lưu công khai cùng verifier | **Không** |
| **Work factor** hoặc tham số bộ nhớ/thời gian | Tăng tài nguyên để tính và xác minh mỗi ứng viên | **Không** |
| **Pepper** bí mật được lưu riêng (tùy chọn) | Thêm rào cản nếu chỉ lộ DB mà không lộ bí mật phía máy chủ; cần quản lý khóa phù hợp | **Không** làm tăng entropy của mật khẩu gốc |
| **Bộ sinh mật khẩu ngẫu nhiên mật mã** | Chọn mật khẩu từ phân phối đã biết, có thể kiểm soát được entropy lý thuyết | **Có thể tạo nguồn bí mật khó dự đoán**, nếu chọn đều và độc lập |

Ví dụ hai tài khoản cùng chọn `123456`. Với hai salt ngẫu nhiên khác nhau, bản ghi hash thông thường khác nhau; điều này làm giảm khả năng tấn công bằng bảng tra cứu dùng chung. Tuy nhiên, `123456` vẫn là một trong các ứng viên mà người tấn công có thể thử sớm. **Không được cộng số bit của salt vào entropy của mật khẩu do người dùng chọn.**

Về lựa chọn password hashing:

- **Argon2id** cho phép điều chỉnh chi phí thời gian, bộ nhớ và độ song song; thường là lựa chọn ưu tiên cho hệ thống mới khi hạ tầng hỗ trợ.
- **scrypt** cũng dùng tham số bộ nhớ và tính toán để nâng chi phí thử đoán.
- **bcrypt** cung cấp cost factor, nhưng cần lưu ý giới hạn đầu vào thường **72 byte** và cách thư viện xử lý mật khẩu dài.
- **PBKDF2** dùng nhiều vòng tính toán và có thể được chọn khi có yêu cầu tương thích hoặc tuân thủ cụ thể.

Không thể so sánh chỉ bằng tên thuật toán hoặc một con số “lần thử mỗi giây” cố định. Các phép đo cần gắn với **tham số**, **phần cứng**, **phiên bản thư viện**, **lưu lượng hợp lệ** và ngân sách tài nguyên của ứng dụng. Chọn work factor quá cao cũng có thể làm dịch vụ đăng nhập cạn CPU hoặc bộ nhớ khi nhiều yêu cầu đến đồng thời.

## 7. Cụm mật khẩu ngẫu nhiên: tính entropy theo số từ

Không gian tìm kiếm không nhất thiết phải được tạo từ từng ký tự. Nếu sử dụng một danh sách có `W` từ **phân biệt**, rồi rút ngẫu nhiên độc lập `k` từ (cho phép lặp lại), ta có:

```text
N = W^k
H = k × log2(W) bit
```

Ví dụ khi danh sách chứa đúng **7.776 từ** và mỗi lượt chọn được thực hiện đồng đều bằng nguồn ngẫu nhiên mật mã:

| Số từ được rút ngẫu nhiên | Không gian tìm kiếm | Entropy |
| ---: | ---: | ---: |
| 4 từ | `7.776^4` | ≈ **51,7 bit** |
| 5 từ | `7.776^5` | ≈ **64,6 bit** |
| 6 từ | `7.776^6` | ≈ **77,5 bit** |

Cụm mật khẩu có thể dễ nhớ và dễ nhập hơn một chuỗi ký tự ngẫu nhiên cùng độ dài hiển thị, nhưng việc tính bit ở trên **chỉ đúng khi các từ thực sự được rút ngẫu nhiên**. Nếu người dùng tự viết một câu có nghĩa hoặc lấy tên bài hát, câu trích dẫn, dãy tên người thân, các từ không độc lập và không phân phối đều.

Khi triển khai, cần xác định cách biểu diễn cụm từ và dấu phân cách để trình xác thực xử lý nhất quán. Cho phép mật khẩu dài, hỗ trợ dán từ trình quản lý mật khẩu và kiểm tra giới hạn **byte sau khi mã hóa UTF-8** của thư viện hiện dùng. Không được tự động cắt bớt mật khẩu dài mà người dùng không biết; với bcrypt, giới hạn byte đầu vào cần được xử lý rõ ràng.

## 8. Thực hành sinh mật khẩu và tính entropy

Ví dụ Python sau dành cho việc **minh họa quá trình chọn ngẫu nhiên**, không phải một hàm lưu hoặc xác minh mật khẩu trên máy chủ. Thư viện chuẩn `secrets` dùng nguồn ngẫu nhiên thích hợp cho bí mật:

```python
import math
import secrets

# 26 chữ thường + 26 chữ hoa + 10 chữ số + 2 dấu = 64 ký hiệu khác nhau.
alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
length = 20

assert len(alphabet) == len(set(alphabet)) == 64

password = "".join(secrets.choice(alphabet) for _ in range(length))
search_space = len(alphabet) ** length
entropy_bits = length * math.log2(len(alphabet))

print("Số khả năng:", search_space)
print("Entropy theo mô hình:", entropy_bits, "bit")
# Trong ứng dụng thật, chỉ hiển thị mật khẩu qua kênh an toàn khi cần.
# Không ghi password vào log hay hệ thống analytics.
```

Ở đây **20 ký tự × 6 bit/ký tự = 120 bit**, vì bộ có `64 = 2^6` ký hiệu và mỗi vị trí được rút ngẫu nhiên độc lập. Điều đó không có nghĩa chuỗi nào dài 20 ký tự và trông giống như đầu ra trên cũng có 120 bit entropy: kết luận dựa vào **cách chương trình tạo ra chuỗi**, không chỉ hình dáng chuỗi.

Trong sản phẩm thật, ưu tiên chức năng tạo và lưu mật khẩu của một **password manager** đáng tin cậy. Ví dụ trên không có chức năng quản lý vòng đời, tự động điền, lưu trữ, đồng bộ hay chống rò rỉ mật khẩu; không nên đưa nguyên đoạn mã này thành một dịch vụ quản lý mật khẩu mà không đánh giá các yêu cầu đó.

### Bài toán so sánh: mật khẩu 12 ký tự và cụm 5 từ

Một bộ tạo mật khẩu cung cấp hai cách:

- **Phương án A:** 12 ký tự chọn ngẫu nhiên đều từ 62 ký hiệu. `H = 12 × log2(62) ≈ 71,5 bit`.
- **Phương án B:** 5 từ rút ngẫu nhiên đều từ danh sách 7.776 từ. `H = 5 × log2(7.776) ≈ 64,6 bit`.

Nếu các giả định sinh ngẫu nhiên thực sự đúng, A có không gian tìm kiếm lớn hơn B khoảng `62^12 / 7.776^5`, tức **113 lần**. Tuy nhiên, cách người dùng nhập, ghi nhớ, sử dụng password manager và giới hạn của ứng dụng vẫn ảnh hưởng lựa chọn thực tế. Một chuỗi 12 ký tự **tự nghĩ** không thể tự nhận mức 71,5 bit, và một câu gồm 5 từ **tự chọn** cũng không thể tự nhận mức 64,6 bit.

## 9. Áp dụng vào thiết kế đăng ký và đăng nhập

Một chính sách mật khẩu tốt cần xử lý đồng thời khả năng đoán và khả năng lưu trữ an toàn:

1. **Ưu tiên độ dài và khả năng sử dụng.** Cho phép cụm mật khẩu đủ dài, hỗ trợ Unicode một cách nhất quán nếu hệ thống sử dụng, dán mật khẩu và trình quản lý mật khẩu. Tránh giới hạn độ dài quá thấp hoặc cắt bớt không báo trước.
2. **Ngăn mật khẩu dễ đoán.** Kiểm tra mật khẩu phổ biến, mật khẩu từng bị lộ và giá trị quá giống thông tin tài khoản khi phù hợp; đừng chỉ yêu cầu thêm chữ hoa, số và ký hiệu nếu cách đó dẫn đến mẫu dễ đoán.
3. **Không buộc đổi mật khẩu định kỳ khi không có lý do bảo mật.** Việc xoay vòng máy móc có thể khuyến khích nối thêm số hoặc năm; ưu tiên đổi khi có bằng chứng mật khẩu bị lộ hoặc rủi ro xác thực cụ thể.
4. **Lưu password verifier bằng thuật toán chuyên dụng.** Sử dụng Argon2id, scrypt, bcrypt hoặc PBKDF2 với salt ngẫu nhiên riêng và cấu hình chi phí được đo trên hạ tầng thực tế; lưu metadata để xác minh và nâng cấp hash.
5. **Bảo vệ đường đăng nhập.** Dùng TLS, giới hạn lượt thử online, phát hiện bất thường, hỗ trợ MFA và cơ chế đặt lại mật khẩu an toàn. Không lưu mật khẩu rõ trong log, backup hoặc công cụ hỗ trợ.
6. **Chuẩn bị nâng cấp.** Khi phần cứng hoặc khuyến nghị thuật toán thay đổi, xác minh mật khẩu bằng hash cũ rồi rehash theo cấu hình mới khi phù hợp; quản lý các tài khoản lâu không đăng nhập bằng quy trình đặt lại đã thiết kế.

```mermaid
flowchart LR
    A[Quy trình sinh mật khẩu] --> B[Phân phối xác suất]
    B --> C[Độ khó đoán / ngân sách thử]
    D[Thuật toán hash + salt + cost] --> E[Chi phí mỗi phép thử offline]
    C --> F[Nguy cơ tìm được mật khẩu]
    E --> F
    G[Rate limiting và MFA] --> H[Giảm thử đoán online và lạm dụng đăng nhập]
```

Lưu ý: nếu mật khẩu được dùng lại và đã lộ ở một hệ thống khác, kẻ tấn công có thể **đã biết mật khẩu** mà không cần khai thác entropy hay thử hash của hệ thống hiện tại. Mật khẩu riêng cho từng dịch vụ và MFA là các lớp quan trọng bên cạnh độ ngẫu nhiên và password hashing.

## 10. Các sai lầm thường gặp khi diễn giải entropy

**“Thêm bốn ký tự luôn tăng hàng triệu lần độ khó đoán.”** Chỉ đúng khi bốn ký tự bổ sung được chọn độc lập và đồng đều từ một alphabet đã biết. Bốn ký tự nối thêm theo mẫu quen thuộc có thể tạo rất ít sự bất ngờ.

**“Có cả chữ hoa, chữ thường, số, ký hiệu nên entropy chắc chắn rất cao.”** Số nhóm ký tự chỉ giúp xác định không gian khả dĩ trong một mô hình sinh cụ thể. Mật khẩu do người dùng tự nghĩ thường có phân phối lệch và cấu trúc dự đoán được.

**“Hash Argon2id khiến PIN sáu chữ số có 128 bit entropy.”** Hash có thể tạo chuỗi đầu ra dài, nhưng không tạo thêm tính ngẫu nhiên cho đầu vào. PIN vẫn có tối đa một triệu khả năng theo mô hình chọn đều; Argon2id làm mỗi lần thử tốn chi phí hơn.

**“Salt ngẫu nhiên 128 bit cộng thêm 128 bit vào mật khẩu.”** Salt là dữ liệu riêng được lưu với verifier, thường không bí mật. Nó cản trở dùng chung kết quả thử đoán, không làm PIN hoặc mật khẩu người dùng trở nên khó dự đoán hơn.

**“Mật khẩu dài luôn an toàn hơn một cụm từ ngắn.”** Cần xét cách sinh từng phương án. Một chuỗi dài theo mẫu có thể yếu hơn cụm từ ngẫu nhiên độc lập; ngược lại, một câu có nghĩa quen thuộc có thể yếu hơn chuỗi ký tự ngẫu nhiên.

**“Có thể dùng một tốc độ thử cố định để tính thời gian crack cho mọi hệ thống.”** Tốc độ phụ thuộc thuật toán, work factor, phần cứng, bộ nhớ và số lượng mục tiêu. Dùng một con số không có giả định rõ ràng có thể dẫn đến kết luận sai về rủi ro.

## 11. Ghi nhớ

- **Không gian tìm kiếm `N = A^L`** đúng cho chuỗi dài cố định được tạo từ `A` ký tự ở mỗi vị trí. Nếu quá trình chọn đều và độc lập thì **entropy `H = L × log2(A)` bit**.
- **Độ dài giúp tăng mạnh số khả năng khi có tính ngẫu nhiên.** Với mật khẩu do con người tự chọn, phải xét các mẫu, phân phối và khả năng bị đoán ưu tiên trước.
- **Cụm mật khẩu rút ngẫu nhiên từ danh sách `W` từ có `W^k` khả năng**, nếu rút `k` từ độc lập và đồng đều; câu tự nghĩ không có bảo đảm đó.
- **Entropy và chi phí hash giải quyết hai phần khác nhau của tấn công ngoại tuyến.** Salt, work factor và pepper không tự nâng entropy của mật khẩu gốc.
- **Thiết kế an toàn là tổ hợp của mật khẩu khó đoán, password hashing đúng cách, giới hạn online, MFA, bảo vệ dữ liệu xác thực và cơ chế nâng cấp hash.**

### Tài liệu tham khảo

- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): hướng dẫn về mật khẩu, bảo vệ verifier, kiểm soát thử đăng nhập và vòng đời thông tin xác thực.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): chính sách mật khẩu, kiểm tra mật khẩu yếu, bảo vệ luồng đăng nhập và MFA.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): tác dụng của salt, lựa chọn thuật toán, work factor và nâng cấp password hash.
