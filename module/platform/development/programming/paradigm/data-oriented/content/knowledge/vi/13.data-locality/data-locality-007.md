# Gộp vòng lặp để tái sử dụng dữ liệu còn trong bộ nhớ đệm

Khi một chương trình xử lý tập dữ liệu lớn, cách sắp xếp các vòng lặp có thể ảnh hưởng đến lượng dữ liệu phải đọc/ghi, khả năng tái sử dụng dữ liệu trong bộ nhớ đệm và cơ hội vector hóa. **Gộp vòng lặp** (*loop fusion*, đôi khi gọi là *loop jamming*) kết hợp hai hoặc nhiều vòng lặp có miền lặp tương thích thành một vòng lặp chung. Nhờ đó, dữ liệu vừa được nạp hoặc tính toán có thể được dùng ngay cho phép xử lý kế tiếp, thay vì phải đi qua một lượt quét riêng.

Trong **Data Oriented Programming (DOP)**, mục tiêu không chỉ là giảm số vòng `for`, mà là tổ chức luồng dữ liệu theo cách phù hợp với tác vụ: dữ liệu được đọc có chủ đích, phép biến đổi có hợp đồng rõ và các giá trị trung gian được giữ lại khi còn hữu ích. Gộp vòng lặp có thể giảm lưu lượng bộ nhớ và tận dụng tính cục bộ, nhưng chỉ an toàn khi bảo toàn phụ thuộc dữ liệu và thứ tự tác dụng phụ. Nó cũng không phải lúc nào nhanh hơn: một vòng lặp quá phức tạp có thể làm tăng áp lực thanh ghi, giảm khả năng vector hóa hoặc khiến working set lớn hơn.

> **Ý chính:** Gộp vòng lặp là tối ưu **cách tổ chức phép duyệt**, không thay đổi ý nghĩa của dữ liệu. Trước khi gộp, hãy xác định miền lặp, quan hệ đọc/ghi, phụ thuộc giữa các lần lặp và chi phí bộ nhớ; sau đó kiểm tra kết quả và đo trên tải thực tế.

## 1. Tính cục bộ và dữ liệu còn được tái sử dụng

CPU không đọc từng giá trị trực tiếp từ RAM theo cách đơn giản như mã nguồn thể hiện. Bộ xử lý thường nạp dữ liệu theo các **cache line** vào những tầng cache (L1, L2, L3 hoặc các tầng tương đương tùy kiến trúc). Nếu một phép xử lý truy cập những địa chỉ gần nhau, nó có thể tận dụng **tính cục bộ không gian** (*spatial locality*). Nếu dữ liệu vừa được dùng lại trong khoảng thời gian ngắn, nó có thể tận dụng **tính cục bộ thời gian** (*temporal locality*).

Ví dụ, khi duyệt một mảng `float` liên tiếp, CPU thường có thể nạp trước một vùng chứa nhiều phần tử. Nếu chương trình đọc cùng một phần tử hoặc vùng dữ liệu cho một phép tính kế tiếp khi nó vẫn còn trong cache, lượt đọc sau có thể rẻ hơn so với phải lấy lại từ bộ nhớ xa hơn. Cache line thường có kích thước cố định theo phần cứng; 64 byte là giá trị phổ biến trên nhiều CPU hiện đại, nhưng không phải quy luật chung cho mọi nền tảng.

Một phép biến đổi dữ liệu thường có các chi phí:

- Đọc dữ liệu nguồn từ bộ nhớ.
- Tính toán và có thể ghi kết quả trung gian.
- Đọc lại dữ liệu trung gian ở bước kế tiếp.
- Ghi dữ liệu đầu ra cuối cùng.

Gộp vòng lặp có thể bỏ một lượt duyệt và giữ một giá trị trung gian trong thanh ghi hoặc cache. Lợi ích rõ nhất thường xuất hiện khi chương trình bị giới hạn bởi băng thông bộ nhớ (*memory-bound*) hoặc phải tạo một mảng trung gian lớn. Nếu tập dữ liệu đã nằm gọn trong cache, phép tính bị giới hạn bởi số phép toán, hoặc trình biên dịch đã tối ưu tốt, chênh lệch có thể nhỏ.

