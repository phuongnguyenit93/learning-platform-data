# Biểu diễn dữ liệu có độ dài thay đổi trong bố trí theo cột

## 1. Vấn đề: một cột không phải lúc nào cũng chứa phần tử có kích thước cố định

Trong **Data Oriented Programming (DOP)**, ta làm rõ hình dạng và hợp đồng của dữ liệu, tách quy tắc xử lý khỏi cách lưu trữ và kiểm soát trạng thái biến đổi. Ở góc nhìn **Data-Oriented Design (DOD)**, ta còn chọn bố trí vật lý sao cho mẫu truy cập tận dụng tính cục bộ bộ nhớ, bộ nhớ đệm CPU, xử lý theo lô và, khi phù hợp, SIMD.

Một cột chứa các số nguyên 32 bit có thể rất đơn giản: mỗi giá trị chiếm 4 byte, địa chỉ phần tử thứ `i` là `base + 4*i`. Nhưng các giá trị sau không có kích thước cố định:

- Chuỗi UTF-8: `"An"`, `""`, `"Học"` có số byte khác nhau.
- Văn bản dài hoặc dữ liệu nhị phân: độ dài thay đổi theo bản ghi.
- Mảng lồng nhau: học viên A có 2 điểm, học viên B có 0 điểm, học viên C có 20 điểm.
- Một danh sách tag, danh sách ID hoặc tập sự kiện đi kèm mỗi hàng.

Nếu lưu mỗi hàng thành một object riêng chứa con trỏ đến chuỗi/mảng riêng, chương trình dễ viết nhưng phải quản lý nhiều lần cấp phát, vùng nhớ có thể rải rác và quét một cột có thể phải đi theo nhiều tham chiếu. **Bố trí theo cột (columnar layout)** tách từng trường thành vùng dữ liệu riêng, cho phép đọc những cột cần thiết mà không phải nạp mọi trường của một object.

Thử thách của bài này là: **làm sao lưu giá trị độ dài thay đổi trong các buffer liên tục mà vẫn xác định nhanh ranh giới giữa các hàng, phân biệt null với rỗng và kiểm soát cập nhật?**

Sau bài học, bạn có thể:

1. Giải thích mô hình `offsets + data + validity` cho chuỗi/bytes.
2. Đọc một hàng bằng hai offset, phân biệt chỉ số hàng với chỉ số byte.
3. Biểu diễn danh sách dài ngắn khác nhau bằng offset đến một mảng con.
4. Hiểu dictionary encoding, các chunk, việc chia sẻ buffer và vòng đời dữ liệu.
5. Phân tích chi phí truy cập, chèn/xóa, bộ nhớ và cơ hội xử lý theo lô.
6. Viết bộ mã hóa/giải mã và kiểm tra bất biến bằng TypeScript, rồi đo trên workload thực tế.

## 2. Từ dữ liệu theo hàng sang dữ liệu theo cột

Giả sử ta có bảng học viên:

| learnerId | name | tags |
|---|---|---|
| 101 | An | `["js", "data"]` |
| 102 | Bình | `[]` |
| 103 | null | `["simd"]` |

**Bố trí theo hàng (row-oriented / AoS)** thường gom tất cả thuộc tính của một học viên:

~~~typescript
type Learner = Readonly<{
  learnerId: number;
  name: string | null;
  tags: readonly string[];
}>;

const learners: readonly Learner[] = [
  { learnerId: 101, name: "An", tags: ["js", "data"] },
  { learnerId: 102, name: "Bình", tags: [] },
  { learnerId: 103, name: null, tags: ["simd"] },
];
~~~

Về mặt logic, cấu trúc này rõ ràng và có thể hoàn toàn phù hợp cho màn hình hiển thị từng học viên. Nhưng trong nhiều runtime, object, string và array có thể nằm ở nhiều vùng nhớ khác nhau. Không nên mặc định `Learner[]` của JavaScript là một dãy struct nhị phân liên tục giống C/C++.

**Bố trí theo cột (column-oriented / SoA)** tách các trường:

~~~text
learnerId: [101, 102, 103]           -> cột số cố định

name:      ["An", "Bình", null]        -> cột chuỗi biến độ dài

tags:      [["js","data"], [], ["simd"]]
                                       -> cột danh sách biến độ dài
~~~

Nhờ tách cột, một phép thống kê chỉ cần `learnerId` không nhất thiết phải đọc tên và tag. Nhưng để biểu diễn `name` và `tags` thật sự theo buffer liên tục, ta cần thêm **metadata chỉ ranh giới của từng giá trị**.

**Phân biệt quan trọng:** kiểu dữ liệu logic (`string | null`, `string[]`) không buộc phải giống bố trí trong RAM. Ứng dụng có thể nhận/trả object dễ hiểu và dùng columnar buffers ở tầng xử lý khối lượng lớn.

## 3. Ba buffer cơ bản: offsets, values và validity

Một cách phổ biến để lưu cột chuỗi có độ dài thay đổi là dùng:

1. **Offsets buffer:** mảng số nguyên biểu thị vị trí bắt đầu của mỗi giá trị trong vùng bytes.
2. **Values/data buffer:** một dãy byte nối nội dung các chuỗi theo thứ tự hàng.
3. **Validity bitmap (tùy chọn):** đánh dấu hàng nào có giá trị, hàng nào là `null`.

Xét bốn giá trị:

~~~text
row 0: "An"    -> UTF-8 dài 2 byte
row 1: ""      -> UTF-8 dài 0 byte
row 2: null    -> không có giá trị
row 3: "Học"   -> UTF-8 dài 5 byte
~~~

Mảng offsets có `N+1` phần tử cho `N` hàng:

~~~text
row index:       0      1      2      3
logical value:  "An"   ""     null   "Học"

offsets:       [0,     2,     2,     2,     7]
                |------|             |-------|
                  "An"                  "Học"

data bytes:     [41, 6E, 48, E1, BB, 8D, 63] (hexadecimal)
                 A   n   H    o-with-dot    c

validity bits: [1,     1,     0,     1]
                valid valid  null  valid
~~~

