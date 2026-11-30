# Nén không mất dữ liệu, nén mất dữ liệu và giới hạn khả năng nén

Một tài liệu 100 MB đôi khi có thể được nén xuống còn vài MB, nhưng một ảnh JPEG 100 MB có thể hầu như không giảm thêm khi đưa vào ZIP. Một bản nhạc có thể được mã hóa nhỏ hơn nhiều nếu chấp nhận mất bớt tín hiệu, trong khi dữ liệu kế toán không được phép thay đổi dù chỉ một chữ số. Những trường hợp này đặt ra ba câu hỏi nền tảng: **nén dựa vào điều gì, mất mát nào được phép và tại sao không thể nén mọi dữ liệu thành một tệp nhỏ hơn?**

Trong khoa học máy tính, **nén dữ liệu** (*data compression*) là quá trình biểu diễn dữ liệu bằng ít bit hơn theo một quy ước mã hóa và giải mã. Nén gắn trực tiếp với chủ đề **thông tin và biểu diễn**: dãy bit được lưu hoặc truyền không nhất thiết phải giống biểu diễn ban đầu, miễn bộ giải mã có thể tạo lại đúng thứ mà hợp đồng yêu cầu. Tùy hợp đồng đó, ta phân biệt **nén không mất dữ liệu** (*lossless compression*) và **nén mất dữ liệu** (*lossy compression*).

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả quá trình nén–giải nén và phân biệt việc **khôi phục chính xác** với **tái tạo gần đúng**.
2. Giải thích các ý tưởng nén bằng lặp lại, từ điển, mã có độ dài thay đổi và lượng tử hóa.
3. Đọc và tính tỷ số nén, phần trăm tiết kiệm dung lượng, đồng thời đánh giá tác động của chi phí phụ và chất lượng.
4. Chứng minh bằng lập luận đếm vì sao **không thể có một thuật toán nén không mất dữ liệu làm ngắn mọi chuỗi bit**.
5. Hiểu vai trò của entropy trong giới hạn nén trung bình, và phân biệt kết quả lý thuyết với một tệp cụ thể.
6. Chọn chiến lược nén phù hợp cho tệp, ảnh, âm thanh, mạng, cơ sở dữ liệu và các tác vụ đòi hỏi tính chính xác.

## 1. Mô hình nén và giải nén

Một hệ thống nén gồm **bộ mã hóa** (*encoder/compressor*) và **bộ giải mã** (*decoder/decompressor*):

```mermaid
flowchart LR
    A["Dữ liệu gốc x"] --> B["Encoder / nén"]
    B --> C["Biểu diễn nén c"]
    C --> D["Decoder / giải nén"]
    D --> E["Dữ liệu tái tạo x̂"]
    F["Quy ước mã, tham số,\ntừ điển nếu cần"] -.-> B
    F -.-> D
```

Viết dưới dạng hàm:

```text
c = Encode(x)
x̂ = Decode(c)
```

Ký hiệu `x̂` (đọc là *x mũ*) là dữ liệu tái tạo. Tùy kỹ thuật nén, ta có hai điều kiện:

- **Không mất dữ liệu:** `Decode(Encode(x)) = x` với mọi đầu vào hợp lệ thuộc miền mà codec hỗ trợ. Nếu đơn vị đầu vào là dãy byte, mọi byte phải được khôi phục chính xác.
- **Mất dữ liệu:** có thể có `Decode(Encode(x)) ≠ x`. Bộ giải mã chỉ cần tái tạo một phiên bản đáp ứng **mức sai khác được chấp nhận** theo mục đích sử dụng.

Hai phương pháp đều có thể tạo ra tệp nhỏ hơn; khác biệt quyết định nằm ở **khả năng phục hồi**. Đuôi tên tệp, tên thư viện hoặc giá trị «quality» không thay thế được việc hiểu loại dữ liệu được bảo toàn.

### Cần xác định chính xác «dữ liệu gốc» là gì

Trong một số định dạng, đơn vị được bảo toàn là **dãy byte của tệp đầu vào**. Với ảnh không mất dữ liệu, đơn vị có thể là **các giá trị pixel sau khi đã giải mã về mô hình màu xác định**; việc chuyển đổi giữa các định dạng ảnh có thể làm thay đổi metadata, cấu trúc tệp hoặc hệ màu dù giá trị hình ảnh trông tương đương.

Ví dụ:

- Nén một tệp văn bản bằng gzip rồi giải nén phải cho lại **đúng dãy byte gốc**.
- Mã hóa các mẫu âm thanh PCM thành FLAC rồi giải mã phải cho lại **các mẫu PCM ban đầu** theo đặc tả mã hóa; nếu nguồn vốn là MP3 đã mất dữ liệu, chuyển nó sang FLAC không thể phục hồi tín hiệu trước khi nén MP3.
- Đổi JPEG sang PNG tạo ra ảnh được lưu tiếp theo cách không mất dữ liệu đối với pixel đầu vào ở thời điểm chuyển đổi, nhưng **không phục hồi các chi tiết đã mất khi ảnh được tạo thành JPEG**.

Vì vậy, khi nói «không mất dữ liệu», luôn hỏi **khôi phục chính xác đối tượng nào và từ bước nào của quy trình?**

## 2. Vì sao dữ liệu có thể nén?

Dữ liệu thường chứa **mẫu lặp, thiên lệch tần suất, quan hệ dự đoán được hoặc phần chi tiết không cần thiết cho mục tiêu**. Bộ nén khai thác một hay nhiều đặc điểm đó:

| Đặc điểm trong dữ liệu | Ý tưởng khai thác | Ví dụ |
| --- | --- | --- |
| Có nhiều ký tự/byte giống nhau liên tiếp | Lưu giá trị và số lần lặp | `AAAAAABBB` → `6A3B` trong một mã minh họa |
| Cụm từ xuất hiện lặp ở nhiều vị trí | Tham chiếu lần xuất hiện trước hoặc lưu vào từ điển | Các cụm giống nhau trong tài liệu/log |
| Một số ký hiệu phổ biến hơn nhiều ký hiệu khác | Gán mã ngắn cho ký hiệu thường gặp | Mã Huffman |
| Giá trị kế tiếp có thể dự đoán từ giá trị trước | Lưu phần khác biệt hoặc phần dư dự đoán | Dãy số, ảnh, mẫu âm thanh |
| Chỉ cần tín hiệu tái tạo gần đúng | Bỏ hoặc làm thô các sai khác ít quan trọng | Lượng tử hóa hệ số ảnh/âm thanh |