## 2. Ví dụ cơ bản: hai lượt xử lý một mảng

Giả sử ứng dụng xử lý điểm cảm biến. Bước đầu nhân từng giá trị với hệ số hiệu chuẩn `scale`; bước tiếp theo cộng độ lệch `bias` để tạo giá trị đầu ra. Dữ liệu đầu vào là `input`, kết quả sau hiệu chuẩn là `scaled`, và kết quả cuối là `output`.

### Hai vòng lặp tách rời

```cpp
#include <cstddef>
#include <stdexcept>
#include <vector>

void processSeparate(
    const std::vector<float>& input,
    std::vector<float>& scaled,
    std::vector<float>& output,
    float scale,
    float bias
) {
    if (input.size() != scaled.size() ||
        input.size() != output.size()) {
        throw std::invalid_argument("Kich thuoc mang khong khop");
    }

    for (std::size_t i = 0; i < input.size(); ++i) {
        scaled[i] = input[i] * scale;
    }

    for (std::size_t i = 0; i < scaled.size(); ++i) {
        output[i] = scaled[i] + bias;
    }
}
```

Các hàm minh họa giả định `input`, `scaled` và `output` là những buffer độc lập nếu cần giữ đồng thời cả ba kết quả. Nếu chúng có thể trỏ tới cùng vùng nhớ, phải quy định rõ quy tắc alias và điều chỉnh thứ tự đọc/ghi; đặc biệt không thể lưu đồng thời hai kết quả khác nhau vào cùng một mảng `scaled`/`output`.

Luồng xử lý:

```text
Lượt 1: input[i] ── nhân scale ──> scaled[i]
Lượt 2: scaled[i] ── cộng bias ──> output[i]
```

Với n phần tử, chương trình đi qua mảng hai lần. Mảng `scaled` được ghi ở lượt đầu và đọc lại ở lượt sau. Nếu `scaled` chỉ là dữ liệu tạm phục vụ bước kế tiếp, việc ghi rồi đọc lại mảng này có thể tạo lưu lượng bộ nhớ không cần thiết.

### Gộp thành một vòng lặp

```cpp
void processFused(
    const std::vector<float>& input,
    std::vector<float>& scaled,
    std::vector<float>& output,
    float scale,
    float bias
) {
    if (input.size() != scaled.size() ||
        input.size() != output.size()) {
        throw std::invalid_argument("Kich thuoc mang khong khop");
    }

    for (std::size_t i = 0; i < input.size(); ++i) {
        const float value = input[i] * scale;
        scaled[i] = value;
        output[i] = value + bias;
    }
}
```

Luồng mới:

```text
Với từng i:
input[i] ── nhân scale ──> value trong thanh ghi
                              ├──> scaled[i]
                              └── cộng bias ──> output[i]
```

Hai phép tính cho mỗi chỉ số được thực hiện gần nhau. `value` có thể được giữ trong thanh ghi để dùng cho cả hai kết quả; chương trình không cần đọc lại `scaled[i]` từ bộ nhớ để tính `output[i]`. Mảng `scaled` vẫn được ghi vì ví dụ giả định một thành phần khác cần kết quả trung gian.

Nếu `scaled` **không được dùng ở nơi khác**, ta có thể bỏ hẳn mảng trung gian:

```cpp
void processWithoutTemporary(
    const std::vector<float>& input,
    std::vector<float>& output,
    float scale,
    float bias
) {
    if (input.size() != output.size()) {
        throw std::invalid_argument("Kich thuoc mang khong khop");
    }

    for (std::size_t i = 0; i < input.size(); ++i) {
        output[i] = input[i] * scale + bias;
    }
}
```

Phương án cuối không tạo và không ghi `scaled`, nên giảm cả bộ nhớ đỉnh lẫn lưu lượng ghi/đọc trung gian. Nhưng chỉ được bỏ mảng đó nếu không có bên tiêu thụ nào cần giá trị đã hiệu chuẩn riêng. Tối ưu không được làm mất dữ liệu thuộc hợp đồng của một bước xử lý khác.