Ở đây ký tự `ọ` được mã hóa UTF-8 thành ba byte `E1 BB 8D`. Do đó, `"Học"` có 5 byte, mặc dù độ dài chuỗi tính theo các đơn vị ký tự của ngôn ngữ lập trình có thể khác. **Offset đang đếm byte, không đếm ký tự, code point hay grapheme.**

Giá trị của hàng `i` nằm trong đoạn **nửa mở**:

\[
\text{bytes}_i
=
\text{data}\big[\text{offsets}[i]:
\text{offsets}[i+1]\big)
\]

Độ dài theo byte:

\[
\text{lengthBytes}_i
=
\text{offsets}[i+1]-\text{offsets}[i]
\]

Việc tra cứu vị trí và độ dài của một hàng cần hai lần đọc offset, thường là `O(1)`, **nhưng giải mã chuỗi vẫn cần thời gian tỷ lệ với số byte của chuỗi đó**. Với giá trị `null`, ta xem bitmap trước và không giải mã dữ liệu.

### Vì sao cần cả bitmap?

Hàng 1 có chuỗi rỗng `""`, hàng 2 là `null`. Cả hai đều có `offsets[i] = offsets[i+1]`. Nếu chỉ nhìn offsets thì không phân biệt được “có giá trị nhưng rỗng” với “không có giá trị”. Một bit validity giải quyết điều đó.

Quy ước trong ví dụ: **bit 1 = có giá trị, bit 0 = null**. Bốn hàng `[1,1,0,1]` có thể được đóng gói vào byte `00001011` khi bit thấp nhất tương ứng hàng 0. Cách sắp bit cụ thể phải được thống nhất trong hợp đồng và khi trao đổi với thư viện khác.

## 4. Bất biến cần bảo vệ cho cột biến độ dài

Một định dạng offset/data chỉ an toàn khi có hợp đồng đủ chặt:

| Bất biến | Ý nghĩa |
|---|---|
| `offsets.length = N + 1` | Có vị trí đầu và cuối cho từng hàng |
| `offsets[0] = 0` | Bắt đầu tại đầu data buffer trong định dạng chuẩn của bài |
| `offsets[i] <= offsets[i+1]` | Mỗi đoạn có độ dài không âm |
| `offsets[N] = data.length` | Byte cuối cùng của vùng dữ liệu được xác định |
| Mọi offset trong khoảng `[0, data.length]` | Không đọc ra ngoài buffer |
| `validity.length = ceil(N/8)` | Có đủ bit để đánh dấu từng hàng |
| Null có hai offset bằng nhau trong dạng chuẩn | Không dành vùng byte cho hàng null |
| Các đoạn có giá trị giải mã được UTF-8 | Không ghép byte thành chuỗi lỗi hoặc vượt qua ranh giới một ký tự |

Đây là **quy ước chuẩn hóa của ví dụ học tập**. Một số định dạng/implementation thực tế cho phép offset đầu tiên khác 0 trong một view đã slice, hoặc có offset tùy ý ở các slot null. Khi đọc định dạng cụ thể, hãy làm theo hợp đồng của nó thay vì áp đặt mọi bất biến của ví dụ này.

### Offset 32 bit hay 64 bit?

Nếu dùng `Uint32Array`, mỗi offset chiếm 4 byte và giá trị lớn nhất là `2^32 - 1` byte (xấp xỉ 4,29 GB). Nhiều định dạng phổ biến dùng offset **int32 có dấu**, khi đó giới hạn dương nhỏ hơn, tối đa `2^31 - 1`; các biến thể offset 64 bit dành cho buffer lớn hơn.

Chọn kiểu offset theo **định dạng thực tế và thư viện tương thích**, không chỉ theo tên của kiểu. Với số hàng lớn hoặc payload khổng lồ, thường nên chia thành chunk để không cần một buffer liên tục vượt giới hạn runtime.

## 5. Ví dụ TypeScript: mã hóa cột UTF-8

Ta triển khai một ví dụ tự chứa dùng API chuẩn `TextEncoder`, `TextDecoder` và typed arrays. Ví dụ nhận dữ liệu đã qua xác thực kiểu cơ bản; validator cho input không tin cậy nên nằm ở bước trước.

~~~typescript
type Utf8Column = Readonly<{
  length: number;
  offsets: Uint32Array; // N + 1 phần tử
  values: Uint8Array;   // Các byte UTF-8 liên tục
  validity: Uint8Array; // 1 bit/hàng: 1 = có giá trị
}>;

function buildUtf8Column(
  rows: readonly (string | null)[]
): Utf8Column {
  if (!Number.isSafeInteger(rows.length) ||
      rows.length >= 0xFFFFFFFF) {
    throw new RangeError("Quá nhiều hàng cho ví dụ Uint32");
  }

  const encoder = new TextEncoder();
  const offsets = new Uint32Array(rows.length + 1);
  const validity = new Uint8Array(Math.ceil(rows.length / 8));
  const chunks: Uint8Array[] = [];
  let byteCount = 0;

  for (let i = 0; i < rows.length; i++) {
    const value = rows[i];
    if (value !== null) {
      if (typeof value !== "string") {
        throw new TypeError("Chỉ nhận string hoặc null");
      }
      const encoded = encoder.encode(value);

      if (encoded.length > 0xFFFFFFFF - byteCount) {
        throw new RangeError("Data buffer vượt giới hạn offset");
      }
      chunks.push(encoded);
      byteCount += encoded.length;
      validity[i >> 3] |= 1 << (i & 7);
    }
    offsets[i + 1] = byteCount;
  }

  const values = new Uint8Array(byteCount);
  let cursor = 0;
  for (const chunk of chunks) {
    values.set(chunk, cursor);
    cursor += chunk.length;
  }

  return {
    length: rows.length,
    offsets,
    values,
    validity
  };
}
~~~

Ý nghĩa từng bước:

1. Duyệt theo thứ tự hàng; `TextEncoder` chuyển chuỗi sang UTF-8.
2. Sau khi thêm bytes của hàng `i`, lưu tổng byte vào `offsets[i+1]`.
3. Với hàng không null, đặt bit validity tương ứng.
4. Với chuỗi rỗng, bit vẫn là 1 nhưng tổng byte không tăng.
5. Với null, không thêm byte và không đặt bit.
6. Cuối cùng cấp phát một vùng `Uint8Array` liên tục và sao chép các khối byte vào đó.

