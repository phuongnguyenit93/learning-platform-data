# Phát hiện lỗi dữ liệu, kiểm tra toàn vẹn và giới hạn của checksum

Một tệp ảnh được tải xuống có thể mở ra với vài điểm ảnh sai; một gói tin có thể bị biến đổi khi truyền; một bản sao lưu có thể không còn giống dữ liệu gốc. Ở cấp máy tính, hình ảnh, văn bản hay cơ sở dữ liệu cuối cùng đều được biểu diễn bằng **bit** và **byte**. Khi các bit thay đổi ngoài ý muốn, chương trình cần biết dữ liệu còn nguyên vẹn hay đã bị lỗi.

Một cách phổ biến là tính **giá trị kiểm tra** từ dữ liệu lúc gửi hoặc lưu, rồi tính lại khi nhận hoặc đọc. Nếu hai giá trị khác nhau, dữ liệu đã không còn khớp với giá trị kiểm tra. Tuy nhiên, giá trị trùng nhau **không chứng minh tuyệt đối** dữ liệu không thay đổi: nhiều dữ liệu khác nhau có thể tạo cùng checksum. Đặc biệt, checksum thông thường không đủ để chống lại người cố tình sửa cả nội dung lẫn giá trị kiểm tra.

Bài học thuộc chương **Thông tin và biểu diễn**, kết nối biểu diễn nhị phân, phép toán bit, logic kiểm chứng, thuật toán và xác suất với cách dữ liệu được truyền trên mạng, ghi vào tệp, lưu trong cơ sở dữ liệu và sử dụng trong ứng dụng thực tế.

## 1. Mục tiêu và bối cảnh của bài toán

Sau bài này, người học có thể:

1. Mô tả khác biệt giữa **dữ liệu đúng về ý nghĩa**, **dữ liệu hợp lệ theo định dạng** và **dữ liệu toàn vẹn theo một bản tham chiếu**.
2. Tự tính bit parity và checksum cộng modulo trên một ví dụ byte.
3. Giải thích nguyên lý CRC và vì sao CRC phù hợp để phát hiện nhiều kiểu lỗi truyền dẫn nhưng không dùng làm chữ ký bảo mật.
4. So sánh checksum, CRC, hash mật mã, HMAC và chữ ký số theo mục đích và mô hình lỗi.
5. Thiết kế quy trình kiểm tra toàn vẹn tệp hoặc thông điệp; nêu rõ nguồn gốc và độ tin cậy của giá trị tham chiếu.
6. Nhận diện các giới hạn: va chạm, lỗi không được phát hiện, sửa đổi có chủ đích, lỗi xảy ra trước khi tạo checksum và vấn đề xử lý lại dữ liệu.

### 1.1. Lỗi có thể phát sinh ở đâu?

~~~text
Dữ liệu nguồn
    |
    v
[Mã hóa, chia gói, tạo giá trị kiểm tra]
    |
    v
[RAM / bộ nhớ đệm / mạng / thiết bị lưu trữ]
    |                 có thể xảy ra lỗi bit, mất mát,
    |                 ghi thiếu, ghi sai hoặc thay đổi ngoài ý muốn
    v
[Nhận, đọc hoặc ghép dữ liệu]
    |
    v
[Tính lại giá trị kiểm tra và so sánh]
    |
    +---- Không khớp ---> Phát hiện bất thường, từ chối,
    |                     gửi lại hoặc khôi phục từ bản khác
    |
    +---- Khớp --------> Tiếp tục xử lý theo mức tin cậy
                          và các kiểm tra cần thiết khác
~~~

Các nguyên nhân có thể gồm nhiễu trên đường truyền, hỏng khối lưu trữ, lỗi ghi, lỗi phần mềm, kết nối bị cắt giữa chừng hoặc sửa đổi cố ý. Không phải lỗi nào cũng là “lật một bit”: một tệp có thể bị cắt ngắn, các khối có thể đổi thứ tự, dữ liệu có thể được mã hóa/giải mã sai hoặc ứng dụng có thể ghi một giá trị sai nhưng vẫn tạo checksum hợp lệ.

### 1.2. Ba câu hỏi phải tách biệt

| Câu hỏi | Ví dụ | Phép kiểm tra thích hợp |
| --- | --- | --- |
| **Hợp lệ về cấu trúc?** | Một thông điệp JSON có đúng cú pháp và schema không? | Parse, schema, kiểu, miền giá trị |
| **Toàn vẹn so với bản tham chiếu?** | Byte của tệp vừa tải có giống nội dung được kiểm tra trước đó không? | Checksum, CRC, hash và nguồn tham chiếu đáng tin cậy |
| **Đúng và đáng tin về nghiệp vụ/nguồn gốc?** | Số tiền chuyển khoản đã được người có quyền xác nhận chưa? | Kiểm tra quy tắc, xác thực, phân quyền, MAC/chữ ký số, nhật ký giao dịch |

Một JSON có thể đúng định dạng nhưng chứa số tiền sai. Một tệp bị sửa có thể vẫn vượt qua checksum yếu do va chạm. Một tệp có SHA-256 khớp với giá trị hash do chính kẻ tấn công cung cấp vẫn chưa xác thực được nguồn phát hành. **Không dùng phép kiểm tra toàn vẹn để thay thế kiểm tra nghiệp vụ hoặc xác thực nguồn.**

## 2. Checksum là gì? Mô hình tạo và kiểm tra

**Checksum** theo nghĩa rộng là giá trị kiểm tra được tính từ một khối dữ liệu theo quy tắc xác định. Trong các hệ thống, từ này thường chỉ giá trị ngắn như tổng byte, tổng bù một hoặc CRC; hash mật mã là một họ thuật toán khác thường dùng để kiểm tra toàn vẹn mạnh hơn.

Gọi dữ liệu gốc là \(D\) và thuật toán là \(f\). Người gửi hoặc hệ thống lưu trữ tạo:

\[
c = f(D).
\]