## 3. Lưu lượng bộ nhớ: vì sao gộp có thể giúp?

Giả sử có n phần tử `float`, mỗi phần tử 4 byte. Bỏ qua cache write-allocate, metadata, căn chỉnh và những khác biệt do phần cứng, có thể ước lượng payload cần truyền như sau:

| Cách xử lý | Đọc | Ghi | Tổng payload đọc/ghi |
|---|---:|---:|---:|
| Hai vòng lặp, giữ `scaled` | `input` 4n + `scaled` 4n | `scaled` 4n + `output` 4n | **16n byte** |
| Gộp vòng lặp, vẫn giữ `scaled` | `input` 4n | `scaled` 4n + `output` 4n | **12n byte** |
| Gộp vòng lặp, bỏ `scaled` | `input` 4n | `output` 4n | **8n byte** |

Với n = 10 triệu phần tử, ước lượng payload tương ứng là 160 MB, 120 MB và 80 MB. Đây là **ước lượng lưu lượng logic** chứ không phải số byte chắc chắn đi qua DRAM: cache có thể phục vụ một số lượt đọc, ghi có thể kích hoạt write-allocate, và hệ thống bộ nhớ có những hành vi khác tùy CPU/runtime. Tuy vậy, bảng cho thấy vì sao loại bỏ một mảng trung gian có thể có tác động đáng kể.

Gộp vòng lặp cũng giảm số lần kiểm tra điều kiện và tăng chỉ số vòng lặp. Tuy nhiên, chi phí điều khiển vòng lặp thường nhỏ so với lưu lượng dữ liệu trong một pipeline lớn. Không nên kết luận lợi ích chỉ từ việc “giảm hai vòng for thành một”; cần xác định chính **đọc/ghi trung gian và cache miss** có phải điểm nghẽn hay không.

## 4. Gộp vòng lặp cần bảo toàn phụ thuộc dữ liệu

Không phải hai vòng lặp liên tiếp nào cũng có thể gộp một cách trực tiếp. Cần xem xét **vòng lặp sau đọc những gì vòng lặp trước ghi**, và đọc ở chỉ số nào.

Trường hợp đơn giản có thể gộp:

```cpp
for (std::size_t i = 0; i < n; ++i) {
    temp[i] = input[i] * 2.0f;
}

for (std::size_t i = 0; i < n; ++i) {
    output[i] = temp[i] + 1.0f;
}
```

Mỗi `output[i]` chỉ cần `temp[i]`, và `temp[i]` được tạo từ `input[i]` cùng chỉ số. Có thể thay hai lượt bằng:

```cpp
for (std::size_t i = 0; i < n; ++i) {
    const float value = input[i] * 2.0f;
    temp[i] = value;
    output[i] = value + 1.0f;
}
```

Nhưng nếu vòng lặp sau đọc **phần tử tương lai** của mảng trung gian, gộp theo chỉ số i có thể sai:

```cpp
for (std::size_t i = 0; i < n; ++i) {
    temp[i] = input[i] * 2.0f;
}

for (std::size_t i = 0; i + 1 < n; ++i) {
    output[i] = temp[i + 1] + 1.0f;
}
```

Nếu gộp thành vòng lặp tăng dần rồi tính `output[i] = temp[i + 1] + 1`, tại thời điểm xử lý i thì `temp[i + 1]` chưa được tạo. Giá trị có thể chưa khởi tạo hoặc còn sót từ lần chạy trước. Việc gộp cần giữ được quan hệ phụ thuộc; có thể phải thay đổi lịch duyệt, giữ một vùng look-ahead hoặc không gộp.

Các câu hỏi cần trả lời trước khi fusion:

1. Hai vòng lặp có cùng miền chỉ số hay có thể chuyển đổi về cùng miền mà không đổi ý nghĩa?
2. Vòng lặp thứ hai có đọc phần tử cùng chỉ số, phần tử trước đó hay phần tử tương lai do vòng đầu tạo?
3. Có phần tử nào được đọc/ghi bởi nhiều iteration hay không?
4. Có tác dụng phụ như cập nhật biến tổng, ghi log, phát sự kiện, gọi hàm có trạng thái hoặc truy cập I/O khiến thứ tự quan sát được thay đổi không?
5. Hai vùng nhớ có thể alias (cùng trỏ tới một vùng) khiến phép ghi ở iteration này ảnh hưởng phép đọc ở iteration khác không?

Nếu chưa chứng minh được các điều kiện này, hãy giữ vòng lặp tách rời và kiểm thử/thiết kế lại thuật toán trước khi tối ưu.

## 5. Gộp vòng lặp và phép tính trên ảnh hai chiều

Một tình huống thực tế là xử lý ảnh hoặc ma trận. Mỗi pixel có thể được hiệu chỉnh độ sáng, sau đó giới hạn vào miền `[0, 255]`. Cách tách hai bước có thể tạo một mảng trung gian:

```cpp
for (std::size_t i = 0; i < pixelCount; ++i) {
    adjusted[i] = pixels[i] * gain + offset;
}

for (std::size_t i = 0; i < pixelCount; ++i) {
    output[i] = clampToByteRange(adjusted[i]);
}
```

Có thể kết hợp hai phép tính cho cùng pixel:

```cpp
for (std::size_t i = 0; i < pixelCount; ++i) {
    const float adjustedValue = pixels[i] * gain + offset;
    output[i] = clampToByteRange(adjustedValue);
}
```

Nếu `adjusted` chỉ là dữ liệu tạm, phương án gộp tránh tạo và đọc lại một mảng `float` trung gian. Với ảnh lớn, việc giảm một lượt đọc/ghi có thể đáng kể.

Tuy nhiên, với các phép lọc lân cận như blur hoặc convolution, mỗi pixel đầu ra có thể phụ thuộc vào nhiều pixel đầu vào xung quanh. Nếu một bước tạo ảnh trung gian rồi bước sau đọc các pixel lân cận từ ảnh đó, việc fusion đơn giản theo từng pixel không đủ: bước sau có thể cần những giá trị của hàng hoặc tile chưa được tính. Có thể phải dùng **tiling**, halo/border region hoặc bộ đệm dòng. Đó là bài toán lịch duyệt và tái sử dụng vùng lân cận, không chỉ là ghép hai vòng lặp cùng chỉ số.

## 6. Gộp vòng lặp khác với tiling và loop fission

Ba kỹ thuật có liên hệ nhưng giải quyết các vấn đề khác nhau:

| Kỹ thuật | Thao tác | Mục đích thường gặp |
|---|---|---|
| **Loop fusion** | Gộp nhiều vòng lặp thành một vòng lặp chung | Tái sử dụng dữ liệu vừa nạp, giảm mảng trung gian và lượt duyệt. |
| **Loop fission** | Tách một vòng lặp thành nhiều vòng lặp | Giảm working set của từng bước, tách nhánh/loại tác vụ hoặc giúp vector hóa tốt hơn. |
| **Loop tiling/blocking** | Chia miền lặp thành tile nhỏ rồi xử lý tile trước khi sang tile khác | Giữ tập dữ liệu làm việc trong cache và tái sử dụng dữ liệu lân cận. |

Ví dụ với hai vòng lặp độc lập trên cùng n phần tử, fusion là xử lý cả hai phép tính cho phần tử i rồi mới sang i+1. Tiling lại có thể chia 1 triệu phần tử thành các nhóm 1.024 phần tử và xử lý nhiều bước trên từng nhóm. Hai kỹ thuật có thể kết hợp, nhưng không đồng nghĩa: **fusion thay đổi số vòng lặp**, còn **tiling thay đổi thứ tự duyệt theo khối**.