Việc dùng mảng `chunks` giúp code minh họa dễ hiểu, nhưng tạo nhiều cấp phát trung gian. Triển khai hiệu năng cao có thể dùng hai lượt (đếm rồi ghi), buffer có thể mở rộng, hoặc builder của thư viện chuyên dụng để giảm allocation.

### 5.1. Đọc một hàng

~~~typescript
function readUtf8At(
  column: Utf8Column,
  index: number
): string | null {
  if (!Number.isSafeInteger(index) ||
      index < 0 || index >= column.length) {
    throw new RangeError("Chỉ số hàng không hợp lệ");
  }

  const byteIndex = index >> 3;
  const bitMask = 1 << (index & 7);
  if ((column.validity[byteIndex] & bitMask) === 0) {
    return null;
  }

  const start = column.offsets[index];
  const end = column.offsets[index + 1];
  return new TextDecoder("utf-8", { fatal: true })
    .decode(column.values.subarray(start, end));
}

const column = buildUtf8Column(["An", "", null, "Học"]);
console.log([...column.offsets]); // [0, 2, 2, 2, 7]
console.log(readUtf8At(column, 0)); // "An"
console.log(readUtf8At(column, 1)); // ""
console.log(readUtf8At(column, 2)); // null
console.log(readUtf8At(column, 3)); // "Học"
~~~

`subarray(start, end)` tạo **view** trên vùng byte cũ, không sao chép bytes; `TextDecoder` chuyển vùng bytes đó thành chuỗi mới. Nếu một consumer chỉ cần chuyển tiếp bytes chứ không cần chuỗi, nó có thể tránh giải mã và làm việc với view, nhưng phải quản lý quyền sở hữu và vòng đời buffer gốc.

**Lưu ý:** `Readonly<Utf8Column>` không làm các phần tử `Uint8Array` hay `Uint32Array` bất biến tại runtime. Nếu module khác có tham chiếu tới các buffer và sửa một byte/offset, kết quả đọc có thể thay đổi. Muốn cung cấp snapshot bất biến cho mã ngoài, cần giới hạn truy cập, dùng bản sao hoặc thiết kế wrapper quản lý ownership.

## 6. Kiểm tra dữ liệu cột trước khi tin tưởng

Trong một hệ thống, buffers có thể đến từ file, truyền qua mạng hoặc thư viện bên ngoài. Chỉ vì chương trình nhận được `Uint32Array` không có nghĩa offset hợp lệ. Một bước kiểm tra cấu trúc cho định dạng **chuẩn của bài** có thể như sau:

~~~typescript
function validateUtf8Column(column: Utf8Column): void {
  const n = column.length;
  if (!Number.isSafeInteger(n) || n < 0 ||
      column.offsets.length !== n + 1 ||
      column.validity.length !== Math.ceil(n / 8)) {
    throw new Error("Sai kích thước các buffer");
  }

  if (column.offsets[0] !== 0 ||
      column.offsets[n] !== column.values.length) {
    throw new Error("Offset đầu/cuối không hợp lệ");
  }

  for (let i = 0; i < n; i++) {
    const start = column.offsets[i];
    const end = column.offsets[i + 1];
    if (start > end || end > column.values.length) {
      throw new Error("Offset không tăng hoặc vượt buffer");
    }

    const present =
      (column.validity[i >> 3] & (1 << (i & 7))) !== 0;
    if (!present && start !== end) {
      throw new Error("Null phải có độ dài bằng 0");
    }
  }
}
~~~

Hàm này kiểm tra tính toàn vẹn cấu trúc, **chưa xác minh toàn bộ chuỗi có UTF-8 hợp lệ**. Khi cần bảo đảm thêm, có thể giải mã từng đoạn `present` bằng `TextDecoder("utf-8", { fatal: true })` hoặc áp dụng một bộ kiểm tra UTF-8 chuyên dụng tại ranh giới nhập liệu. Cũng cần kiểm tra kiểu thực tế của các buffer nếu chúng được dựng từ dữ liệu `unknown`, giới hạn kích thước đầu vào và ngăn thao tác sửa buffer trong lúc kiểm tra/đọc.

Nếu định dạng nguồn dùng offset 64 bit hoặc slicing có `offsets[0] > 0`, không nên gọi nguyên validator của định dạng 32 bit chuẩn này; cần chuyển sang dạng chuẩn hoặc viết validator theo contract nguồn.

## 7. Danh sách biến độ dài: offset trỏ vào một cột con

Mô hình offsets không chỉ dành cho chuỗi. Một **List column** có thể chứa nhiều phần tử trên mỗi hàng bằng cách dùng một mảng offsets trỏ đến **phần tử trong cột con**, không phải byte.

Giả sử ba hàng là:

~~~text
row 0: [10, 20]
row 1: []
row 2: null
row 3: [30]

list offsets: [0, 2, 2, 2, 3]
child values: [10, 20, 30]
validity:      [1,  1, 0, 1]
~~~

Hàng 0 gồm `child[0:2]`, hàng 1 là danh sách rỗng `child[2:2]`, hàng 2 là null, hàng 3 có `child[2:3]`. Điểm phân biệt với chuỗi là offset đang tính **số phần tử con**, không phải số byte.

~~~typescript
type IntListColumn = Readonly<{
  length: number;
  offsets: Uint32Array;
  values: Int32Array;
  validity: Uint8Array;
}>;

const scores: IntListColumn = {
  length: 4,
  offsets: new Uint32Array([0, 2, 2, 2, 3]),
  values: new Int32Array([10, 20, 30]),
  validity: new Uint8Array([0b00001011])
};

function readIntList(
  c: IntListColumn,
  row: number
): Int32Array | null {
  if (!Number.isSafeInteger(row) || row < 0 || row >= c.length) {
    throw new RangeError("Hàng không hợp lệ");
  }
  if ((c.validity[row >> 3] & (1 << (row & 7))) === 0) {
    return null;
  }
  return c.values.subarray(c.offsets[row], c.offsets[row + 1]);
}
~~~