Người nhận có dữ liệu \(D'\) và giá trị tham chiếu \(c\), rồi kiểm tra:

\[
f(D') \stackrel{?}{=} c.
\]

- **Nếu khác nhau:** Có sự không nhất quán giữa dữ liệu nhận và giá trị tham chiếu. Nếu giá trị tham chiếu được giữ đúng và thuật toán/tham số giống nhau, dữ liệu đã thay đổi.
- **Nếu bằng nhau:** Kiểm tra **không phát hiện được lỗi**; đây không phải chứng minh tuyệt đối \(D'=D\) vì có thể có va chạm \(f(D_1)=f(D_2)\) với \(D_1\ne D_2\).

Một ví dụ nhỏ:

~~~text
Dữ liệu gửi:          41 42 43  (hex, ba byte của "ABC")
Giá trị kiểm tra:     tính từ 41 42 43
Dữ liệu nhận:         41 42 44  (byte cuối bị đổi)
Giá trị tính lại:     tính từ 41 42 44
Kết quả:              nếu không khớp thì báo bất thường
~~~

**Giá trị tham chiếu phải gắn với đúng byte và đúng phiên bản dữ liệu.** Nếu người gửi tính hash trước khi nén nhưng người nhận tính trên dữ liệu còn nén, giá trị sẽ khác dù truyền tải không lỗi. Nếu chuẩn hóa ký tự, đổi xuống dòng hoặc sắp xếp lại trường, phải thống nhất kiểm tra *byte thô* hay dữ liệu đã biến đổi theo quy tắc chuẩn hóa.

### 2.1. Vì sao không thể có checksum ngắn phát hiện mọi lỗi?

Giả sử có vô số chuỗi dữ liệu đầu vào nhưng checksum chỉ dài \(k\) bit. Khi đó có tối đa \(2^k\) giá trị checksum khác nhau. Theo **nguyên lý Dirichlet (pigeonhole principle)**, phải tồn tại ít nhất hai chuỗi khác nhau có cùng checksum.

Ví dụ checksum 8 bit chỉ biểu diễn được 256 giá trị từ 0 đến 255. Số thông điệp dài ba byte đã là \(256^3\), lớn hơn 256 rất nhiều. Vì vậy **va chạm là không tránh khỏi**, bất kể thuật toán 8 bit được viết khéo đến đâu.

Độ dài checksum và tính chất của thuật toán quyết định lớp lỗi có thể phát hiện được. Chỉ nhìn số bit của checksum chưa đủ để biết nó đảm bảo phát hiện những kiểu lỗi nào, nhất là khi dữ liệu hoặc kiểu lỗi không ngẫu nhiên.

## 3. Bit parity: cách phát hiện lỗi đơn giản nhất

**Bit chẵn lẻ (parity bit)** được thêm vào một nhóm bit để tổng số bit 1 thỏa quy ước:

- **Even parity:** Tổng số bit 1, kể cả bit parity, phải là số chẵn.
- **Odd parity:** Tổng số bit 1, kể cả bit parity, phải là số lẻ.

Xét dữ liệu 7 bit:

~~~text
Dữ liệu:                 1 0 1 1 0 0 1
Số bit 1:                4 (chẵn)
Bit even parity:         0
Thông điệp có parity:    1 0 1 1 0 0 1 | 0
~~~

Nếu trong quá trình truyền **một bit** đổi từ 0 sang 1 hoặc ngược lại, tính chẵn lẻ đổi; kiểm tra parity sẽ phát hiện bất thường. Nếu **hai bit** đồng thời bị lật, tính chẵn lẻ không đổi và parity đơn lẻ không phát hiện được. Tương tự, mọi số chẵn các lần lật bit đều có thể qua kiểm tra này.

Cách hiểu bằng XOR:

\[
p=b_1\oplus b_2\oplus \cdots \oplus b_n
\]

với even parity, trong đó XOR cho 1 nếu có số lẻ bit 1. Người nhận XOR tất cả bit dữ liệu và bit parity; kết quả phải bằng 0. Điều này cho thấy parity kiểm tra một thuộc tính rất hẹp: **chẵn/lẻ số lượng bit 1**, chứ không lưu thông tin về vị trí bit bị lỗi.

| Biến cố | Even parity có phát hiện không? |
| --- | --- |
| Không bit nào đổi | Không báo lỗi |
| Đúng một bit bị lật | Có |
| Đúng hai bit bị lật | Không |
| Đúng ba bit bị lật | Có |
| Byte bị tráo vị trí nhưng tổng số bit 1 giữ nguyên | Không |

Parity là ví dụ tốt về **phát hiện lỗi**, nhưng bản thân một bit parity không xác định được bit nào sai để sửa. Các mã sửa lỗi như **Hamming code** bổ sung nhiều bit kiểm tra theo cấu trúc đặc biệt nhằm định vị và trong điều kiện được thiết kế có thể sửa lỗi nhất định. Phát hiện lỗi và sửa lỗi là hai khả năng khác nhau.

## 4. Checksum cộng các byte: trực quan nhưng dễ va chạm

Một checksum cơ bản cộng tất cả giá trị byte, rồi lấy phần dư modulo \(256\):

\[
c=\left(\sum_{i=1}^{n}b_i\right)\bmod 256,
\qquad b_i\in\{0,\ldots,255\}.
\]

Kết quả có 8 bit. Với chuỗi ASCII “ABC”, ba byte lần lượt là 65, 66, 67:

\[
c=(65+66+67)\bmod256=198=\mathrm{C6}_{16}.
\]

Nếu byte thứ ba tăng từ 67 thành 68, checksum tăng thành 199 và lỗi được phát hiện. Tuy nhiên, hai thay đổi có thể **triệt tiêu nhau**:

~~~text
Dữ liệu gốc:         "ABC"  -> 65 + 66 + 67 = 198
Dữ liệu bị đổi:      "@CC"  -> 64 + 67 + 67 = 198
Checksum modulo 256:  198                     198
Kết luận:             khác dữ liệu nhưng trùng checksum
~~~

Việc **đảo thứ tự byte** cũng không làm thay đổi tổng: “ABC” và “CBA” có cùng checksum cộng. Nếu tổng tăng thêm bội số của 256, phần dư cũng không đổi.

### 4.1. Hàm tính checksum 8 bit bằng Python

~~~python
def checksum8(data: bytes) -> int:
    return sum(data) % 256


original = b"ABC"
changed = b"@CC"

assert original != changed
assert checksum8(original) == 198
assert checksum8(changed) == 198
assert checksum8(original) == checksum8(changed)
~~~

Ví dụ cho thấy một phép kiểm tra có thể **chạy đúng thuật toán** nhưng vẫn **không phát hiện một lỗi dữ liệu cụ thể**. Bất cứ khi nào chọn checksum, cần hỏi: kiểu lỗi nào cần phát hiện, và thuật toán bảo đảm hoặc có xác suất bỏ sót ra sao?

### 4.2. Một số biến thể và điểm cần lưu ý

Tổng cộng đơn giản có thể được mở rộng bằng cách cộng các từ 16 bit, xử lý bit nhớ hoặc dùng phép **one's-complement sum**. Checksum trong giao thức Internet, chẳng hạn checksum 16 bit của TCP, có thiết kế và quy tắc cụ thể; **không được đồng nhất** nó với tổng byte modulo 256 ở ví dụ trên. Những phép cộng này thường dễ tính nhưng không có mục đích chống sửa đổi ác ý.

Tùy thuật toán, cách xử lý byte cuối của khối lẻ, thứ tự byte (endianness), giá trị khởi tạo, phép bù và cách chèn trường checksum có thể khác nhau. Nếu hai phía tính không giống nhau thì cùng một dữ liệu vẫn cho giá trị khác. Vì vậy, **tên và tham số thuật toán phải nằm trong hợp đồng giao tiếp**, không chỉ ghi “dùng checksum”.

## 5. CRC: phát hiện lỗi nhờ phép chia đa thức trên bit

**Cyclic Redundancy Check (CRC)** là họ mã kiểm tra lỗi được thiết kế để phát hiện hiệu quả nhiều mẫu lỗi bit thường gặp trong truyền thông và lưu trữ. CRC không chỉ cộng các byte. Nó coi một dãy bit là hệ số của đa thức trên trường \(\mathrm{GF}(2)\), rồi dùng phép chia đa thức với phép cộng/trừ tương ứng **XOR**.

### 5.1. Ý tưởng toán học

Giả sử thông điệp nhị phân \(M\) được biểu diễn bởi đa thức \(M(x)\), còn đa thức sinh \(G(x)\) có bậc \(r\). Người gửi nhân \(M(x)\) với \(x^r\) (tương ứng nối thêm \(r\) bit 0), chia cho \(G(x)\) và lấy phần dư \(R(x)\) có bậc nhỏ hơn \(r\). Chuỗi được gửi là:

\[
C(x)=M(x)x^r+R(x).
\]

Vì cộng và trừ trùng nhau trong \(\mathrm{GF}(2)\), \(C(x)\) chia hết cho \(G(x)\). Người nhận thực hiện phép kiểm tra CRC trên chuỗi nhận được: phần dư khác giá trị mong đợi báo lỗi. Trong phiên bản đơn giản này, chuỗi hợp lệ có phần dư bằng 0. CRC thực tế có thể bổ sung quy tắc khởi tạo và XOR cuối, nên phải dùng đúng đặc tả của biến thể.

### 5.2. Ví dụ thủ công với CRC 3 bit

Đặt thông điệp là **1101** và đa thức sinh dạng bit là **1011** (tương ứng \(x^3+x+1\)), nên \(r=3\).

~~~text
Thông điệp:                 1101
Nối thêm ba bit 0:          1101000
Đa thức sinh:               1011

Chia XOR 1101000 cho 1011:
  phần dư cuối cùng:        001

Khung dữ liệu đã mã hóa:    1101 001
Kiểm tra 1101001 / 1011:   dư 000 -> không phát hiện lỗi
~~~

Ví dụ có thể kiểm chứng bằng phép chia nhị phân XOR, **không dùng phép trừ số nguyên có nhớ**. Nếu một bit bị lật, chuỗi có thể không còn chia hết cho đa thức sinh, và CRC sẽ báo lỗi.

Một số tính chất đáng chú ý:

- Với đa thức sinh có hạng tử tự do khác 0, CRC có cấu trúc phát hiện mọi lỗi một bit trong thông điệp ở mô hình chuẩn tương ứng.
- Một CRC bậc \(r\) phù hợp có thể bảo đảm phát hiện các lỗi dạng **burst** (lỗi nằm trong một khoảng bit liên tiếp) có độ dài không vượt \(r\); các bảo đảm khác tùy đa thức, độ dài khung và tham số.
- CRC không thể bảo đảm phát hiện mọi mẫu lỗi dài bất kỳ. Một mẫu lỗi tương ứng với đa thức chia hết cho \(G(x)\) có thể không làm đổi kết quả kiểm tra.
- Khả năng phát hiện không chỉ phụ thuộc số bit CRC. **Đa thức sinh, độ dài khung, thứ tự bit và cách hiện thực** đều quan trọng.

Trong thực tế, các nhãn như CRC-16, CRC-32 và CRC-32C chưa đủ để suy ra hoàn toàn cách tính nếu chưa biết biến thể. Các tham số cần xác nhận có thể gồm **đa thức**, **giá trị khởi tạo**, **bit được phản chiếu khi vào/ra**, **XOR cuối** và **phạm vi byte được bảo vệ**.

### 5.3. CRC trong mạng và lưu trữ

Ví dụ, Ethernet sử dụng một trường **Frame Check Sequence (FCS)** dựa trên CRC-32 để phát hiện nhiều lỗi trên frame. Khi kiểm tra thất bại, frame thường bị loại bỏ; việc truyền lại, nếu cần, do những cơ chế khác trong hệ thống đảm nhiệm. CRC cũng được dùng trong một số định dạng tệp và giao thức lưu trữ.

Trong một số môi trường, checksum tầng mạng và CRC tầng liên kết cùng tồn tại. Chúng có phạm vi và mục tiêu khác nhau: có thể một phép kiểm tra áp dụng cho khung truyền trên một chặng, còn phép kiểm tra khác áp dụng cho thông điệp ở tầng cao hơn. Không được kết luận dữ liệu ứng dụng luôn toàn vẹn chỉ vì một tầng truyền dẫn đã kiểm tra xong.

### 5.4. Điểm yếu bảo mật của CRC

CRC là phép biến đổi tuyến tính trên bit trong mô hình thông thường. Người có khả năng sửa dữ liệu và trường CRC có thể tạo lại CRC cho nội dung mới. Vì vậy, **CRC không cung cấp xác thực người gửi hoặc chống giả mạo**. CRC rất hữu ích trước lỗi ngẫu nhiên theo mô hình kỹ thuật phù hợp nhưng không thay cho HMAC hoặc chữ ký số khi có đối thủ chủ động.

## 6. Hash mật mã: kiểm tra toàn vẹn với giá trị đại diện dài hơn

**Hàm băm mật mã (cryptographic hash)** chuyển dữ liệu có độ dài tùy ý thành một giá trị độ dài cố định gọi là *digest*. Ví dụ, SHA-256 tạo digest 256 bit (32 byte, thường biểu diễn bằng 64 ký tự hex).

Một hàm băm mật mã hiện đại hướng tới các tính chất:

- **Xác định:** Cùng dãy byte và cùng thuật toán cho cùng digest.
- **Chống tìm tiền ảnh (preimage resistance):** Khó suy ra một thông điệp phù hợp chỉ từ digest.
- **Chống tiền ảnh thứ hai (second-preimage resistance):** Khó tìm thông điệp khác có cùng digest với một thông điệp cụ thể đã biết.
- **Chống va chạm (collision resistance):** Khó tìm *bất kỳ hai* thông điệp khác nhau có cùng digest.

**Khó tìm không có nghĩa là bất khả thi về mặt toán học**; vì digest có độ dài hữu hạn nên va chạm vẫn tồn tại. Với SHA-256, mức chống va chạm lý tưởng thường được mô tả ở bậc khoảng \(2^{128}\) công việc theo nguyên lý sinh nhật; đây là nhận định về độ khó tính toán, không phải xác suất chắc chắn và không áp dụng như nhau cho mọi thuật toán băm.

### 6.1. Tính SHA-256 của tệp

Thay vì đọc toàn bộ tệp lớn vào RAM, có thể đọc theo khối:

~~~python
from hashlib import sha256

def sha256_file(path: str) -> str:
    digest = sha256()

    with open(path, "rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)

    return digest.hexdigest()
~~~

Với cùng nội dung byte, kết quả không phụ thuộc cách chia các khối khi cập nhật hash. Việc đọc theo khối giảm lượng bộ nhớ phụ do ứng dụng giữ; nó không bảo đảm tệp không bị thay đổi **trong lúc đang đọc**. Nếu cần kiểm chứng một phiên bản nhất quán, phải dùng snapshot hoặc cơ chế kiểm soát thay đổi thích hợp.

Khi so sánh một tệp vừa tải với digest **đã nhận trước từ nguồn đáng tin cậy**, hash cho phép kiểm tra mạnh mẽ liệu byte có thay đổi ngoài ý muốn hay không. Tuy nhiên:

- Hash không kiểm tra tệp **đúng ý nghĩa nghiệp vụ** hay **không chứa mã độc**.
- Nếu nhà cung cấp phát hành một tệp sai rồi tính SHA-256 của chính tệp sai ấy, phép so sánh vẫn khớp.
- Nếu kẻ tấn công thay cả tệp lẫn digest được gửi qua cùng kênh không được xác thực, người nhận có thể bị đánh lừa.
- Không dùng MD5 hoặc SHA-1 cho các mục đích cần khả năng chống va chạm mật mã hiện đại; chúng có các điểm yếu va chạm đã biết.

### 6.2. Hash và checksum có giống nhau không?

Về mặt thực dụng, cả hai đều tạo giá trị đại diện để so sánh. Tuy vậy, **checksum cộng/CRC** chủ yếu tối ưu khả năng phát hiện những kiểu lỗi ngẫu nhiên cụ thể với chi phí thấp; **hash mật mã** được thiết kế chống lại các nỗ lực tìm va chạm hoặc tiền ảnh có chủ đích, với chi phí tính toán thường cao hơn.

Bảng so sánh:

| Phép kiểm tra | Điểm mạnh | Giới hạn cần nhớ | Tình huống thường dùng |
| --- | --- | --- | --- |
| Parity 1 bit | Rất đơn giản, phát hiện lỗi có số bit lật lẻ | Bỏ sót mọi mẫu có số bit lật chẵn | Minh họa mã phát hiện lỗi, các cơ chế phần cứng đơn giản |
| Tổng byte modulo 256 | Tính nhanh, mã ngắn | Tráo thứ tự hoặc thay đổi bù trừ có thể không phát hiện | Kiểm tra đơn giản trong hệ thống ít yêu cầu |
| CRC có tham số xác định | Phát hiện hiệu quả nhiều mẫu lỗi bit/burst | Có va chạm; có thể tính lại sau khi sửa dữ liệu | Frame mạng, một số khối lưu trữ và định dạng |
| SHA-256 | Kháng va chạm/tiền ảnh theo tính toán hiện đại | Digest không tự xác thực tác giả | So sánh byte của tệp với digest tin cậy |
| HMAC-SHA-256 | Kiểm tra toàn vẹn và xác thực bên biết khóa bí mật dùng chung | Cần phân phối, bảo vệ và quản lý khóa | Xác thực thông điệp giữa các bên có khóa |
| Chữ ký số | Kiểm tra chữ ký bằng khóa công khai; hỗ trợ xác minh bên giữ khóa riêng | Cần xác thực khóa công khai, quản lý khóa và quy trình phát hành | Phát hành phần mềm, tài liệu có chữ ký |

Không có một hàng nào là “tốt nhất” cho mọi bài toán. Chi phí, mô hình lỗi, độ tin cậy của nguồn và yêu cầu xác thực quyết định lựa chọn.

## 7. Toàn vẹn trong môi trường có đối thủ: MAC và chữ ký số

Giả sử máy khách nhận một gói dữ liệu cùng SHA-256 từ một máy chủ. Nếu đối thủ kiểm soát kênh truyền và có thể thay cả hai, việc hai giá trị khớp **không xác nhận** dữ liệu thực sự đến từ máy chủ mong muốn. Bài toán này đòi hỏi **xác thực** hoặc một kênh phân phối digest đã được xác thực, chứ không chỉ là kiểm tra lỗi ngẫu nhiên.

### 7.1. HMAC: toàn vẹn gắn với khóa bí mật

**HMAC (Hash-based Message Authentication Code)** sử dụng hàm băm mật mã cùng một khóa bí mật được chia sẻ giữa các bên. Chỉ các bên biết khóa mới có thể tạo MAC hợp lệ cho thông điệp mới, theo giả định thuật toán và quản lý khóa an toàn.

~~~text
Bên gửi                           Bên nhận
Thông điệp M                      Nhận thông điệp M' và tag t
Khóa bí mật K                     Có cùng khóa bí mật K
        |                                  |
        v                                  v
tag = HMAC(K, M)                   t' = HMAC(K, M')
        |                                  |
        +---- gửi M và tag --------------->+
                                           |
                                     so sánh t' với t
                                           |
                        Khớp: hợp lệ theo khóa và dữ liệu nhận
                        Không khớp: từ chối xử lý
~~~

Ví dụ Python dùng thư viện chuẩn:

~~~python
import hashlib
import hmac

# Chỉ là khóa mẫu để học. Không hard-code khóa thật vào mã nguồn.
secret_key = b"demo-key-for-example-only"
message = b"class=CS101&student=SV000123"

tag = hmac.new(secret_key, message, hashlib.sha256).digest()

assert hmac.compare_digest(
    tag, hmac.new(secret_key, message, hashlib.sha256).digest()
)

tampered = b"class=CS102&student=SV000123"
tampered_tag = hmac.new(secret_key, tampered, hashlib.sha256).digest()
assert not hmac.compare_digest(tag, tampered_tag)
~~~

Trong hệ thống thật, phải tạo khóa đủ mạnh bằng cơ chế sinh ngẫu nhiên an toàn, lưu khóa ở nơi quản lý bí mật, giới hạn quyền sử dụng, thiết kế xoay vòng/thu hồi khóa và tránh đưa khóa vào log hoặc repository. So sánh MAC dùng API so sánh phù hợp, ví dụ **hmac.compare_digest**, để hạn chế rò rỉ thông tin thời gian trong các tình huống liên quan.

HMAC xác minh thông điệp do **một bên có cùng khóa** tạo hoặc được bên ấy cho phép; khi hai bên cùng giữ khóa, HMAC không chứng minh với bên thứ ba rằng chính xác bên nào đã tạo thông điệp. HMAC cũng **không tự ngăn phát lại** một thông điệp cũ nhưng hợp lệ. Cần thêm số thứ tự, nonce, timestamp có chính sách thời hạn hoặc mã giao dịch đã sử dụng, tùy bài toán.

### 7.2. Chữ ký số: xác minh bằng khóa công khai

Với chữ ký số, bên phát hành giữ **khóa riêng** để ký nội dung (hoặc biểu diễn hash theo thuật toán), còn người nhận dùng **khóa công khai đã được xác thực** để kiểm tra. Các thuật toán hiện đại như Ed25519 có thể dùng cho chữ ký; quy trình cụ thể phải theo đúng thư viện và tiêu chuẩn được chọn.

Nếu một tệp cài đặt được ký đúng, người nhận có thể xác minh nội dung tương ứng với chữ ký hợp lệ và khóa công khai được tin cậy. Dẫu vậy, nếu người nhận lấy khóa công khai giả từ nguồn bị chiếm quyền, bước kiểm tra vẫn có thể bị đánh lừa. Cần bảo vệ **nguồn gốc khóa, chuỗi tin cậy và chính sách thu hồi/cập nhật**, không chỉ thực hiện phép kiểm tra toán học.

**Điểm mấu chốt:** Hash, HMAC và chữ ký số phục vụ các mục tiêu khác nhau. Hash chứng minh sự khớp với một digest tham chiếu; HMAC và chữ ký số bổ sung sự ràng buộc với khóa để xác thực theo mô hình tin cậy thích hợp.

## 8. Phát hiện lỗi khác sửa lỗi và phục hồi dữ liệu

Có ba năng lực thường bị gộp làm một:

1. **Phát hiện:** Biết dữ liệu có dấu hiệu không khớp (checksum, CRC hoặc hash).
2. **Sửa lỗi (error correction):** Dùng thông tin dư thừa có cấu trúc để suy ra và sửa lỗi trong phạm vi mã cho phép (ví dụ mã Hamming, một số mã Reed–Solomon).
3. **Phục hồi:** Lấy lại dữ liệu từ bản sao, bản sao lưu, khối dư thừa hoặc yêu cầu gửi lại; đây là một quy trình hệ thống.

Checksum đơn lẻ thường chỉ đưa ra phán đoán “khớp/không khớp” và không chứa đủ dữ liệu để tái tạo nội dung ban đầu. Ví dụ, hai tệp rất lớn có chung checksum 8 bit không thể được tái tạo từ một byte checksum.

Trong giao thức truyền tin, lỗi có thể khiến khung bị loại bỏ và thông điệp phải được **truyền lại** bằng cơ chế ở tầng phù hợp. Trong lưu trữ, hệ thống có thể dùng bản sao hoặc dữ liệu dư thừa để **sửa** khối có checksum sai. Mã sửa lỗi vẫn có giới hạn về số lượng và kiểu lỗi có thể sửa; quá giới hạn có thể phát hiện nhưng không sửa được, hoặc thất bại tùy mã và cách triển khai.

**RAID, mã sửa lỗi và sao lưu không đồng nghĩa.** RAID có thể giúp hệ thống tiếp tục hoạt động khi một số ổ hỏng, nhưng không tự cung cấp bản lịch sử để khôi phục dữ liệu bị xóa hợp lệ hoặc bị mã độc mã hóa. Sao lưu phải được bảo vệ, kiểm tra khả năng đọc và thử phục hồi. Một bản sao lưu có checksum khớp với dữ liệu đã bị sai từ trước vẫn có thể là một bản sao **nguyên vẹn của dữ liệu sai**.

## 9. Kiểm tra toàn vẹn đầu cuối: kiểm tra ở đâu mới có ý nghĩa?

Một kiểm tra chỉ bảo vệ **phạm vi byte mà nó bao phủ** trong **khoảng thời gian** và **mô hình tin cậy** đã xác định. Nếu dữ liệu còn bị biến đổi sau khi kiểm tra, kết quả trước đó không tự bảo đảm cho trạng thái cuối cùng.

### 9.1. Quy trình tải tệp đáng tin cậy

Ví dụ người dùng cần tải một gói cài đặt từ nhà phát hành.

~~~text
Nguồn phát hành
  |-- tệp phiên bản V
  |-- SHA-256 của tệp V
  |-- chữ ký số / kênh phân phối thông tin được xác thực
  |
  v
Tải tệp theo HTTPS (có xác minh chứng chỉ hợp lệ)
  |
  v
Kiểm tra dung lượng và định dạng theo chính sách
  |
  v
Tính SHA-256 trực tiếp trên byte đã tải
  |
  +-- Khác digest tin cậy --> Từ chối sử dụng, tải lại từ nguồn tin cậy
  |
  +-- Trùng digest --------> Tiếp tục kiểm tra chữ ký, phiên bản,
                             chính sách tin cậy trước khi cài đặt
~~~

Các bước cần chú ý:

1. **Xác định đúng đối tượng:** Digest phải gắn với đúng tên tệp, phiên bản, kiến trúc và phạm vi nội dung, tránh so sánh tệp A với hash của tệp B.
2. **Tin cậy giá trị tham chiếu:** Dùng kênh được xác thực hoặc chữ ký số từ khóa công khai đã được xác thực. Một digest đăng ngay cạnh tệp trên trang bị chiếm quyền không tự giải quyết vấn đề giả mạo.
3. **Kiểm tra byte thô:** Tính theo cùng thuật toán và nội dung; không tự động sửa xuống dòng, mã hóa hoặc chuẩn hóa trước phép tính nếu hợp đồng không yêu cầu.
4. **Phản ứng an toàn khi thất bại:** Không mở/chạy tệp chưa vượt qua kiểm tra cần thiết. Ghi nhận lỗi kỹ thuật mà không đưa dữ liệu bí mật vào log.
5. **Bảo vệ sau kiểm tra:** Nếu dữ liệu có thể bị đổi giữa lúc kiểm tra và sử dụng (TOCTOU), phải dùng cách lưu và mở nhất quán, kiểm tra tại điểm sử dụng hoặc khóa phiên bản dữ liệu.

HTTPS/TLS có thể bảo vệ tính toàn vẹn và xác thực điểm cuối **trong quá trình truyền** nếu được cấu hình, kiểm tra chứng chỉ và sử dụng đúng. Điều đó không kiểm tra tính đúng của tệp do nguồn phát hành tạo ra, cũng không bảo đảm mọi dữ liệu lưu sau này không thể bị hỏng.

### 9.2. Lưu trữ lâu dài và cơ sở dữ liệu

Một hệ thống lưu trữ có thể tính checksum khi ghi khối dữ liệu và xác minh lại khi đọc. Để khôi phục, cần **nguồn dữ liệu khác còn tốt** hoặc thông tin dư thừa đủ mạnh. Nếu chỉ có một bản duy nhất, phát hiện sai nhưng không có bản khác sẽ dẫn đến báo lỗi, không tự tái tạo được nội dung.

Khi ứng dụng ghi bản ghi DB, checksum không thay thế:

- **Ràng buộc schema và nghiệp vụ:** Khóa chính, khóa ngoại, miền giá trị, bất biến tổng tiền.
- **Giao dịch:** Đảm bảo một chuỗi thay đổi liên quan được xác nhận hoặc hoàn tác theo cơ chế DB.
- **Nhật ký và phục hồi:** Ghi log, sao lưu, phục hồi sự cố theo công cụ của DB.
- **Xác thực và phân quyền:** Chỉ cho phép thao tác hợp lệ với dữ liệu.

Nếu ứng dụng tính hash từ một bản ghi đã sai, hệ thống chỉ có thể xác nhận các lần đọc tiếp theo vẫn khớp với **bản sai ấy**. Toàn vẹn kỹ thuật và tính đúng nghiệp vụ cần được kiểm chứng riêng.

### 9.3. Dữ liệu chia thành nhiều khối

Với tệp rất lớn, có thể tính checksum cho từng khối để xác định khối nào bị lỗi và chỉ tải lại khối cần thiết; đồng thời dùng một hash toàn tệp để xác minh kết quả cuối cùng.

~~~text
Tệp V
  |-- khối 0 ---> digest_0
  |-- khối 1 ---> digest_1
  |-- khối 2 ---> digest_2
  +-- ...      ...
  |
  +-- digest_toàn_tệp

Đọc / tải lại từng khối -> kiểm tra từng digest
Ghép đúng thứ tự, đúng phiên bản -> kiểm tra digest_toàn_tệp
~~~

Phải xác định **ranh giới, kích thước và thứ tự khối**, không ghép tùy ý. Với hệ thống phân tán, một **cây Merkle (Merkle tree)** có thể tổng hợp hash các khối theo cấu trúc cây, hỗ trợ chứng minh một khối thuộc nội dung được cam kết bằng root hash. Dù dùng một hash toàn tệp hay Merkle root, **root/digest tham chiếu vẫn cần nguồn đáng tin cậy** nếu có đối thủ.

### 9.4. Biểu diễn byte và dữ liệu có cùng ý nghĩa

Hai chuỗi nhìn giống nhau có thể có các dãy byte khác nhau. Ví dụ ký tự có dấu trong Unicode có thể biểu diễn bằng một ký tự dựng sẵn hoặc một chuỗi ký tự cơ sở và dấu kết hợp. Hash được tính trên **byte**, nên hai cách biểu diễn sẽ cho kết quả khác nhau dù người dùng thấy giống nhau.

Tương tự, hai đối tượng JSON có cùng cặp khóa–giá trị nhưng thứ tự khóa hoặc khoảng trắng khác nhau có thể có hash khác nếu băm văn bản thô:

~~~json
{"a":1,"b":2}
~~~

~~~json
{ "b": 2, "a": 1 }
~~~

Nếu mục tiêu là kiểm tra **đúng byte tệp**, khác biệt này là có ý nghĩa. Nếu mục tiêu là kiểm tra **cùng giá trị logic**, cần quy tắc tuần tự hóa chuẩn/canonicalization được thống nhất trước giữa các bên; quy tắc ấy cũng phải xác định mã hóa, xử lý số và Unicode, không nên tự đặt tùy tiện.

## 10. Thực hành Python: nhìn tận mắt một va chạm checksum

Ví dụ sau chỉ dùng thư viện chuẩn Python để so sánh phép tổng byte, CRC-32 theo hàm của zlib và SHA-256 trên cùng hai dãy byte. Có thể chạy bằng Python 3 để tự kiểm chứng; bài học không phụ thuộc vào môi trường triển khai cụ thể.

~~~python
import hashlib
import zlib


def sum8(data: bytes) -> int:
    """Tổng các byte modulo 256."""
    return sum(data) & 0xFF


original = b"ABC"
modified = b"@CC"

assert original != modified

# Hai dãy byte khác nhau vẫn cùng tổng: 65+66+67 = 64+67+67.
assert sum8(original) == sum8(modified) == 198

crc_original = zlib.crc32(original)
crc_modified = zlib.crc32(modified)

hash_original = hashlib.sha256(original).hexdigest()
hash_modified = hashlib.sha256(modified).hexdigest()

print("Tổng byte:", sum8(original), sum8(modified))
print("CRC-32:", f"{crc_original:08x}", f"{crc_modified:08x}")
print("SHA-256 gốc:", hash_original)
print("SHA-256 mới:", hash_modified)

# Với hai chuỗi cụ thể này, CRC-32 và SHA-256 phân biệt được.
assert crc_original != crc_modified
assert hash_original != hash_modified
~~~

**Diễn giải kết quả:** Chương trình cố ý chọn một lỗi bị checksum cộng bỏ sót. CRC-32 và SHA-256 nhận ra sự khác biệt trong ví dụ này. Không suy từ một phép thử rằng CRC-32 hoặc SHA-256 phát hiện được **mọi** khác biệt có thể có; cả hai đều có giá trị đầu ra hữu hạn. Cũng không so sánh “mức bảo mật” của CRC và SHA-256 chỉ dựa vào việc chúng phân biệt hai chuỗi trên.

### 10.1. Hàm xác minh tệp theo SHA-256 đã biết

~~~python
from hashlib import sha256
import hmac


def verify_file_sha256(path: str, expected_hex: str) -> bool:
    expected_hex = expected_hex.strip().lower()

    # SHA-256 hex gồm đúng 64 ký tự trong [0-9a-f].
    if len(expected_hex) != 64 or any(
        ch not in "0123456789abcdef" for ch in expected_hex
    ):
        return False

    digest = sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)

    return hmac.compare_digest(digest.hexdigest(), expected_hex)
~~~

Đoạn mã kiểm tra **một tệp với digest được cung cấp**, chưa xác minh nguồn cung cấp digest, chưa xác thực nhà phát hành và chưa xử lý lỗi I/O theo chính sách ứng dụng. Phép so sánh dùng thư viện chuẩn, nhưng bảo mật của toàn quy trình phụ thuộc vào **cách nhận expected_hex, cách bảo vệ tệp và cách ứng dụng phản ứng khi không khớp**.

Nếu cần xử lý khối lớn trong một ứng dụng thật, phải giới hạn dung lượng đầu vào, kiểm soát đường dẫn và quyền truy cập, xử lý ngoại lệ đọc tệp, cân nhắc việc tệp bị thay đổi khi kiểm tra và log thông tin phù hợp. Đây là phần trách nhiệm của thiết kế, lập trình và vận hành phần mềm, ngoài thuật toán băm.

## 11. Phân tích xác suất và giới hạn của kết quả khớp

Một nhầm lẫn thường gặp là cho rằng “checksum 8 bit thì chỉ có 1/256 khả năng bỏ sót bất kỳ lỗi nào”. Con số này **chỉ có ý nghĩa trong mô hình giả định**: nếu giá trị checksum của dữ liệu sai phân bố đều và độc lập so với checksum tham chiếu thì xác suất trùng có thể gần \(1/2^8\). Nhưng với checksum tổng byte, các mẫu lỗi có cấu trúc như thay đổi bù trừ hoặc đảo thứ tự có thể bị bỏ sót **chắc chắn**, không phải với xác suất 1/256.

Với CRC rộng \(r\) bit, tỷ lệ bỏ sót gần \(2^{-r}\) có thể là ước lượng hữu ích đối với **một số mô hình lỗi ngẫu nhiên đủ phân bố đều**. Nó không thay thế phân tích tính chất đa thức, độ dài thông điệp hoặc kiểu lỗi thực tế. Mọi khẳng định về “phát hiện chắc chắn” phải nêu rõ **mẫu lỗi được bảo đảm phát hiện**.

Với hash mật mã, cần phân biệt:

- **Va chạm tồn tại:** Từ nguyên lý Dirichlet, có thể có hai thông điệp khác nhau cho cùng hash.
- **Tìm được va chạm hay không:** Phụ thuộc độ mạnh của thuật toán, năng lực tính toán và chiến lược tấn công.
- **Hash khớp với bản tham chiếu có tin cậy không:** Phụ thuộc nguồn phát hành digest, kênh truyền, khóa, phiên bản và khả năng tệp bị đổi sau kiểm tra.

Do đó, không thể lấy một tỷ lệ xác suất lý tưởng của checksum/CRC làm cam kết bảo mật. Người tấn công chủ động có thể **chọn dữ liệu** để khai thác tính chất thuật toán, thay vì tạo lỗi ngẫu nhiên.

## 12. Những lỗi thiết kế thường gặp

| Lỗi hiểu hoặc thiết kế | Vì sao sai | Cách tiếp cận đúng |
| --- | --- | --- |
| “Checksum khớp nghĩa là byte chắc chắn không đổi” | Có va chạm; giới hạn theo thuật toán và mô hình lỗi | Nêu mức tin cậy và phạm vi kiểm tra |
| “CRC-32 bảo vệ thông điệp khỏi giả mạo” | Kẻ tấn công có thể tính lại CRC của nội dung đã sửa | Dùng MAC/chữ ký số hoặc kênh xác thực khi có đối thủ |
| “SHA-256 đăng ngay cạnh tệp chứng minh tệp đáng tin” | Kẻ tấn công có thể thay cả tệp và digest | Xác thực nguồn digest hoặc chữ ký |
| “JSON hợp lệ nghĩa là dữ liệu đúng” | Schema không biết mọi quy tắc nghiệp vụ | Thêm kiểm tra miền giá trị và bất biến |
| “Phát hiện lỗi nghĩa là tự sửa được” | Giá trị kiểm tra không chứa đủ thông tin phục hồi | Dùng mã sửa lỗi, bản sao hoặc truyền lại phù hợp |
| “Kiểm tra một lần rồi dùng lúc nào cũng an toàn” | Dữ liệu có thể đổi sau khi kiểm tra | Dùng phiên bản nhất quán, kiểm tra tại điểm sử dụng |
| “Checksum kiểm tra được tệp lành tính” | Byte nguyên vẹn vẫn có thể chứa nội dung độc hại | Dùng quy trình xác thực, kiểm soát nguồn và đánh giá an toàn |
| “Bảo vệ tầng mạng là đủ cho dữ liệu dài hạn” | Lỗi có thể xảy ra sau truyền hoặc ở tầng ứng dụng | Bổ sung kiểm tra toàn vẹn ở nơi cần bảo vệ |

Một lỗi khác là **tự đặt thuật toán checksum riêng cho dữ liệu quan trọng**. Những phép biến đổi đơn giản có thể dùng để học, nhưng hệ thống thực tế nên chọn thuật toán và thư viện có đặc tả rõ, được đánh giá phù hợp cho mục đích dự kiến. Tương tự, dùng hash mật mã đơn thuần thay cho HMAC là một sai lệch nếu yêu cầu thực chất là xác thực thông điệp.

## 13. Bài tập tự kiểm tra và hướng giải

### Bài tập 1 — Tính checksum modulo 256

Thông điệp có hai byte hex **1F** và **F0**. Tính checksum tổng byte modulo 256. Sau đó thay bằng **1E** và **F1**. Checksum có đổi không?

**Gợi ý:** \(0x1F=31\), \(0xF0=240\), tổng 271, phần dư modulo 256 là **15** (hex **0F**). Thông điệp thứ hai có tổng \(30+241=271\), nên checksum không đổi. Đây là va chạm do thay đổi bù trừ.

### Bài tập 2 — Parity phát hiện những lỗi nào?

Một dãy bảy bit có bốn bit 1, dùng even parity. Bit parity cần thêm là bao nhiêu? Nếu hai bit dữ liệu bị lật thì kiểm tra có luôn báo lỗi không?

**Đáp án:** Bit parity bằng **0** vì số bit 1 đã chẵn. Nếu đúng hai bit bị lật, tính chẵn lẻ vẫn như cũ nên parity đơn không báo lỗi. Điều này không cho biết dữ liệu không đổi.

### Bài tập 3 — Chọn cơ chế kiểm tra

A. Phát hiện lỗi ngẫu nhiên ở frame truyền dữ liệu với chi phí thấp.

B. So sánh một tệp tải về với digest đã được xác thực từ nhà phát hành.

C. Nhận thông điệp giữa hai dịch vụ cùng giữ một khóa bí mật và cần ngăn sửa đổi có chủ đích.

D. Phân phối bản cập nhật cho nhiều người dùng, mỗi người cần xác minh bằng khóa công khai của nhà phát hành.

**Gợi ý:** A thường phù hợp **CRC có tham số đúng chuẩn**; B có thể dùng **SHA-256**; C cần **HMAC** hoặc giao thức xác thực tương đương; D thường cần **chữ ký số**, kèm quản lý khóa công khai đáng tin cậy. Mỗi trường hợp còn cần xác định điều kiện môi trường, phiên bản và cách xử lý thất bại.

### Bài tập 4 — Phân tích một sự cố tải tệp

Người dùng tải tệp ZIP và tệp SHA-256 cùng từ một website không được xác thực. Hai giá trị khớp. Có thể kết luận tệp do nhà phát hành thật cung cấp hay chưa?

**Đáp án:** **Chưa.** Chúng chỉ khớp với nhau. Nếu website bị giả mạo hoặc bị kiểm soát, tệp và digest có thể đã cùng bị thay. Cần xác thực kênh/nguồn, hoặc kiểm tra chữ ký số bằng khóa công khai đã được xác minh.

### Bài tập 5 — Phát lại thông điệp hợp lệ

Một yêu cầu “chuyển 100.000 đồng” có HMAC hợp lệ. Kẻ tấn công sao chép nguyên thông điệp và MAC rồi gửi lại nhiều lần. HMAC có tự ngăn được hành vi này không?

**Đáp án:** **Không.** HMAC giúp phát hiện nội dung bị sửa và chứng minh sự gắn với khóa bí mật nhưng cùng một thông điệp cũ vẫn có tag hợp lệ. Hệ thống phải có mã giao dịch duy nhất, chống phát lại và bảo đảm tính idempotent theo phạm vi thích hợp.

### Bài tập 6 — Toàn vẹn của bản sao lưu

Một tệp cơ sở dữ liệu bị ghi sai từ ngày thứ Hai, nhưng đến thứ Ba hệ thống mới tính checksum cho bản sao lưu, và thứ Tư kiểm tra lại thấy khớp. Có thể kết luận dữ liệu ban đầu đúng không?

**Đáp án:** **Không.** Checksum chỉ xác nhận bản lưu đã kiểm tra khớp với dữ liệu được dùng để tạo giá trị tham chiếu vào thứ Ba. Muốn đánh giá sai lệch nghiệp vụ từ trước, cần thêm bản lịch sử đáng tin, log giao dịch, ràng buộc dữ liệu hoặc quy trình đối soát.

## 14. Checklist khi thiết kế kiểm tra toàn vẹn

Trước khi chọn phương án, hãy trả lời đủ các câu hỏi:

1. **Cần bảo vệ gì?** Byte tệp, gói tin, bản ghi hay nội dung logic đã chuẩn hóa?
2. **Loại lỗi nào có thể xảy ra?** Lật bit ngẫu nhiên, mất khối, sai thứ tự, lỗi phần mềm, sửa đổi có chủ đích hay phát lại?
3. **Cần phát hiện, sửa hay phục hồi?** Nếu dữ liệu sai, nguồn bản sao nào có thể dùng để lấy lại?
4. **Thuật toán cụ thể là gì?** Ghi tên biến thể, kích thước, tham số, byte được bao phủ và cách mã hóa/tuần tự hóa.
5. **Giá trị tham chiếu đến từ đâu?** Có được bảo vệ hoặc xác thực độc lập với dữ liệu không?
6. **Kiểm tra lúc nào?** Sau khi nhận, trước khi sử dụng, khi đọc lưu trữ, định kỳ hay mỗi lần truy cập?
7. **Ứng dụng làm gì khi không khớp?** Từ chối, cách ly, yêu cầu truyền lại, thử bản sao, báo lỗi hoặc phục hồi?
8. **Đã kiểm thử trường hợp bỏ sót chưa?** Thử đổi một bit, nhiều bit, đảo byte, cắt ngắn, thay cả dữ liệu lẫn checksum, phát lại và dữ liệu sai trước khi băm.
9. **Tài nguyên và thời gian có đáp ứng không?** Tính theo luồng để giảm RAM, đo throughput và tránh kiểm tra trên bản dữ liệu đang thay đổi.
10. **Các lớp bảo vệ khác có đủ không?** Kiểm tra schema, bất biến nghiệp vụ, quyền truy cập, giao dịch và sao lưu vẫn cần được thiết kế riêng.

## 15. Kết luận

Checksum trả lời câu hỏi hẹp: **“Dữ liệu hiện tại có cho ra giá trị kiểm tra giống tham chiếu hay không?”** Đáp án khác nhau cho thấy có sự không nhất quán; đáp án giống nhau chỉ cho thấy phép kiểm tra **chưa phát hiện sai lệch**. Parity và tổng byte giúp hiểu nguyên lý, CRC hỗ trợ phát hiện nhiều lỗi bit theo cấu trúc xác định, còn hash mật mã có sức kháng va chạm tính toán mạnh hơn. Khi đối mặt với sửa đổi có chủ đích, cần bổ sung xác thực bằng MAC, chữ ký số hoặc giao thức bảo mật phù hợp.

Từ những phép XOR trên bit đến hash của tệp hàng gigabyte, bài toán vẫn là chọn **biểu diễn, thuật toán, mô hình lỗi, nguồn tin cậy và tiêu chí kiểm chứng** đúng với nhu cầu. Nhìn rõ giới hạn của checksum giúp người học không nhầm một phép kiểm tra kỹ thuật với sự bảo đảm tuyệt đối về tính đúng, tính an toàn hoặc nguồn gốc của dữ liệu.