Loop fission đôi khi tốt hơn fusion. Nếu một vòng lặp gộp nhiều nhánh và nhiều phép toán rất khác nhau, việc tách có thể tạo vòng lặp đơn giản hơn để compiler vectorize hoặc cho phép song song hóa từng bước. Tách vòng lặp cũng có thể giúp giảm áp lực thanh ghi và cải thiện instruction cache. Quyết định cần dựa trên workload và mã máy được tạo ra, không dựa trên quy tắc “ít vòng lặp luôn tốt”.

## 7. Khi nào gộp vòng lặp có thể làm chương trình chậm hơn?

Fusion có lợi khi dữ liệu dùng chung có thể tái sử dụng gần nhau về thời gian và vùng làm việc không vượt quá khả năng của cache/register. Nhưng gộp quá nhiều bước có thể tạo những vấn đề mới:

- **Áp lực thanh ghi (register pressure):** một iteration cần giữ nhiều giá trị trung gian; compiler có thể phải spill thanh ghi ra stack/bộ nhớ.
- **Vectorization kém hơn:** nhánh phức tạp, kiểu dữ liệu khác nhau hoặc phép tính không đồng dạng có thể khiến compiler khó vector hóa vòng lặp.
- **Working set lớn hơn:** một vòng lặp thực hiện nhiều tác vụ cùng lúc có thể chạm vào nhiều mảng hơn, làm dữ liệu hữu ích cạnh tranh trong cache.
- **Phân nhánh và điều kiện:** ghép các pipeline có điều kiện khác nhau có thể tạo nhiều nhánh bên trong vòng lặp nóng.
- **Song song hóa khó hơn:** các phụ thuộc mới hoặc tác dụng phụ xen kẽ có thể hạn chế việc chia iteration cho nhiều luồng.
- **Khó bảo trì:** một vòng lặp lớn chứa nhiều trách nhiệm có thể làm giảm khả năng đọc, kiểm thử và thay đổi độc lập.

Ví dụ, một bước tính thống kê chỉ cần `x` và `y`, còn bước tạo ảnh cần thêm `color`, `textureId` và trạng thái render. Gộp tất cả vào một vòng lặp có thể buộc CPU truy cập nhiều vùng dữ liệu hơn, dù một số iteration chỉ cần thống kê. Trong trường hợp đó, giữ các pipeline tách riêng có thể tốt hơn.

**Cân bằng thiết kế:** không nên fusion chỉ để giảm số dòng mã hoặc số vòng `for`. Hãy gộp khi có dữ liệu dùng chung thực sự, phụ thuộc an toàn và phép đo cho thấy giảm lưu lượng hoặc độ trễ. Nếu hai bước có vòng đời hoặc nhịp thực thi khác nhau, tách chúng có thể làm kiến trúc rõ ràng hơn.

## 8. Floating point và thứ tự tính toán

Gộp vòng lặp thường không thay đổi công thức toán học, nhưng compiler có thể thay đổi cách đánh giá biểu thức, đặc biệt với số thực dấu phẩy động. Ví dụ `a * scale + bias` có thể được tính bằng hai phép toán riêng hoặc dùng lệnh **FMA** (*fused multiply-add*) với một lần làm tròn. Kết quả có thể chênh lệch vài bit so với cách lưu `scaled[i]` xuống `float` rồi đọc lại và cộng `bias`.

Với nhiều ứng dụng mô phỏng, sai số nhỏ nằm trong dung sai đã quy định. Với ứng dụng yêu cầu tái lập kết quả từng bit, cần xác định rõ quy tắc làm tròn, cờ compiler cho phép contraction/reassociation, kiểu trung gian và thứ tự phép tính. Không nên tự khẳng định hai phiên bản luôn cho kết quả bitwise-identical chỉ vì biểu thức toán học giống nhau.

Thứ tự phép tính cũng quan trọng khi có phép cộng dồn dấu phẩy động: do tính kết hợp không tuyệt đối của số thực, chia lô hoặc thay thứ tự reduction có thể làm thay đổi kết quả. Gộp vòng lặp an toàn về chỉ số chưa chắc giữ nguyên bit của phép tổng hợp.

## 9. Lưu ý khi làm việc với AoS, SoA và AoSoA