**Lặp lại** và **tính dự đoán được** tạo ra dư thừa về biểu diễn. Nhưng không phải thứ trông «có quy luật» đối với con người thì bộ nén cụ thể cũng phát hiện được. Cần một thuật toán phù hợp và còn phải tính chi phí lưu mã, siêu dữ liệu, từ điển hoặc bảng xác suất.

Một bộ nén không «tạo ra thông tin từ hư không». Nó chọn **cách mô tả ngắn hơn** cho một tập dữ liệu có cấu trúc, hoặc quyết định bỏ bớt những phân biệt không cần giữ ở đầu ra.

## 3. Nén không mất dữ liệu: giữ nguyên mọi byte theo hợp đồng

**Nén không mất dữ liệu** phù hợp khi bất kỳ sai khác nào đều có thể làm hỏng nội dung hoặc thay đổi ý nghĩa: mã nguồn, tài liệu, bản ghi giao dịch, dữ liệu nghiên cứu cần đối chiếu chính xác, gói phần mềm, dữ liệu đầu vào cho thuật toán.

Một bộ nén không mất dữ liệu có thể dùng nhiều kỹ thuật. Dưới đây là ba ý tưởng tiêu biểu.

### 3.1. Mã hóa độ dài đoạn lặp (Run-Length Encoding – RLE)

Xét chuỗi byte:

```text
Gốc:       AAAAAABBBCC
Số byte:   11
```

Nếu mã mỗi đoạn lặp bằng một cặp **(số lần lặp, byte)**, ta được:

```text
Các đoạn:       (6,A)   (3,B)   (2,C)
Biểu diễn nén:  06 41  03 42  02 43   [hex]
Số byte:        6
```

Trong biểu diễn trên, `41`, `42`, `43` theo hệ 16 là các byte ASCII của `A`, `B`, `C`. Mỗi số đếm chiếm một byte và có giá trị từ 1 đến 255. Vì vậy kết quả có **6 byte**, nhỏ hơn **11 byte** đầu vào; ví dụ chưa tính header hay các thông tin định dạng khác.

Ngược lại:

```text
Gốc:       ABC
Số byte:   3
Sau RLE:   01 41  01 42  01 43   [hex]
Số byte:   6
```

**RLE làm dữ liệu dài ra** khi không có đoạn lặp đủ dài. Đây là một ví dụ trực quan rằng thuật toán nén không phải lúc nào cũng mang lại dung lượng nhỏ hơn.

### 3.2. Cài đặt RLE trên byte bằng Python

Đoạn mã sau dùng cặp byte `(count, value)`. Đoạn lặp dài hơn 255 được chia thành nhiều cặp; đầu ra của bộ giải mã được giới hạn để minh họa cách xử lý đầu vào nén không đáng tin cậy.

```python
def rle_encode(data: bytes) -> bytes:
    if not data:
        return b""

    result = bytearray()
    current = data[0]
    count = 1

    for value in data[1:]:
        if value == current and count < 255:
            count += 1
        else:
            result.extend((count, current))
            current = value
            count = 1

    result.extend((count, current))
    return bytes(result)


def rle_decode(encoded: bytes, max_output: int = 1_000_000) -> bytes:
    if len(encoded) % 2 != 0:
        raise ValueError("Chuỗi RLE phải gồm các cặp byte")
    if type(max_output) is not int or max_output < 0:
        raise ValueError("max_output phải là số nguyên không âm")

    result = bytearray()
    for i in range(0, len(encoded), 2):
        count = encoded[i]
        value = encoded[i + 1]
        if count == 0:
            raise ValueError("Số lần lặp phải lớn hơn 0")
        if len(result) + count > max_output:
            raise ValueError("Dữ liệu giải nén vượt giới hạn cho phép")
        result.extend(bytes([value]) * count)

    return bytes(result)


original = b"AAAAAABBBCC"
compressed = rle_encode(original)

print(len(original), len(compressed))   # 11 6
print(compressed.hex())                 # 064103420243
print(rle_decode(compressed) == original)  # True

short = b"ABC"
print(len(short), len(rle_encode(short)))  # 3 6

long_run = b"A" * 300
print(rle_encode(long_run).hex())  # ff412d41 (255 A, rồi 45 A)
```

Trong chương trình, `rle_encode` xử lý lần lượt `n` byte nên thời gian `O(n)`. `rle_decode` xử lý các cặp đầu vào và tạo các byte đầu ra, vì thế thời gian và bộ nhớ đầu ra tỉ lệ với **kích thước sau giải nén**, có thể lớn hơn rất nhiều kích thước dữ liệu nén. Mã chỉ nhằm minh họa RLE; một định dạng lưu trữ thực còn cần đặc tả phiên bản, header, tính tương thích và các giới hạn tài nguyên.

### 3.3. Mã Huffman: ký hiệu thường gặp dùng mã ngắn

Trong mã Huffman, một bộ mã không mất dữ liệu được xây dựng dựa trên **tần suất hoặc xác suất** của các ký hiệu. Các ký hiệu phổ biến thường được gán chuỗi bit ngắn hơn, các ký hiệu ít gặp nhận chuỗi dài hơn. Các từ mã tạo thành **mã tiền tố** (*prefix code*): không có mã của ký hiệu nào là tiền tố của mã ký hiệu khác, nhờ vậy bộ giải mã phân tách chuỗi bit một cách duy nhất.

Ví dụ mã tiền tố hợp lệ cho bốn ký hiệu có thể là:

| Ký hiệu | Mã bit | Độ dài |
| --- | --- | ---: |
| A | `0` | 1 |
| B | `10` | 2 |
| C | `110` | 3 |
| D | `111` | 3 |

Với bảng mã trên, `ABAC` trở thành `0 10 0 110`, tổng cộng **7 bit** cho bốn ký hiệu. Kết quả này chỉ minh họa mã hóa, **chưa** tính chi phí lưu hoặc truyền bảng mã, dấu kết thúc và đóng gói bit vào byte. Một bảng mã có ý nghĩa khi được dùng đủ lâu để tiết kiệm vượt chi phí phụ.

Huffman **không dựa trên việc xóa ký hiệu**. Bộ giải mã cần nhận đủ thông tin về cây/bảng mã và chuỗi bit để khôi phục đúng từng ký hiệu.

### 3.4. LZ và nén từ điển: tham chiếu chuỗi lặp