`readIntList` trả view có thể ghi. Điều đó tốt trong một pipeline sở hữu độc quyền vùng nhớ và cần tránh copy, nhưng không phù hợp nếu API hứa snapshot bất biến cho mọi caller. Khi cần trả dữ liệu độc lập, dùng `slice()` hoặc một wrapper chỉ đọc có ownership được quản lý.

### 7.1. Danh sách chuỗi và dữ liệu lồng nhiều cấp

Với một cột `tags: list<string>`, có thể dùng **hai tầng offset**:

~~~text
Rows:
  0: ["js", "data"]
  1: []
  2: ["simd"]

List offsets (đơn vị: số string): [0, 2, 2, 3]
         |
         v
Child string column:
  strings: ["js", "data", "simd"]
  UTF-8 offsets (đơn vị: byte): [0, 2, 6, 10]
  UTF-8 values: nối bytes "js" + "data" + "simd"
~~~

Để đọc tag của hàng 0:

1. Dùng list offsets lấy chỉ số chuỗi con từ 0 đến 2.
2. Với từng chuỗi con, dùng UTF-8 offsets để tìm vùng byte.
3. Giải mã các đoạn byte tương ứng.

Với danh sách chứa các list khác, kỹ thuật này có thể được lặp lại theo tầng. Mỗi tầng cần quy tắc validity, offset và giới hạn kích thước riêng. Cấu trúc vật lý của một nested columnar format thực tế có thể bao gồm thêm metadata và cấp độ lồng, nhưng nguyên lý cơ bản vẫn là **tách chỉ mục ranh giới khỏi dữ liệu con liên tục**.

## 8. Null, chuỗi rỗng, danh sách rỗng và giá trị thiếu

Bốn khái niệm thường bị gộp sai:

| Trường hợp | Ngữ nghĩa | Biểu diễn cột thường dùng |
|---|---|---|
| `null` | Có trường nhưng không có giá trị | Validity bit = 0 |
| Chuỗi rỗng `""` | Có chuỗi với 0 byte | Validity bit = 1; hai offsets bằng nhau |
| Danh sách rỗng `[]` | Có list với 0 phần tử | Validity bit = 1; hai list offsets bằng nhau |
| Trường hoàn toàn vắng mặt | Không có trường trong schema/bản ghi nguồn | Cần quy tắc schema evolution, default hoặc sentinel riêng |

Một cột đã được cấp schema không tự phân biệt “không gửi trường” với “gửi null” nếu quá trình chuẩn hóa đã chuyển cả hai về cùng giá trị. Nếu nghiệp vụ cần giữ khác biệt, phải thiết kế hợp đồng đầu vào và metadata thích hợp.

Không dùng `offsets[i] === offsets[i+1]` để suy ra null, bởi chuỗi rỗng và list rỗng cũng có độ dài 0. Ngược lại, khi chỉ có dữ liệu không null, cột có thể bỏ validity bitmap để tiết kiệm không gian nếu schema và implementation hỗ trợ.

## 9. Dictionary encoding cho nhiều giá trị lặp

Khi một cột có rất nhiều giá trị nhưng số giá trị **khác nhau** ít, ta có thể giữ một **dictionary** các chuỗi độc nhất rồi lưu mã số cho mỗi hàng.

Ví dụ:

~~~text
Rows:
  ["active", "pending", "active", "active", "pending"]

Dictionary (index -> value):
  0 -> "active"
  1 -> "pending"

Row codes: [0, 1, 0, 0, 1]
~~~

Dictionary có thể được biểu diễn như một cột UTF-8 với offsets và data; cột chính chỉ cần một mảng số nguyên mã. Độ lớn sơ bộ:

\[
\text{bytes} \approx N \times \text{bytesPerCode}
+ \text{dictionaryData}
+ \text{dictionaryOffsets}
+ \text{validity}
\]

Khi `N` rất lớn và cardinality thấp, encoding này có thể giảm đáng kể byte phải lưu/đọc. Nó cũng cho phép lọc nhanh theo mã số mà không phải giải mã mọi chuỗi.

Đánh đổi cần cân nhắc:

- Tốn chi phí tạo dictionary và ánh xạ chuỗi sang code.
- Nếu phần lớn chuỗi đều khác nhau, dictionary có thể làm dữ liệu lớn hơn.
- Cần thống nhất ý nghĩa code giữa các chunk; code 0 ở chunk A không nhất thiết trỏ cùng chuỗi với code 0 ở chunk B.
- Null cần quy tắc rõ: bitmap riêng hoặc sentinel được dành riêng và không va chạm code hợp lệ.
- Khi dictionary thay đổi, mã số có thể cần ánh xạ lại nếu không có chính sách ổn định.

**Không tự cho rằng dictionary encoding luôn nhanh hơn**. Nó giúp các phép lọc/tổng hợp trên giá trị lặp, nhưng việc lấy chuỗi theo từng hàng có thêm bước tra cứu.

## 10. Những cách biểu diễn khác và đánh đổi

| Biểu diễn | Ưu điểm | Hạn chế |
|---|---|---|
| Mỗi hàng giữ con trỏ đến string riêng | Dễ sửa từng giá trị, mô hình object trực quan | Nhiều cấp phát, pointer chasing, overhead và locality kém hơn trong một số workload |
| Mảng ô cố định, padding đến độ dài tối đa | Tính vị trí nhanh, không cần offset | Lãng phí lớn khi độ dài dao động, khó hỗ trợ giá trị dài |
| `offsets + contiguous values` | Gọn, quét tuần tự, hai offset xác định đoạn | Chèn/sửa độ dài có thể phải dời suffix và cập nhật nhiều offset |
| `(start, length)` riêng cho từng hàng | Dễ trỏ đến những vùng dữ liệu không liên tiếp | Metadata có thể lớn hơn offsets N+1; cần quản lý lifetime và phân mảnh |
| Dictionary codes + dictionary values | Tiết kiệm với cardinality thấp, lọc bằng mã | Tốn bước mã hóa/giải mã và tra cứu dictionary |
| Chunked variable-length columns | Giới hạn buffer mỗi chunk, hỗ trợ streaming và parallelism | Metadata/chỉ mục chunk, xử lý biên và truy vấn xuyên chunk phức tạp hơn |
| Blob bên ngoài và ID tham chiếu | Không phải mang payload rất lớn vào RAM | I/O phụ, mất locality, phải quản lý lỗi và vòng đời blob |