Gộp vòng lặp và bố trí dữ liệu có thể bổ trợ nhau. Giả sử một mô phỏng lưu `position`, `velocity` và `mass`:

- Với **AoS**, fusion có thể cập nhật vị trí và vận tốc của cùng một entity trong một lượt, tận dụng việc các trường thuộc cùng bản ghi gần nhau.
- Với **SoA**, một vòng lặp có thể đọc liên tiếp `velocity` rồi ghi `position`; nếu các bước tiếp theo cũng dùng `velocity`, việc fusion có thể giữ các giá trị trong thanh ghi và giảm lượt quét cột.
- Với **AoSoA**, có thể fusion các phép tính trong một block rồi chuyển sang block tiếp theo, giữ working set nhỏ và phù hợp với SIMD.

Tuy nhiên, các lợi ích chỉ xuất hiện nếu thứ tự xử lý và quyền sở hữu dữ liệu được xác định. Khi nhiều system ECS cùng cập nhật component, fusion hai system có thể làm thay đổi thứ tự quan sát được hoặc xung đột ghi. Cần xem xét phụ thuộc giữa system, giai đoạn đồng bộ và dữ liệu nào được đọc/ghi trước khi kết hợp chúng.

Nếu dùng typed array hoặc AoSoA, bất biến của các cột/lane vẫn phải được bảo toàn: phần tử tại cùng chỉ số thuộc cùng entity, các lane cuối phải được mask/giới hạn đúng và các giá trị được dùng trong vòng lặp phải nằm trong miền hợp lệ. Fusion không sửa được dữ liệu sai hợp đồng.

## 10. Đo hiệu quả của loop fusion

Một benchmark có ý nghĩa phải so sánh **cùng kết quả**, **cùng dữ liệu**, **cùng điều kiện chạy** và tính cả chi phí trung gian nếu hệ thống thật phải trả chi phí đó.

Quy trình đề xuất:

1. **Xác định workload:** số phần tử n, kiểu dữ liệu, kích thước mảng, tỷ lệ nhánh, số lần pipeline chạy và dữ liệu có nằm trong cache hay không.
2. **Kiểm tra tương đương:** hai phiên bản phải tạo cùng kết quả theo dung sai nghiệp vụ; kiểm tra tập rỗng, n nhỏ, n không chia hết cho tile và giá trị biên.
3. **Đo riêng và đo đầu cuối:** tách thời gian kernel khỏi thời gian cấp phát/chuẩn bị buffer; đồng thời đo end-to-end nếu sản phẩm thực sự phải thực hiện tất cả các bước.
4. **Kiểm soát compiler:** dùng cùng phiên bản, cờ tối ưu, kiểu dữ liệu và cấu hình; tránh benchmark Debug so với Release.
5. **Lặp lại nhiều lần:** bỏ qua hoặc báo riêng giai đoạn warm-up, đo nhiều lần và xem median/percentile cùng độ phân tán.
6. **Theo dõi phần cứng:** nếu công cụ hỗ trợ, quan sát cache miss, băng thông bộ nhớ, IPC, số lệnh, branch miss, vectorization report và mức sử dụng CPU.
7. **Kiểm tra mã được tạo:** compiler có thể tự biến đổi hoặc vector hóa; đừng giả định mã nguồn tương ứng một-một với lệnh CPU.
8. **Thử cả fusion và fission:** với vòng lặp phức tạp, tách lại một số bước có thể cho kết quả tốt hơn.

Một bảng ghi kết quả nên phân biệt rõ:

| Phiên bản | Thời gian kernel | Bộ nhớ tạm | Lưu lượng/cache miss | Kết quả đúng |
|---|---:|---:|---:|---|
| Hai vòng lặp | Đo | Đo | Đo | Kiểm tra |
| Fusion, giữ intermediate | Đo | Đo | Đo | Kiểm tra |
| Fusion, bỏ intermediate | Đo | Đo | Đo | Kiểm tra |
| Fission/tiling khác | Đo | Đo | Đo | Kiểm tra |