Họ thuật toán **Lempel–Ziv (LZ)** khai thác sự lặp lại của **chuỗi con**, không chỉ một ký hiệu. Thay vì lưu nguyên cụm ký tự xuất hiện nhiều lần, bộ nén có thể lưu một tham chiếu đến vị trí xuất hiện trước đó với độ dài tương ứng, hoặc dùng từ điển được cả hai phía xây dựng theo quy tắc thống nhất.

Ví dụ trong văn bản có cụm `"khoa học máy tính"` lặp nhiều lần, các lần sau có thể mã hóa như một tham chiếu ngắn nếu chi phí của tham chiếu thấp hơn việc ghi lại toàn bộ cụm từ. Bộ giải mã khôi phục từ nội dung đã giải mã trước đó hoặc từ điển phù hợp.

Các định dạng thực thường **kết hợp nhiều kỹ thuật**: biến đổi dữ liệu để lộ mẫu, dò chuỗi lặp, rồi mã hóa các ký hiệu thu được bằng mã entropy. **DEFLATE** kết hợp cơ chế LZ77 và mã Huffman; nó được dùng trong các luồng gzip và nhiều mục lưu trữ ZIP. Tên «ZIP» là định dạng lưu trữ có thể sử dụng nhiều phương pháp, vì vậy không nên mặc định mọi tệp ZIP đều được nén bằng cùng một codec.

### 3.5. Các ứng dụng và định dạng thường gặp

| Dữ liệu | Lựa chọn không mất dữ liệu thường gặp | Cần hiểu đúng |
| --- | --- | --- |
| Tài liệu, mã nguồn, tệp chương trình | ZIP, gzip, zstd | Giải nén về dữ liệu gốc; hiệu quả tùy nội dung và cấu hình |
| Ảnh | PNG, chế độ lossless của WebP hoặc AVIF | Bảo toàn dữ liệu hình ảnh theo điều kiện định dạng/chuyển đổi; metadata có thể cần xử lý riêng |
| Âm thanh PCM | FLAC, ALAC | Tái tạo các mẫu âm thanh gốc được mã hóa |
| Dữ liệu dạng cột | Nén từ điển, run-length, delta và mã bit | Bộ mã thường được chọn theo kiểu và phân bố của từng cột |
| Giao tiếp, lưu trữ | Nén luồng hoặc khối | Cần cân đối độ trễ, bộ nhớ và khả năng truy cập ngẫu nhiên |

Không mất dữ liệu **không đồng nghĩa không có chi phí**: bộ nén/giải nén dùng CPU và RAM, cần thời gian, và đôi khi đầu ra lớn hơn đầu vào.

## 4. Nén mất dữ liệu: chấp nhận sai khác có kiểm soát

**Nén mất dữ liệu** tận dụng việc nhiều ứng dụng không cần khôi phục mọi chi tiết của tín hiệu gốc. Với hình ảnh, âm thanh và video, có những thay đổi ít ảnh hưởng đến cảm nhận trong một bối cảnh sử dụng nhất định. Khi thiết kế codec, ta cân đối **tốc độ bit/dung lượng** với **độ méo** (*distortion*).

Nén mất dữ liệu không chỉ là «bỏ vài byte cuối». Quy trình thường phân tích tín hiệu, biểu diễn lại bằng hệ số hoặc đặc trưng, rồi **lượng tử hóa** hoặc loại bỏ bớt chi tiết trước bước mã hóa không mất dữ liệu của biểu diễn đã giản lược.

### 4.1. Ví dụ lượng tử hóa đơn giản

Giả sử có bốn giá trị cường độ, mỗi giá trị thuộc tập số nguyên **0–15**, cần **4 bit** để lưu chính xác. Dãy ban đầu:

```text
Giá trị gốc:       9   10   11   12
Số bit thô:        4 + 4 + 4 + 4 = 16 bit
```

Chia miền 0–15 thành bốn khoảng và chỉ giữ **chỉ số khoảng**:

| Giá trị đầu vào | Khoảng | Chỉ số lưu bằng 2 bit | Giá trị tái tạo minh họa |
| --- | --- | --- | --- |
| 9 | 8–11 | `10` | 8 |
| 10 | 8–11 | `10` | 8 |
| 11 | 8–11 | `10` | 8 |
| 12 | 12–15 | `11` | 12 |

Giờ chỉ cần **2 bit mỗi giá trị**, tức **8 bit** cho bốn giá trị theo quy tắc cố định này; dữ liệu tái tạo là `[8, 8, 8, 12]` thay vì `[9, 10, 11, 12]`. Bốn giá trị ban đầu không thể khôi phục chính xác từ các chỉ số khoảng: mọi giá trị từ 8 đến 11 cùng nhận mã `10`.

Lượng tử hóa tạo **ánh xạ nhiều giá trị gốc về một giá trị đại diện**. Đó chính là nơi xuất hiện mất mát. Ví dụ chỉ minh họa tỷ lệ 16 so với 8 bit cho các giá trị, chưa bao gồm phần mô tả quy tắc và chi phí định dạng. Bộ mã ảnh/âm thanh thực dùng các mô hình phức tạp hơn và không nhất thiết lượng tử hóa trực tiếp từng giá trị thô như vậy.

### 4.2. Các dạng mất mát khác nhau

| Loại dữ liệu | Điều thường được giản lược | Rủi ro dễ nhận thấy |
| --- | --- | --- |
| Ảnh | Chi tiết tần số cao, độ chính xác màu hoặc các hệ số sau biến đổi | Mờ chi tiết, khối vuông, viền giả, mất chữ nhỏ |
| Âm thanh | Những thành phần mà mô hình tri giác dự đoán khó nhận ra | Nhiễu méo, mất chi tiết âm, âm thanh không tự nhiên |
| Video | Chi tiết không gian và thời gian, sai số dự đoán giữa các khung hình | Nhòe chuyển động, tạo khối, vệt hoặc mất chi tiết |
| Dữ liệu đo lường | Làm tròn/lượng tử hóa giá trị | Sai ngưỡng, sai thống kê hoặc mất sự kiện hiếm |

**Mức độ chấp nhận được** phải dựa trên tác vụ. Ảnh nền trang web có thể chịu được một số sai khác nhìn khó nhận thấy; ảnh tài liệu chứa chữ nhỏ, ảnh y khoa, bản vẽ kỹ thuật hoặc bản ghi đo chính xác có thể yêu cầu bảo toàn khác. Một biến đổi «trông giống» chưa chắc bảo toàn những chi tiết cần cho thuật toán nhận dạng hay đánh giá.