Chọn cách biểu diễn sau khi xác định rõ **đọc nhiều hay ghi nhiều, lọc hay giải mã, số hàng, phân bố độ dài, tỷ lệ null và phạm vi cập nhật**.

### 10.1. Liên hệ với Arrow và Parquet

Trong nhiều định dạng columnar ở bộ nhớ, cách tổ chức **offset buffer + values buffer + validity bitmap** là một mô hình quan trọng (ví dụ họ định dạng mảng kiểu Arrow). Tuy nhiên, mỗi thư viện/định dạng có quy tắc offset, căn chỉnh, validity và slicing riêng.

Định dạng lưu trữ trên đĩa như Parquet có thể dùng encoding, dictionary, pages và cơ chế biểu diễn cấu trúc lồng (ví dụ definition/repetition levels), không phải luôn là việc ghi nguyên các buffer giống hệt layout trong RAM. Cần tách rõ **mô hình logic**, **bố trí trong RAM**, **định dạng tệp** và **protocol truyền dữ liệu**.

## 11. Slicing và zero-copy: nhanh nhưng cần quản lý ownership

Một lợi ích của bố trí offset là lấy vùng byte của chuỗi qua `subarray` mà không cần sao chép:

~~~typescript
const start = column.offsets[0];
const end = column.offsets[1];
const view: Uint8Array = column.values.subarray(start, end);
~~~

`view` chia sẻ cùng `ArrayBuffer` với `column.values`. Sửa `view[0]` sẽ sửa dữ liệu gốc; buffer gốc bị chuyển quyền (transfer/detach) cũng có thể khiến view không còn sử dụng được theo hợp đồng runtime. Vì vậy “zero-copy” không đồng nghĩa “miễn phí” hoặc “bất biến”.

### 11.1. Slice một số hàng

Giả sử cần lấy các hàng từ `from` đến `to` (không gồm `to`). Có ít nhất hai cách:

1. **View có base offset:** giữ offsets gốc, data gốc và một `rowOffset`; lúc đọc, truy cập `offsets[rowOffset+i]`. Có ít copy nhưng metadata/phép truy cập phải hiểu offset không bắt đầu từ 0.
2. **Chuẩn hóa một cột mới:** lấy vùng byte tương ứng, trừ `base = offsets[from]` khỏi các offset và dựng bitmap mới cho đúng số hàng. Cần copy metadata; copy bytes hay giữ view tùy yêu cầu ownership.

Ví dụ cột gốc `offsets = [0, 2, 2, 2, 7]`, slice hàng 1–3 (hai hàng `""` và `null`) có offsets logic mới `[0,0,0]`, bitmap `[1,0]`. Slice hàng 2–4 có offsets logic `[0,0,5]`, bitmap `[0,1]`.

**Lỗi thường gặp:** lấy `offsets[from:to+1]` rồi giữ nguyên data chỉ chứa đoạn mới nhưng **không trừ base offset**. Khi đó truy cập sẽ đọc sai byte hoặc vượt buffer.

### 11.2. Bộ nhớ đệm và các bản sao bất biến

Nếu một cột được chia sẻ cho nhiều worker hoặc API consumer, hãy quyết định:

- Ai sở hữu bộ nhớ, ai được ghi và khi nào buffer hết hiệu lực?
- View có được tồn tại sau khi parent column/chunk bị giải phóng không?
- Worker có được chuyển/transfer buffer sang thread khác không?
- Có cần sao chép khi phát dữ liệu qua trust boundary để tránh alias mutable?

Với shared memory, bảo đảm bất biến/tính nhất quán còn có thể cần giao thức đồng bộ. Việc chỉ đọc offset trước rồi đọc bytes sau không đảm bảo snapshot nhất quán nếu thread khác đang sửa buffer.

## 12. Chunking và dữ liệu rất lớn

Một data buffer khổng lồ có thể gặp giới hạn kích thước typed array, giới hạn offset hoặc tạo áp lực cấp phát. **Chunking** chia cột theo các nhóm hàng; mỗi chunk có offsets, data và validity riêng.

~~~text
Dataset: 1,000,000 rows

Chunk 0: rows [0..65535]
  offsets_0 | data_0 | validity_0

Chunk 1: rows [65536..131071]
  offsets_1 | data_1 | validity_1

...

Chunk K: remaining rows
  offsets_K | data_K | validity_K
~~~

Mỗi chunk có thể giữ `offsets[0]=0` theo hệ tọa độ nội bộ của chunk. Cần metadata tổng số hàng/điểm bắt đầu để ánh xạ **global row index → chunk + local row index**.

Lợi ích:

- Giới hạn kích thước mỗi lần cấp phát và phạm vi offset.
- Hỗ trợ streaming: xử lý chunk xong có thể giải phóng hoặc ghi ra ngoài.
- Dễ chia công việc cho nhiều luồng khi các chunk có ownership riêng.
- Cho phép nén/encoding khác nhau theo chunk nếu định dạng chấp nhận.

Đánh đổi:

- Thêm bảng chỉ mục chunk và xử lý truy cập xuyên chunk.
- Nhiều chunk quá nhỏ tăng metadata, overhead gọi hàm và giảm khả năng xử lý liên tục.
- Một giá trị cực dài có thể vẫn không vừa một chunk; khi đó cần giới hạn, chunk dữ liệu bản thân giá trị hoặc cơ chế blob riêng.
- Nếu mã dictionary được xây độc lập, phải xử lý ánh xạ dictionary giữa các chunk.

**Không có kích thước chunk lý tưởng cho mọi hệ thống.** Tùy workload cần cân bằng locality, parallelism, latency, chi phí copy, độ dài tối đa và bộ nhớ khả dụng.

## 13. Cập nhật dữ liệu biến độ dài: khác xa cập nhật số cố định