Không điền số benchmark giả định. Một phép fusion có thể nhanh hơn trong bài toán lớn nhưng gần như không khác biệt ở tập nhỏ. Cũng có thể giảm bộ nhớ tạm nhưng không cải thiện độ trễ nếu tác vụ bị giới hạn bởi phép tính hoặc compiler đã tối ưu tương đương. Hãy ghi cả kích thước dữ liệu và môi trường phần cứng khi công bố kết quả.

## 11. Checklist trước khi gộp hai vòng lặp

- Hai vòng lặp có cùng hoặc có thể quy đổi về cùng miền chỉ số không?
- Có thể tính kết quả cho từng i mà không cần dữ liệu của iteration khác chưa được tạo không?
- Có vùng nhớ alias hoặc biến trạng thái chung khiến thứ tự đọc/ghi thay đổi không?
- Các tác dụng phụ như log, callback, I/O, atomic operation hoặc cập nhật bộ đếm có giữ nguyên thứ tự quan sát không?
- Giá trị trung gian có thật sự cần được lưu, hay có thể giữ trong biến cục bộ/register?
- Nếu bỏ mảng trung gian, có thành phần nào khác còn cần nó không?
- Vòng lặp sau fusion có quá nhiều nhánh/giá trị sống đồng thời, làm tăng register pressure hoặc cản trở vectorization không?
- Kết quả số thực có nằm trong dung sai đã thống nhất không?
- Benchmark đã tính cả chi phí tạo dữ liệu, chuyển đổi và bộ đệm chưa?

Nếu câu trả lời cho phụ thuộc dữ liệu hoặc tác dụng phụ chưa rõ, đừng gộp vội. Giữ hai bước tách biệt là lựa chọn hợp lệ cho đến khi có chứng minh và phép đo.

## 12. Bài tập vận dụng

Một pipeline phân tích cảm biến thực hiện ba bước trên một triệu mẫu:

1. Chuẩn hóa: `normalized[i] = raw[i] * scale + offset`.
2. Tính năng lượng: `energy[i] = normalized[i] * normalized[i]`.
3. Gắn nhãn: nếu `energy[i] > threshold` thì `alarm[i] = 1`, ngược lại bằng `0`.

Hãy thực hiện các yêu cầu sau:

1. Viết phiên bản ba vòng lặp tách rời và phiên bản fusion một vòng lặp. Nếu `normalized` được dùng để lưu báo cáo, hãy giữ nó; nếu không, hãy thử bỏ mảng trung gian.
2. Tính lượng payload đọc/ghi tối thiểu theo giả định mỗi `float` là 4 byte và `alarm` là 1 byte. So sánh các phiên bản, ghi rõ giả định về write-allocate/cache.
3. Nếu `energy[i]` cần dùng thêm `normalized[i-1]`, điều gì thay đổi trong điều kiện phụ thuộc? Fusion theo chỉ số đơn giản có còn hợp lệ không?
4. Nếu compiler vector hóa phiên bản tách rời tốt hơn phiên bản gộp do nhánh điều kiện, bạn sẽ đánh giá trade-off thế nào?
5. Nếu các mẫu được chia thành tile 256 phần tử, hãy giải thích điểm khác nhau giữa loop fusion và loop tiling.
6. Đề xuất benchmark đo kernel và end-to-end, bao gồm kiểm tra sai số số thực, cache miss và bộ nhớ tạm.

**Ghi nhớ:** Gộp vòng lặp giúp các phép biến đổi trên cùng phần tử diễn ra gần nhau, có thể tái sử dụng giá trị trong thanh ghi/cache và giảm lượt đọc/ghi dữ liệu trung gian. Nhưng fusion chỉ đúng khi phụ thuộc và tác dụng phụ được bảo toàn; nó có thể gây áp lực thanh ghi hoặc giảm vectorization nếu vòng lặp trở nên quá phức tạp. Trong DOP, hãy tổ chức pipeline theo luồng dữ liệu thực tế, giữ hợp đồng rõ ràng và dùng benchmark để quyết định gộp, tách hay chia tile.