### 4.3. Những định dạng phổ biến

- **JPEG** thông thường là nén ảnh mất dữ liệu, dùng các bước biến đổi và lượng tử hóa. Chọn mức chất lượng cao hơn thường tăng kích thước và giảm méo nhưng không mặc nhiên khôi phục đúng ảnh gốc.
- **MP3, AAC, Opus** là các codec âm thanh thường dùng theo cách mất dữ liệu, tối ưu theo các đặc điểm cảm nhận.
- **WebP, AVIF** có cả chế độ mất dữ liệu và không mất dữ liệu; chỉ nhìn phần mở rộng không đủ xác định chế độ của một tệp cụ thể.
- **PNG** là định dạng ảnh nén không mất dữ liệu đối với dữ liệu ảnh được biểu diễn trong tệp; quá trình tiền xử lý trước khi lưu PNG vẫn có thể đã làm mất thông tin.
- Một **định dạng chứa** như MP4 có thể chứa các luồng được mã hóa bằng nhiều codec; tên phần mở rộng là thông tin về vỏ chứa, không tự mô tả hoàn toàn cách nén từng luồng.

### 4.4. Nén nhiều lần có thể tích lũy mất mát

Nếu mở một ảnh JPEG rồi lưu thành JPEG nhiều lần, mỗi lần mã hóa mất dữ liệu **có thể** thêm sai khác, tùy codec, tham số và quá trình xử lý. Không nên xem «mức quality 90» là lời cam kết giữ đúng 90% thông tin, cũng không phải một đơn vị chất lượng thống nhất giữa các codec.

Để chỉnh sửa lâu dài, thường nên giữ **bản gốc hoặc bản trung gian không mất dữ liệu**, sau đó xuất các phiên bản mất dữ liệu theo nhu cầu phân phối. Nén mất dữ liệu là **quyết định xuất bản hoặc lưu trữ có chủ đích**, không phải thao tác hoàn toàn đảo ngược.

## 5. Đánh giá hiệu quả: dung lượng, chất lượng và chi phí

Một kết quả nén cần được đánh giá theo **nhiều chiều**. Chỉ so sánh số byte có thể bỏ sót chi phí xử lý và mức mất mát ảnh hưởng đến tác vụ.

### 5.1. Tỷ số nén và mức tiết kiệm

Gọi:

- `S_goc`: kích thước ban đầu, tính bằng byte;
- `S_nen`: kích thước sau nén, gồm cả metadata cần để giải mã.

Ta định nghĩa:

```text
Tỷ số nén R = S_goc / S_nen

Tỷ lệ tiết kiệm (%) = (1 - S_nen / S_goc) × 100%
```

Ví dụ một tệp **1 MiB** (1.048.576 byte) giảm xuống **256 KiB** (262.144 byte):

```text
R = 1.048.576 / 262.144 = 4
Tiết kiệm = (1 - 262.144 / 1.048.576) × 100% = 75%
```

Ta nói tỷ số nén là **4:1** hoặc tiết kiệm **75% dung lượng**. Nếu đầu ra lớn hơn đầu vào thì `R < 1` và tỷ lệ tiết kiệm âm; điều đó hoàn toàn có thể xảy ra với tệp ngắn hoặc dữ liệu khó nén. Khi `S_goc = 0` hoặc `S_nen = 0`, các công thức tỷ số tương ứng cần được xử lý riêng, không chia cho 0.

### 5.2. Chất lượng tái tạo

Với nén mất dữ liệu, cần đo sai khác giữa tín hiệu gốc `x` và tái tạo `x̂`. Một phép đo đơn giản cho dãy `N` giá trị số là **sai số bình phương trung bình**:

```text
MSE = (1/N) × Σ (x_i - x̂_i)²
```

Ở ví dụ lượng tử hóa phần 4, `x = [9, 10, 11, 12]` và `x̂ = [8, 8, 8, 12]`:

```text
MSE = (1² + 2² + 3² + 0²) / 4 = 14/4 = 3,5
```

MSE bằng 0 khi các giá trị so sánh giống nhau, nhưng **không đo trực tiếp chất lượng cảm nhận**. Với ảnh có thể gặp PSNR, SSIM; với âm thanh và video có các phép đo cảm nhận hoặc đánh giá theo tác vụ. Mỗi chỉ số có phạm vi phù hợp và giới hạn. Một ảnh có điểm số tốt theo thước đo tổng quát vẫn có thể làm mờ ký tự quan trọng đối với OCR hoặc làm sai kết quả kiểm tra kỹ thuật.

**Rate–distortion** (*đánh đổi tốc độ bit và sai khác*) đặt câu hỏi: muốn giảm số bit xuống một mức nhất định thì phải chấp nhận sai khác bao nhiêu, hoặc muốn giới hạn sai khác ở mức cho phép thì cần tối thiểu bao nhiêu bit theo mô hình nguồn và thước đo đã chọn. Đây là cách tư duy cốt lõi của nén mất dữ liệu.

### 5.3. Chi phí thực thi

| Tiêu chí | Vì sao quan trọng |
| --- | --- |
| Tốc độ nén | Ảnh hưởng thời gian tạo tệp, sao lưu, xuất bản hoặc gửi dữ liệu |
| Tốc độ giải nén | Ảnh hưởng thời gian mở ứng dụng, phát nội dung hoặc truy vấn |
| RAM và CPU | Thuật toán phức tạp có thể không phù hợp với thiết bị nhỏ |
| Năng lượng | Nén mạnh hơn không nhất thiết tiết kiệm pin nếu chi phí CPU lớn |
| Độ trễ và truyền trực tuyến | Phải cân đối việc chờ đủ dữ liệu để nén với khả năng xử lý từng luồng |
| Truy cập ngẫu nhiên | Một định dạng nén theo khối giúp truy xuất một phần dữ liệu mà không giải nén toàn bộ |
| Khả năng tương thích | Bên nhận phải có codec, phiên bản và tham số giải mã phù hợp |

Nén tốt nhất trong một môi trường không nhất thiết tốt nhất ở môi trường khác. Máy chủ có CPU nhàn rỗi và đường truyền chậm có thể hưởng lợi từ nén mạnh; còn một ứng dụng cần phản hồi tức thì có thể ưu tiên giải nén nhanh và truy cập theo khối.

## 6. Giới hạn căn bản: không thể nén nhỏ mọi dãy bit