Đối với `Int32Array`, thay một phần tử thường là ghi đúng 4 byte tại một vị trí. Nhưng với chuỗi dài ngắn khác nhau, thay hàng `i` từ 3 byte thành 300 byte có thể cần:

1. Cấp phát vùng data lớn hơn hoặc dời các byte phía sau.
2. Cập nhật offsets của nhiều hàng phía sau.
3. Đảm bảo reader không quan sát trạng thái đang được sửa nửa chừng.
4. Cập nhật validity nếu chuyển từ null sang có giá trị hoặc ngược lại.

Với một buffer liên tục, cập nhật giữa cột có thể tốn `O(B_tail + N_tail)`, trong đó `B_tail` là số byte phía sau cần di chuyển và `N_tail` là số offset cần sửa. Do đó, bố trí này đặc biệt phù hợp với **đọc/quét nhiều, ghi theo lô, append hoặc xây xong rồi dùng**.

### 13.1. Một số chiến lược cập nhật

| Chiến lược | Khi nào có thể phù hợp | Đánh đổi |
|---|---|---|
| Dựng lại cả chunk (copy-on-write) | Chunk vừa phải, cần snapshot ổn định | Copy chunk và tăng chi phí cấp phát |
| Append-only và đánh dấu bản cũ | Ghi nhiều, có quy trình compaction | Tốn chỗ cho dữ liệu cũ, đọc phải xử lý version/tombstone |
| Delta buffer / overlay các thay đổi | Số hàng sửa ít so với số hàng đọc | Phải hợp nhất overlay khi đọc hoặc compact |
| Mutable builder rồi freeze sau batch | Có giai đoạn tạo dữ liệu rõ ràng | Không cho nhiều reader đồng thời thấy trạng thái chưa hoàn tất |
| Blob riêng cho giá trị quá dài | Payload lớn, cập nhật độc lập | I/O thêm và mất ưu điểm contiguous scan |

Một wrapper chỉ đọc không tự bảo vệ người đọc khỏi writer đang thay đổi buffer. Cần cơ chế ownership, snapshot/version hoặc đồng bộ phù hợp. Trong DOP, việc **tách phép xử lý khỏi nơi duy trì trạng thái** giúp phép biến đổi có thể nhận snapshot cũ và tạo chunk mới rồi publish nguyên tử.

## 14. Phân tích chi phí bộ nhớ bằng số cụ thể

Giả sử có **1.000.000** chuỗi, mỗi chuỗi trung bình **12 byte UTF-8**, và dùng:

- `Uint32` cho mỗi offset: 4 byte.
- Validity bitmap: 1 bit/hàng.
- Data buffer nối các chuỗi, không có padding.

Kích thước tối thiểu minh họa:

| Thành phần | Công thức | Kích thước |
|---|---|---|
| Offsets | `(N+1)*4` | 4.000.004 byte |
| Data | `N*12` | 12.000.000 byte |
| Validity | `ceil(N/8)` | 125.000 byte |
| **Tổng** | Cộng ba phần | **16.125.004 byte (~16,13 MB)** |

Đây là ước lượng trong trường hợp chuỗi trung bình 12 byte và mọi dữ liệu được nối liên tục. Chưa tính metadata object/typed arrays, alignment, allocator, temporary buffers, null distribution, compression hay indexing phụ. Nếu cột **không cho null**, có thể bỏ bitmap khi contract cho phép.

So sánh, lưu mỗi chuỗi thành object/string riêng có thể có thêm con trỏ, header, dung lượng cấp phát làm tròn và phân mảnh, nhưng chi phí thực tế phụ thuộc runtime. Không nên tự tuyên bố một tỷ lệ tiết kiệm cố định khi chưa đo.

### 14.1. Chi phí thời gian

| Thao tác | Đặc tính chi phí |
|---|---|
| Xác định đoạn byte của hàng `i` | `O(1)` nhờ đọc hai offset |
| Giải mã chuỗi hàng `i` | `O(L_i)` theo số byte chuỗi |
| Quét mọi chuỗi | `O(N + B)` với `B` là tổng số byte phải xử lý/giải mã |
| Dựng cột theo builder ví dụ | `O(N + B)` thời gian và bộ nhớ phụ cho các chunks |
| Chèn chuỗi dài khác vào giữa buffer | Có thể dời suffix và sửa offsets; tệ nhất `O(N + B)` |
| Lọc chỉ theo cột số khác | Có thể không phải giải mã cột chuỗi |
| So sánh dictionary code | Có thể dùng số nguyên sau khi mapping giá trị cần tìm |

Các biểu thức là ước lượng thuật toán, không phải thời gian chạy trên CPU cụ thể. Với dữ liệu lớn, băng thông bộ nhớ, cache, allocation và vectorization cũng quan trọng.

## 15. Hệ quả với locality, batch và SIMD

### 15.1. Truy cập tuần tự

Khi quét toàn bộ một cột UTF-8, offsets nằm liên tục, validity compact và data bytes cũng liên tục. Chương trình có thể duyệt theo block, prefetch tốt hơn so với theo hàng phải đi qua nhiều con trỏ đến từng string.

Tuy nhiên, mỗi chuỗi cần xác định ranh giới và có thể giải mã; xử lý không đơn giản như cộng một `Float32Array`.

### 15.2. Truy cập ngẫu nhiên

Tra cứu một hàng cần hai offset và đọc một vùng byte có độ dài khác nhau. Với những hàng rải rác, các vùng data có thể nằm xa nhau trong cache/DRAM, khiến lợi ích locality giảm. Nếu workload chủ yếu là lookup ngẫu nhiên theo ID, có thể cần index và cách phân vùng phù hợp; không mặc định columnar nhanh hơn row-oriented.

### 15.3. Xử lý theo lô

Một kernel có thể xử lý các hàng theo chunk: kiểm tra bitmap, đọc offsets, áp dụng điều kiện trên độ dài, sau đó chỉ giải mã các chuỗi cần thiết. Cách **late materialization** này tránh dựng string object cho mọi hàng khi phần lớn bị loại bởi bộ lọc.

Ví dụ muốn tìm các tên có độ dài UTF-8 không quá 10 byte, ta có thể kiểm tra:

~~~typescript
function countNonNullShortBytes(
  c: Utf8Column,
  limitBytes: number
): number {
  let result = 0;
  for (let i = 0; i < c.length; i++) {
    if ((c.validity[i >> 3] & (1 << (i & 7))) === 0) continue;
    const byteLength = c.offsets[i + 1] - c.offsets[i];
    if (byteLength <= limitBytes) result++;
  }
  return result;
}
~~~

Phép kiểm tra này không giải mã UTF-8, nhưng **độ dài byte không phải độ dài ký tự hiển thị**. Nếu nghiệp vụ yêu cầu “tối đa 10 ký tự/grapheme”, không thể thay bằng ngưỡng 10 byte. Cần dùng quy tắc đếm ký tự được công bố trong hợp đồng.

### 15.4. SIMD

SIMD hữu ích khi thao tác giống nhau áp dụng lên nhiều giá trị cùng kiểu trong các mảng liên tục. Offsets, codes dictionary, bitmap và các cột số có thể cung cấp đầu vào thuận tiện cho kỹ thuật vector hóa.

Nhưng giải mã chuỗi biến độ dài có ranh giới khác nhau và có thể phát sinh nhánh. Một số kỹ thuật xử lý byte/vector chuyên dụng có thể giúp, song không có nghĩa cứ đổi sang offset buffer là tự động có SIMD. Đo sau khi compiler và runtime áp dụng tối ưu thực sự.

## 16. Benchmark như thế nào cho công bằng?

Một benchmark hữu ích phải gắn với **truy vấn thật**. Đừng chỉ so số byte cấp phát khi mục tiêu là p95 latency của API, hoặc chỉ đo tốc độ decode khi workload thực tế chủ yếu lọc trên cột số.

Hãy chuẩn bị các tình huống:

| Workload | Điều cần đo |
|---|---|
| Đọc toàn bộ tên thành string | Thời gian decode, allocation, GC, thông lượng |
| Chỉ lấy độ dài byte hoặc đếm null | Có thể tránh decode, lượng dữ liệu đọc và thời gian quét |
| Lấy 1.000 hàng ngẫu nhiên | Cache miss, latency lookup, số lần truy cập và copy |
| Lọc theo mã trạng thái lặp nhiều | Dictionary encoding có giúp không? |
| Thay đổi 1% chuỗi ở giữa | Chi phí copy/rebuild chunk và publish snapshot |
| Append 100.000 hàng | Tốc độ builder, bộ nhớ cực đại, kích thước chunk |
| Xử lý danh sách lồng nhau | Chi phí hai tầng offsets, fan-out, null/empty handling |

**Điều kiện đo:**

1. Dùng cùng bộ dữ liệu về số hàng, phân bố độ dài, độ dài cực đại, cardinality và tỷ lệ null.
2. Phân biệt chi phí **xây cột**, **quét**, **giải mã** và **chuyển định dạng**.
3. Warm-up, lặp nhiều lần, thống kê median/p95 và ghi runtime/CPU/bộ nhớ.
4. Chống compiler/JIT loại bỏ công việc bằng cách sử dụng hoặc kiểm tra kết quả.
5. Đo kích thước data thật, metadata, cấp phát tạm, GC và độ trễ đầu cuối.
6. Thử nhiều kích thước chunk, mức song song và tỷ lệ truy cập ngẫu nhiên.
7. Xác nhận cả hai cách biểu diễn trả kết quả giống nhau, gồm null, rỗng và Unicode.

Một kết luận hợp lý có dạng: “với workload lọc theo mã trạng thái trên N hàng, dictionary code giảm bytes phải đọc và cải thiện thời gian sau warm-up”, kèm số đo và cấu hình. Tránh kết luận “columnar luôn nhanh hơn” cho mọi thao tác.

## 17. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng độ dài JavaScript string làm số byte UTF-8 | Offset sai với ký tự đa byte | Mã hóa trước bằng `TextEncoder`, dùng byte length |
| Chỉ có offsets, không có bitmap nhưng cần null | Không phân biệt null với giá trị rỗng | Định nghĩa validity hoặc một encoding null có hợp đồng rõ |
| Quên phần tử offset thứ `N+1` | Không biết ranh giới cuối cùng | Dùng `N+1` offsets cho `N` hàng |
| Không kiểm tra monotonicity và bounds | Đọc sai hoặc vượt vùng nhớ | Validate offset trước khi giải mã |
| Dùng `Uint32` nhưng hệ trao đổi mong int32 | Sai giới hạn hoặc diễn giải binary | Thống nhất signedness, endianness và version của định dạng |
| Cắt slice nhưng không trừ base offset | Đọc nhầm byte sau khi slice | Dùng view-aware indexing hoặc chuẩn hóa offsets |
| Cho caller sửa typed array đang chia sẻ | Snapshot và phép tính có thể đổi âm thầm | Ownership, wrapper/copy, publish version nguyên tử |
| Giải mã mọi chuỗi dù chỉ lọc theo mã hoặc độ dài byte | Tăng allocation và CPU | Lọc trước; materialize chuỗi sau |
| Dùng dictionary khi mọi giá trị gần như duy nhất | Tốn bảng tra cứu và metadata | Đo cardinality, kích thước và truy vấn |
| Cập nhật chuỗi ở giữa như ghi 4 byte số nguyên | Không dự tính dịch bytes/offsets | Rebuild chunk, delta hoặc append-only |
| Giữ một data buffer khổng lồ | Chạm giới hạn offset hoặc allocator | Chunking, giới hạn giá trị lớn |
| Đánh đồng Arrow trong RAM với Parquet trên đĩa | Sai về buffer, encoding và nested schema | Đọc contract từng format, tách logic/physical |
| Tin `readonly` biến typed array thành bất biến sâu | Vẫn có thể sửa phần tử qua alias | Quản lý sở hữu và quyền ghi |

## 18. Quy trình thiết kế một cột có độ dài thay đổi

**Bước 1 — Nêu hợp đồng logic.** Trường là `string`, `binary`, `list<number>`, `list<string>` hay cấu trúc lồng? Cho phép null không, rỗng có ý nghĩa gì?