Ta muốn kiểm tra một tuyên bố: **«Có một thuật toán không mất dữ liệu luôn biến mọi dãy n bit thành dãy ngắn hơn n bit.»** Tuyên bố này không thể đúng với mọi đầu vào.

### 6.1. Chứng minh bằng nguyên lý ngăn kéo

Giả sử mọi dãy đầu vào đều dài đúng `n` bit.

1. Số dãy đầu vào khác nhau là **`2^n`**.
2. Số dãy bit đầu ra có độ dài **nhỏ hơn `n`** là:

   ```text
   2⁰ + 2¹ + ⋯ + 2ⁿ⁻¹ = 2ⁿ - 1
   ```

3. Một phương pháp nén không mất dữ liệu có bộ giải mã xác định phải ánh xạ **các đầu vào khác nhau** sang **các chuỗi mã khác nhau**. Nếu hai đầu vào khác nhau nhận cùng mã nén, bộ giải mã không thể biết phải khôi phục đầu vào nào.
4. Nhưng có **`2^n`** đầu vào và chỉ **`2^n − 1`** chuỗi đầu ra ngắn hơn `n` bit. Theo **nguyên lý ngăn kéo**, ít nhất hai đầu vào buộc phải dùng cùng mã nếu tất cả đều ngắn hơn.

Vậy **không có bộ nén không mất dữ liệu nào làm ngắn tất cả chuỗi độ dài `n`**, khi đầu ra phải tự chứa đủ thông tin cho một bộ giải mã xác định. Một số chuỗi phải giữ nguyên độ dài hoặc dài hơn (chẳng hạn do cờ định dạng và header).

**Ví dụ rất nhỏ:** có 8 chuỗi dài 3 bit: `000`, `001`, `010`, `011`, `100`, `101`, `110`, `111`. Chỉ có 1 chuỗi dài 0 bit, 2 chuỗi dài 1 bit và 4 chuỗi dài 2 bit, tổng là **7** chuỗi ngắn hơn 3 bit. Không thể gán 8 đầu vào vào 7 mã ngắn mà vẫn khôi phục duy nhất.

Lập luận này **không** nói rằng tệp nào cũng không thể nén hoặc rằng không được nén mạnh một nhóm tệp. Nó chỉ bác bỏ lời hứa **nén nhỏ mọi đầu vào mà không mất dữ liệu**. Nếu một thuật toán làm ngắn được nhiều trường hợp, sẽ có những trường hợp khác không được lợi hoặc phải mang thêm thông tin.

### 6.2. Vì sao các chuỗi «ngẫu nhiên» khó nén?

Một chuỗi có ít cấu trúc mà **bộ mã hiện tại phát hiện được** thường không có cách mô tả ngắn hơn chuỗi gốc. Với các bit độc lập, đồng xác suất 0 và 1, không có ký hiệu nào xuất hiện ưu thế hay có quy luật dự đoán; các phương pháp phổ biến khó đạt mức nén ổn định.

Điều này không có nghĩa ta có thể khẳng định một tệp bất kỳ là «ngẫu nhiên tuyệt đối» chỉ vì một công cụ nén không làm nó nhỏ đi. Kết quả còn tùy thuật toán, độ dài, tham số, định dạng, chi phí phụ và cấu trúc mà công cụ chưa khai thác.

Dữ liệu **đã được nén hiệu quả** hoặc **đã mã hóa bằng thuật toán mật mã phù hợp** thường khó nén thêm bằng bộ nén tổng quát. Thử ZIP chồng nhiều lần lên một tệp vốn đã nén có thể chỉ khiến dung lượng tăng do header. Đó là hệ quả thực tế của việc lượng dư thừa dễ khai thác đã giảm, không phải định luật rằng mọi dữ liệu từng được nén đều tuyệt đối không thể nén thêm.

## 7. Entropy và giới hạn nén trung bình

Lập luận đếm ở trên áp dụng cho **mọi chuỗi đầu vào có độ dài cố định**. Một góc nhìn khác là: nếu các ký hiệu xuất hiện theo một **phân bố xác suất**, có thể kỳ vọng mã hóa chúng trung bình ngắn đến đâu?

### 7.1. Entropy Shannon

Với biến ngẫu nhiên rời rạc `X` nhận các giá trị `x_i` với xác suất `p_i`, entropy là:

```text
H(X) = -Σ p_i × log₂(p_i)   [bit/ký hiệu]
```

Các hạng có xác suất bằng 0 được xem đóng góp 0 theo giới hạn. Entropy mô tả **mức bất định trung bình** về ký hiệu trước khi biết kết quả, trong mô hình xác suất đã chọn; đây **không phải thước đo ý nghĩa hay giá trị kinh doanh** của dữ liệu.

Ví dụ nguồn phát ra ký hiệu `A` với xác suất `0,75` và `B` với xác suất `0,25`:

```text
H(X) = -0,75 log₂(0,75) - 0,25 log₂(0,25)
     ≈ 0,811 bit/ký hiệu
```

Nếu hai ký hiệu đồng xác suất `0,5` và `0,5`, entropy bằng **1 bit/ký hiệu**. Nguồn lệch xác suất có entropy thấp hơn và thường có cơ hội mã hóa hiệu quả hơn nếu khai thác được phân bố đó.

### 7.2. Entropy không đồng nghĩa mọi ký hiệu được lưu bằng 0,811 bit

Với **mã tiền tố giải mã riêng từng ký hiệu A/B**, mỗi ký hiệu cần ít nhất một bit trong ví dụ hai ký hiệu, dù entropy chỉ khoảng `0,811`. Khi mã hóa **các khối nhiều ký hiệu** hoặc dùng kỹ thuật mã hóa entropy phù hợp, độ dài **trung bình trên mỗi ký hiệu** có thể tiến gần hơn entropy theo các điều kiện lý thuyết.

Phát biểu chuẩn xác: đối với nguồn không nhớ với phân bố đã biết, entropy là **cận dưới cho số bit trung bình trên mỗi ký hiệu** của mã không mất dữ liệu có tính giải mã phù hợp, khi xét mô hình mã hóa lý tưởng. Thuật toán thực tế còn chịu **chi phí biểu diễn bảng mã, mô hình xác suất, header và độ dài hữu hạn**. Với nguồn có phụ thuộc giữa các ký hiệu, phải xét cấu trúc phụ thuộc hoặc **tốc độ entropy**, không chỉ entropy của một ký hiệu riêng lẻ.

Đừng áp dụng máy móc `H(X)` cho một tệp cụ thể rồi kết luận «đây là dung lượng nén tối thiểu tuyệt đối». Giá trị này phụ thuộc **mô hình xác suất**; một tệp đơn lẻ có thể có các mẫu đặc biệt, và một bộ nén cụ thể có thể không tiến gần cận dưới.

### 7.3. Entropy, tính ngẫu nhiên và khả năng nén

| Tình huống | Dự đoán hợp lý | Giới hạn của dự đoán |
| --- | --- | --- |
| Dữ liệu có chuỗi lặp dài | RLE/LZ có thể hiệu quả | Phải tính cả chi phí mã và kiểu lặp |
| Ký hiệu có xác suất lệch đáng kể | Mã entropy có cơ hội giảm độ dài trung bình | Cần mô hình tần suất/nguồn phù hợp |
| Bit gần như độc lập và đồng xác suất | Khó nén trung bình bằng mã không mất dữ liệu | Không chứng minh từng chuỗi riêng biệt đều không nén được |
| Đã được nén hoặc mã hóa tốt | Thường ít cải thiện khi nén tiếp | Có ngoại lệ do dữ liệu/codec/định dạng |
| Cho phép sai khác | Có thể giảm số bit mạnh hơn qua lượng tử hóa và mô hình tri giác | Không còn bảo đảm khôi phục chính xác |

Ranh giới giữa **nén không mất dữ liệu** và **nén mất dữ liệu** vì thế quan trọng: cho phép mất dữ liệu nghĩa là ta không còn bắt buộc phân biệt mọi chuỗi đầu vào khác nhau ở đầu ra, nên lập luận phải dùng một mô hình về mức sai khác có thể chấp nhận.

## 8. Chọn giải pháp nén theo mục đích sử dụng

Có thể bắt đầu bằng câu hỏi: **bên nhận có cần khôi phục chính xác dữ liệu ở mức đã xác định không?**

```mermaid
flowchart TD
    A["Xác định đối tượng cần bảo toàn"] --> B{"Cần phục hồi chính xác?"}
    B -- "Có" --> C["Chọn nén không mất dữ liệu"]
    B -- "Không" --> D["Xác định sai khác chấp nhận được"]
    D --> E["Chọn codec mất dữ liệu và thước đo chất lượng"]
    C --> F["Thử trên dữ liệu đại diện"]
    E --> F
    F --> G["Đo kích thước, tốc độ, RAM và chất lượng"]
    G --> H{"Đáp ứng hợp đồng và giới hạn tài nguyên?"}
    H -- "Không" --> I["Điều chỉnh codec, mức nén hoặc phạm vi"]
    I --> F
    H -- "Có" --> J["Đưa vào quy trình và theo dõi"]
```

### Một số trường hợp thực tế

| Trường hợp | Lựa chọn gợi ý | Lý do |
| --- | --- | --- |
| Sao lưu cơ sở dữ liệu, mã nguồn, hóa đơn điện tử | Không mất dữ liệu | Sai một byte có thể làm hỏng cấu trúc, thay đổi tính toán hoặc chứng cứ |
| Log cần điều tra chính xác | Không mất dữ liệu, bảo toàn ngữ cảnh | Cần khôi phục bản ghi và truy vết nguồn/thời điểm |
| Ảnh chụp sản phẩm để hiển thị web | Có thể dùng codec mất dữ liệu phù hợp | Ưu tiên dung lượng/trải nghiệm, nhưng phải xem chữ và chi tiết quan trọng |
| Hình vẽ giao diện nhiều chữ, đường nét | Thường thử PNG hoặc lossless WebP/AVIF | Các sai khác ở viền chữ có thể dễ thấy; cần đo trên ảnh thực |
| Lưu bản thu âm gốc để biên tập lâu dài | Không mất dữ liệu như FLAC với PCM nguồn | Giữ mẫu âm thanh cho hậu kỳ |
| Phát trực tuyến âm thanh/video | Thường dùng codec mất dữ liệu | Băng thông và độ trễ là ưu tiên; chọn mức chất lượng theo thiết bị và nội dung |
| Dữ liệu cảm biến phục vụ tính toán chính xác | Không mất dữ liệu hoặc lượng tử hóa theo giới hạn sai số được phê duyệt | Sai số nhỏ cũng có thể đổi quyết định ngưỡng hoặc kết quả khoa học |

**Không có codec tốt nhất cho mọi dữ liệu.** Trước khi chọn, hãy đo trên **mẫu đại diện** và xét định dạng cần hỗ trợ. Một tệp chỉ có vài chục byte có thể tăng kích thước khi thêm header, dù cùng thuật toán nén rất tốt trên tệp lớn.

## 9. Kết nối với hệ điều hành, mạng và cơ sở dữ liệu

### 9.1. Truyền dữ liệu qua mạng

Trong HTTP, một phản hồi có thể dùng `Content-Encoding: gzip` để thông báo nội dung đã được mã hóa nén và cần giải mã tương ứng; `Content-Type` mô tả loại nội dung sau khi giải mã ở mức liên quan. Nếu máy chủ gửi JSON rồi gzip nó, bên nhận phải giải mã gzip trước khi phân tích JSON.

```text
Đối tượng JSON
  → UTF-8 bytes
  → gzip compression
  → truyền trên mạng
  → gzip decompression
  → UTF-8 decoding
  → JSON parsing
  → đối tượng dữ liệu
```

**Thời gian truyền** có thể giảm khi nén giúp gửi ít byte hơn, nhưng tổng thời gian còn phụ thuộc CPU nén/giải nén, băng thông, kích thước gói và độ trễ mạng. Một kết quả nén nhỏ hơn không tự bảo đảm toàn bộ yêu cầu HTTP nhanh hơn.

### 9.2. Tệp và hệ điều hành

Một hệ thống tệp có thể hỗ trợ nén trong suốt: ứng dụng đọc **byte đã được giải nén**, còn bộ phận lưu trữ quản lý biểu diễn nén. Công cụ sao lưu có thể nén thêm ở mức tệp hoặc khối. Ở cả hai trường hợp, việc đọc/ghi còn chịu chi phí bộ nhớ, CPU và I/O của thiết bị.

Một luồng nén lớn thường cần chiến lược **theo khối** hoặc **streaming** để giới hạn RAM và có thể xử lý dữ liệu từng phần. Nếu một tệp nén phải được giải nén từ đầu để đọc vài byte giữa tệp, truy cập ngẫu nhiên có thể chậm hơn so với định dạng chia khối có chỉ mục.