**Bước 2 — Phân tích workload.** Đọc cả hàng hay chỉ vài cột? Quét hay lookup ngẫu nhiên? Có lọc theo giá trị, độ dài, tiền tố hoặc equality không?

**Bước 3 — Chọn encoding.** Offset/data đơn giản, dictionary cho cardinality thấp, hoặc cơ chế blob riêng với giá trị cực lớn. Tách quyết định này khỏi API nghiệp vụ.

**Bước 4 — Chọn offset và giới hạn.** Signed/unsigned 32 hay 64 bit, byte order, số hàng tối đa, số byte tối đa, kích thước chunk và chính sách khi vượt giới hạn.

**Bước 5 — Định nghĩa các buffer.** Offset count, validity bit order, data buffer, metadata của nested list và cách bảo vệ null/empty.

**Bước 6 — Bảo vệ bất biến.** Offset tăng, không vượt giới hạn; UTF-8 hợp lệ; mỗi tầng nested có chỉ số đúng; dữ liệu được xác thực ở biên.

**Bước 7 — Quy định ownership và cập nhật.** Builder mutable trong giai đoạn tạo, snapshot chia sẻ sau publish, copy-on-write/overlay/compaction khi sửa.

**Bước 8 — Đo và kiểm thử.** Dùng dữ liệu Unicode, độ dài 0, null, chuỗi lớn, chunk boundary, truy cập ngẫu nhiên và trường hợp ghi đồng thời.

## 19. Bài tập thực hành

### Bài tập A — Tính offsets bằng tay

Với hàng `["A", "", null, "Việt"]`, hãy mã hóa UTF-8, tính mảng offsets, data bytes và validity. Chỉ rõ vì sao không dùng `string.length` để suy ra số byte. Thử đọc từng hàng từ hai offset.

**Tiêu chí đạt:** offsets có `N+1` phần tử, byte cuối cùng khớp data length, null khác empty và dữ liệu Unicode được đọc đúng.

### Bài tập B — Viết encoder/decoder

Triển khai `buildUtf8Column` và `readUtf8At` rồi bổ sung kiểm thử: không hàng, toàn null, toàn rỗng, ký tự có dấu, emoji, hàng lớn hơn giới hạn và offset bị sửa thành không tăng.

**Tiêu chí đạt:** output không sai ranh giới; decoder dùng UTF-8 đúng và báo lỗi offset khi dữ liệu không hợp lệ.

### Bài tập C — List của string

Biểu diễn `[["a", "bb"], [], null, ["ccc"]]` bằng list offsets, list validity, child UTF-8 offsets và child bytes. Viết cách đọc hàng 3 mà không giải mã những hàng khác.

**Tiêu chí đạt:** hai lớp offset có đơn vị khác nhau: list offset đếm số phần tử, string offset đếm byte.

### Bài tập D — Dictionary và chi phí bộ nhớ

Tạo một triệu giá trị trạng thái chỉ thuộc `{"new", "done", "error"}` và một triệu chuỗi tên gần như không trùng. So sánh kích thước plain UTF-8 column với dictionary encoding, gồm data, offsets, validity và codes.

**Tiêu chí đạt:** chỉ ra vì sao cardinality thấp có thể hưởng lợi, nhưng cardinality cao có thể không; không bỏ qua metadata.

### Bài tập E — Benchmark và cập nhật

Cho một cột 500.000 chuỗi có độ dài phân bố không đều. Đo quét độ dài byte, giải mã toàn bộ và truy cập ngẫu nhiên 10.000 hàng. Sau đó thay 1% giá trị và so sánh dựng lại toàn bộ với dựng lại từng chunk.

**Tiêu chí đạt:** đo riêng build/scan/decode/update, có warm-up, xác nhận dữ liệu đúng và không tuyên bố một chiến lược luôn nhanh hơn.

## 20. Checklist tự đánh giá

- [ ] Biết vì sao cột chuỗi/list không thể luôn truy cập như mảng số cố định.
- [ ] Phân biệt được offsets, values buffer và validity bitmap.
- [ ] Với `N` hàng, biết vì sao thường có `N+1` offsets.
- [ ] Hiểu offset chuỗi đếm byte, offset list đếm phần tử con.
- [ ] Không nhầm null, chuỗi rỗng, list rỗng và trường thiếu.
- [ ] Kiểm tra được monotonicity, bounds và hợp đồng encoding.
- [ ] Biết giới hạn signed/unsigned 32 bit, offset 64 bit và chunking.
- [ ] Hiểu dictionary encoding hữu ích khi giá trị lặp nhiều.
- [ ] Nhận diện zero-copy view vẫn chia sẻ mutable backing buffer.
- [ ] Biết chèn/sửa giá trị biến độ dài có thể cần di chuyển bytes/offsets.
- [ ] Phân biệt bố trí logic, dữ liệu trong RAM và định dạng lưu trữ.
- [ ] Cân nhắc locality, batch, SIMD, GC và latency theo workload thật.
- [ ] Có kế hoạch benchmark và kiểm thử null, rỗng, Unicode, giới hạn chunk.

## Kết luận

Dữ liệu có độ dài thay đổi vẫn có thể được biểu diễn theo cột bằng cách tách **ranh giới giá trị (offsets)** khỏi **nội dung liên tục (values buffer)** và **trạng thái tồn tại (validity bitmap)**. Cùng nguyên lý đó áp dụng cho string, binary và list lồng nhau, dù mỗi tầng offset có đơn vị riêng. Dictionary encoding và chunking mở rộng mô hình để xử lý giá trị lặp, tập dữ liệu lớn và workload streaming.

Thiết kế tốt cần bảo vệ bất biến offset, encoding, null/empty, ownership và cập nhật; đồng thời hiểu chi phí của việc dựng lại buffer khi một giá trị thay đổi độ dài. Trong lập trình lấy dữ liệu làm trung tâm, hãy giữ hợp đồng nghiệp vụ tách khỏi bố trí vật lý, chọn biểu diễn theo mẫu truy cập, rồi dùng benchmark thực tế để đánh giá lợi ích về cache, băng thông, xử lý theo lô và SIMD.