### 9.3. Cơ sở dữ liệu và cấu trúc dữ liệu

Một cột có nhiều giá trị lặp, như mã trạng thái hoặc quốc gia, có thể phù hợp với **mã từ điển**; một cột thời gian tăng dần có thể tận dụng **mã delta**; chuỗi cùng giá trị liền nhau có thể tận dụng **RLE**. Cách sắp xếp dữ liệu và kiểu cột ảnh hưởng mạnh đến hiệu quả nén.

Tuy nhiên, mục tiêu của cơ sở dữ liệu không chỉ là dung lượng. Cần xét **truy vấn chọn lọc, cập nhật, đọc ngẫu nhiên, giải nén theo trang/khối và tính nhất quán giao dịch**. Nén mạnh toàn bộ một tệp dữ liệu có thể khiến thao tác truy vấn từng bản ghi trở nên đắt đỏ nếu phải giải nén quá nhiều.

### 9.4. Thứ tự nén và mã hóa

Dữ liệu được mã hóa tốt thường trông khó dự đoán hơn đối với bộ nén tổng quát, nên hệ thống hay **nén trước rồi mã hóa** khi phù hợp. Tuy nhiên, trong giao thức có dữ liệu bí mật cùng dữ liệu do kẻ khác điều khiển, **độ dài sau nén** có thể vô tình tiết lộ thông tin; một số thiết kế truyền thông cần tránh dùng chung ngữ cảnh nén hoặc xử lý rủi ro này theo mô hình đe dọa.

Nén và mã hóa thực hiện **hai nhiệm vụ khác nhau**: nén giảm biểu diễn; mã hóa bảo vệ tính bí mật theo thiết kế mật mã. Dữ liệu «nén khó đọc» không được xem là đã bảo mật.

## 10. Tính toàn vẹn và an toàn khi giải nén

### 10.1. Kiểm tra dữ liệu được khôi phục

Để xác nhận một vòng nén không mất dữ liệu trên dãy byte, phép thử đơn giản là:

```python
import gzip

original = b"hello hello hello" * 100
compressed = gzip.compress(original)
restored = gzip.decompress(compressed)

assert restored == original
```

Khi cần so sánh tệp lớn, có thể so sánh **hash mật mã của đúng dãy byte** trước và sau giải nén (chẳng hạn SHA-256), đồng thời bảo đảm cả hai giá trị hash được tính trên đúng nội dung mong muốn. Hash giúp **phát hiện sai khác với xác suất rất cao** và tiết kiệm việc giữ hai tệp trong bộ nhớ; nó không thay thế quy trình xác thực nguồn gốc hay chống giả mạo nếu không có thiết kế an toàn tương ứng.

Một định dạng có checksum nội bộ có thể phát hiện lỗi truyền/lưu trữ ở mức được thiết kế; checksum **không tự đồng nghĩa** với chữ ký số hoặc tính xác thực của bên tạo tệp.

### 10.2. Nén nhỏ không có nghĩa giải nén nhỏ

Một tệp chứa nội dung lặp rất nhiều có thể được nén cực nhỏ nhưng bung ra thành lượng dữ liệu khổng lồ. Các **compression bomb** hoặc **decompression bomb** có thể tiêu tốn bộ nhớ, ổ đĩa hoặc CPU khi được xử lý thiếu giới hạn.

Với dữ liệu nén đến từ nguồn không tin cậy, nên xác định:

- Giới hạn **kích thước sau giải nén** và tổng tài nguyên được phép dùng.
- Giới hạn **thời gian xử lý**, số phần tử/tệp và độ sâu lưu trữ lồng nhau nếu có.
- Cách báo lỗi khi dữ liệu bị hỏng, thiếu hoặc vượt giới hạn.
- Cơ chế kiểm tra đường dẫn đầu ra khi giải nén archive để không ghi ra ngoài thư mục cho phép.

Ví dụ hàm `rle_decode` ở phần 3 dùng `max_output` để giới hạn tổng byte tái tạo. Đây mới chỉ là một biện pháp minh họa, không thay thế đầy đủ các giới hạn về thời gian, số lượng mục và chính sách ghi tệp của hệ thống thực.

## 11. Các nhầm lẫn thường gặp

| Khẳng định | Vấn đề | Hiểu đúng |
| --- | --- | --- |
| «Nén nghĩa là chắc chắn nhỏ hơn» | Với dữ liệu khó nén, header và mã phụ có thể làm tệp lớn hơn | Phải đo kích thước thực sau nén |
| «Lossless thì không bao giờ mất bất kỳ metadata nào» | Quy trình chuyển định dạng có thể thay đổi metadata hoặc hệ màu ngoài đối tượng được codec bảo toàn | Xác định đối tượng và phạm vi cần bảo toàn |
| «Đổi JPEG sang PNG làm hình nét lại như gốc» | Dữ liệu mất trong lần mã hóa JPEG không thể tự phục hồi | PNG chỉ giữ tiếp tín hiệu được đưa vào lúc chuyển |
| «ZIP lần thứ hai sẽ luôn tiếp tục giảm dung lượng» | Tệp sau nén thường ít dư thừa dễ khai thác | Có thể không giảm hoặc tăng dung lượng |
| «Entropy 0,8 nghĩa là mọi ký hiệu luôn mã được bằng 0,8 bit» | Entropy là cận trung bình theo mô hình nguồn; có giới hạn mã từng ký hiệu | Xét mã theo khối/nguồn và chi phí phụ |
| «Không có thuật toán nào nén được chuỗi bit ngẫu nhiên cụ thể» | Không thể bảo đảm nén mọi chuỗi; từng chuỗi riêng biệt vẫn có thể có mã ngắn trong một hệ nào đó | Phân biệt bảo đảm cho tất cả đầu vào với trường hợp cụ thể |
| «Chất lượng 90 nghĩa là giữ 90% dữ liệu» | Thang quality khác nhau theo codec, không biểu diễn phần trăm dữ liệu được giữ | Dùng phép đo chất lượng và kiểm tra theo tác vụ |
| «Nén tệp là đã mã hóa bảo mật» | Nén không cung cấp cơ chế bảo vệ bí mật | Dùng mã hóa và xác thực phù hợp khi cần |

## 12. Bài tập tự luyện

### Bài 1 — Dự đoán kết quả RLE

Với cách mã hóa mỗi đoạn lặp bằng hai byte `(count, value)`, hãy dự đoán kích thước sau nén cho:

1. `b"AAAAAAAAAA"` (10 byte giống nhau).
2. `b"ABCDEFGH"` (8 byte khác nhau).
3. `b"AAABBBCCC"` (ba đoạn, mỗi đoạn ba byte).

**Đáp án đối chiếu:** lần lượt **2**, **16** và **6** byte, chưa tính header. Trong ví dụ thứ hai RLE tăng gấp đôi dung lượng vì mỗi byte riêng lẻ vẫn cần một cặp.

### Bài 2 — Tính tỷ số nén

Một tệp có kích thước 800 KiB, sau nén còn 200 KiB. Tính tỷ số nén và phần trăm tiết kiệm. Nếu tệp 200 KiB này lại tăng thành 204 KiB sau khi được nén lần nữa, lần nén thứ hai có giúp giảm kích thước không?

**Đáp án đối chiếu:** lần đầu **4:1**, tiết kiệm **75%**. Lần tiếp theo **tăng 4 KiB** so với dữ liệu đầu vào của vòng hai, nên không đem lại lợi ích về dung lượng.

### Bài 3 — Chọn nén theo hợp đồng dữ liệu

Với các mục sau, hãy chọn **cần lossless** hay **có thể xem xét lossy**, rồi giải thích:

- Bản sao lưu mã nguồn một phần mềm.
- Ảnh bìa bài viết web.
- Tệp chứa kết quả xét điểm học viên.
- Bản ghi cảm biến dùng để phát hiện vượt ngưỡng an toàn.

**Gợi ý:** mã nguồn và kết quả xét điểm đòi hỏi độ chính xác; ảnh bìa có thể chấp nhận sai khác nếu đạt yêu cầu hiển thị; với cảm biến phải xác định sai số được phép và rủi ro tại ngưỡng trước khi chấp nhận bất kỳ lượng tử hóa mất dữ liệu nào.

### Bài 4 — Giới hạn khả năng nén

Vì sao một thuật toán nén không mất dữ liệu không thể biến **mọi chuỗi 4 bit** thành chuỗi ngắn hơn 4 bit? Hãy đếm số đầu vào và số chuỗi đầu ra có độ dài 0, 1, 2 hoặc 3 bit.

**Đáp án:** có **16** chuỗi đầu vào, trong khi số mã ngắn hơn là `1 + 2 + 4 + 8 = 15`. Không thể ánh xạ 16 chuỗi vào 15 mã và vẫn giải mã duy nhất.

### Bài 5 — Entropy và phân bố

So sánh hai nguồn ký hiệu `A/B`:

- Nguồn I: `P(A)=P(B)=0,5`.
- Nguồn II: `P(A)=0,9`, `P(B)=0,1`.

Nguồn nào có entropy nhỏ hơn và có triển vọng nén trung bình tốt hơn nếu bộ mã biết phân bố?

**Gợi ý:** nguồn II có entropy xấp xỉ **0,469 bit/ký hiệu**, nhỏ hơn **1 bit/ký hiệu** của nguồn I. Không nên suy ra rằng mỗi ký hiệu A hoặc B riêng lẻ được mã hóa thành ít hơn một bit bằng mã tiền tố trên một ký hiệu.

### Bài 6 — Xác định đối tượng cần bảo toàn

Một người nhận ảnh JPEG có nhiễu nén, chuyển sang PNG, rồi thông báo «đã lưu lossless nên ảnh đã trở về bản gốc». Hãy chỉ ra lỗi lập luận và đề xuất quy trình lưu trữ khi cần bảo toàn tín hiệu để chỉnh sửa nhiều lần.

**Gợi ý:** PNG có thể bảo toàn ảnh **đã giải mã từ JPEG**, nhưng không tái tạo chi tiết bị mất trước đó. Nên giữ bản gốc chất lượng cao hoặc bản trung gian không mất dữ liệu và chỉ xuất bản JPEG/WebP/AVIF mất dữ liệu khi có nhu cầu.

### Bài 7 — Truyền dữ liệu qua mạng

Một ứng dụng gửi JSON dài 2 KiB. Bật nén gzip khiến gói nội dung giảm còn 900 byte nhưng tăng thêm thời gian nén/giải nén. Hãy nêu những thông tin cần đo để biết tổng thời gian phản hồi có giảm không.

**Gợi ý:** đo thời gian nén, giải nén, băng thông hiệu dụng, độ trễ mạng, mức sử dụng CPU và kích thước phản hồi thực gồm các chi phí giao thức liên quan. Kết quả phụ thuộc môi trường, không thể kết luận chỉ từ số byte.

## 13. Bảng kiểm trước khi lựa chọn nén

1. **Đối tượng cần giữ:** cần khôi phục byte gốc, pixel/mẫu tín hiệu, hay chỉ chất lượng đủ cho một tác vụ?
2. **Tính chính xác:** có thể chấp nhận sai số nào, tại phần dữ liệu nào và theo phép đo nào?
3. **Đặc điểm nguồn:** có chuỗi lặp, thiên lệch tần suất, phụ thuộc giữa các ký hiệu hoặc dữ liệu đã nén không?
4. **Chi phí phụ:** kích thước sau nén đã bao gồm header, bảng mã, từ điển và các thông tin giải mã cần thiết chưa?
5. **Hiệu năng:** tốc độ nén/giải nén, RAM, CPU, độ trễ, năng lượng và truy cập ngẫu nhiên có phù hợp không?
6. **Tương thích:** bên nhận có giải mã đúng codec, phiên bản, tham số và mô hình dữ liệu không?
7. **Kiểm chứng:** đã đối chiếu dữ liệu sau giải nén với đối tượng cần bảo toàn, hoặc kiểm tra chất lượng theo tiêu chí chấp nhận chưa?
8. **An toàn:** có giới hạn tài nguyên khi giải nén và bảo vệ dữ liệu nhạy cảm trong quy trình truyền/lưu không?

**Ghi nhớ:** nén không mất dữ liệu tìm cách **biểu diễn ngắn hơn nhưng khôi phục chính xác**; nén mất dữ liệu giảm thêm dung lượng bằng cách **cho phép gộp những giá trị khác nhau thành biểu diễn chung**, đánh đổi độ chính xác lấy dung lượng. Về mặt toán học, không thể làm ngắn **tất cả** các chuỗi bit mà vẫn giải mã được từng chuỗi duy nhất. Vì vậy, lựa chọn nén luôn phải xuất phát từ **đặc điểm dữ liệu, hợp đồng khôi phục, chất lượng yêu cầu và chi phí hệ thống**.
