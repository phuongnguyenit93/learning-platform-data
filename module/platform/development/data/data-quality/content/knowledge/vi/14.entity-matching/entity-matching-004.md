# Đối sánh gần đúng cho tên và chuỗi văn bản

> **Chương:** Đối sánh thực thể  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Hiểu bản chất **đối sánh gần đúng (*fuzzy matching*)** cho tên và chuỗi văn bản, phân biệt **giống chữ** với **cùng thực thể**, chuẩn hóa tiếng Việt đúng ngữ cảnh, tạo ứng viên bằng *blocking*, tính độ tương đồng bằng edit distance/trigram/token, đánh giá báo sai–bỏ sót, lưu bằng chứng đối soát và xây quy trình SQL PostgreSQL/Java 17 an toàn, có thể giám sát.

## 1. Tên giống nhau không đồng nghĩa hai bản ghi là một

Một công ty tập hợp danh mục nhà cung cấp từ hệ thống mua hàng, kho và kế toán:

| Nguồn | Mã bản ghi | Tên hiển thị | Khu vực | Ghi chú |
| --- | --- | --- | --- | --- |
| PROCUREMENT | `P001` | Công ty Gió Mới | HN | Bản ghi nhà cung cấp. |
| FINANCE | `F801` | Cong ty Gio Moi | HN | Có thể chỉ khác dấu tiếng Việt. |
| WAREHOUSE | `W909` | Cty Gió Mới | HN | Có thể là cách viết tắt. |
| FINANCE | `F802` | Công ty Gió Mới Foods | HN | Có thể là pháp nhân **khác**. |
| PROCUREMENT | `P002` | Công ty An Bình | HCM | Tên khá phổ biến. |
| FINANCE | `F803` | Công ty An Bình | HN | Cùng tên nhưng **chưa chứng minh** cùng pháp nhân. |

Nếu chỉ dùng phép so chuỗi chính xác `name_a = name_b`, cặp `P001/F801` sẽ không khớp, mặc dù có khả năng cùng đối tượng. Nếu dùng quy tắc “tên gần giống thì gộp”, `P001/F802` hoặc `P002/F803` có thể bị **gộp nhầm** hai nhà cung cấp khác nhau.

Mục tiêu của đối sánh gần đúng không phải luôn trả về một câu trả lời *có/không* ngay. Nó giúp **tìm và xếp hạng các cặp cần kiểm chứng**, giảm số cặp phải xem bằng tay và cung cấp dữ liệu để thiết lập quy tắc xác minh danh tính.

**Nguyên tắc nền tảng:**

- `string_similarity` trả lời **hai chuỗi trông giống nhau đến đâu**.
- `entity_match` trả lời **hai bản ghi có mô tả cùng thực thể theo định nghĩa nghiệp vụ không**.
- `duplicate_record` trả lời **một tập dữ liệu có lưu lặp cùng thực thể ngoài mức cardinality cho phép không**.

Ba câu hỏi liên quan nhưng **không tương đương**. Một pháp nhân có thể có nhiều tên thương mại hợp lệ; hai pháp nhân cũng có thể có cùng tên hiển thị.

## 2. Xác định đối tượng, grain và tiêu chuẩn danh tính trước

Đối sánh “thực thể” phải bắt đầu từ **định nghĩa thực thể**. Ví dụ:

- **Pháp nhân:** một doanh nghiệp được phân biệt bằng định danh đăng ký đáng tin trong khu vực pháp lý tương ứng.
- **Chi nhánh:** một địa điểm/cơ sở hoạt động; một pháp nhân có thể có nhiều chi nhánh.
- **Nhà cung cấp trong hệ thống:** một quan hệ mua hàng với công ty, đôi khi một pháp nhân có **nhiều tài khoản nhà cung cấp** hợp lệ.
- **Sản phẩm:** một mặt hàng hoặc biến thể SKU; hai tên giống nhau nhưng khác dung tích/kích thước có thể là hai SKU.
- **Địa chỉ:** một vị trí hoặc đơn vị giao nhận; cách viết khác nhau cần chuẩn hóa thành phần nhưng không tự chứng minh cùng điểm giao.

### 2.1. Vì sao grain thay đổi kết luận?

Hai dòng cùng tên pháp nhân có thể là **trùng** nếu bảng `legal_entities_current` quy định một dòng/pháp nhân. Nhưng hai dòng đó có thể **đều hợp lệ** trong `supplier_accounts` khi một pháp nhân có hai tài khoản theo hai hợp đồng/chi nhánh.

Trước khi xây rule, cần trả lời:

| Câu hỏi | Ví dụ quyết định |
| --- | --- |
| Một dòng đại diện cho **gì**? | Pháp nhân, chi nhánh, tài khoản cung cấp hay product variant? |
| Thế nào là **cùng thực thể**? | Cùng định danh đăng ký hợp lệ hay cùng cơ sở vật lý? |
| Trong phạm vi nào được đối sánh? | Tenant, khu vực pháp lý, hệ nguồn, loại thực thể. |
| Trường nào đáng tin nhất? | Mã đăng ký đã xác minh, ID nguồn, tên, khu vực, loại hình. |
| Trường nào chỉ là tín hiệu? | Viết tắt, tên không dấu, tên gần giống, vị trí địa lý gần nhau. |
| Một thực thể có được có nhiều bản ghi hợp lệ không? | Có, ở lịch sử đổi tên, tài khoản hoặc nhiều chi nhánh. |
| Nhầm gộp gây tác động gì? | Gộp công nợ/hợp đồng của hai pháp nhân, mất lịch sử kiểm toán. |

**Một cặp có độ giống tên 99% vẫn có thể không được phép gộp** nếu khác định danh pháp lý đã xác minh, khác loại thực thể hoặc vi phạm quy tắc phạm vi.

### 2.2. Match theo cặp khác với dựng hồ sơ hợp nhất

Hệ thống thường có hai giai đoạn:

1. **Pair matching:** đánh giá cặp bản ghi A–B, thu điểm tương đồng, bằng chứng và quyết định.
2. **Entity resolution:** tập hợp các cặp đã xác minh để liên kết thành nhóm thực thể, chọn record tham chiếu và quản lý phiên bản/mối quan hệ.

Không nên tự động sửa `record_id`, thay khóa ngoại hoặc xóa bản ghi nguồn ở bước 1. Việc hợp nhất cần owner, cơ chế kiểm soát xung đột và khả năng hoàn tác.

## 3. Những dạng khác biệt trong tên và chuỗi văn bản

| Khác biệt | Ví dụ | Rủi ro khi xử lý |
| --- | --- | --- |
| **Chữ hoa/thường** | `Gió Mới` / `GIÓ MỚI` | Thường có thể chuẩn hóa, nhưng phải thống nhất locale/policy. |
| **Dấu tiếng Việt** | `Gió Mới` / `Gio Moi` | Bỏ dấu giúp tìm ứng viên, nhưng làm nhiều tên khác nhau trở nên giống. |
| **Unicode** | Một ký tự có thể dùng dạng dựng sẵn hoặc ký tự + dấu kết hợp. | So byte trực tiếp khác dù hiển thị giống. |
| **Khoảng trắng** | `Công  ty Gió Mới` / `Công ty Gió Mới` | Cần gom whitespace; tránh làm biến đổi ID nhạy format. |
| **Viết tắt** | `Công ty` / `Cty` | Mapping phải có version; viết tắt có thể đa nghĩa. |
| **Dấu câu** | `Gió-Mới` / `Gió Mới` | Bỏ dấu câu có thể làm mất nghĩa của tên thương hiệu. |
| **Đảo thứ tự từ** | `Kho An Bình Bắc` / `An Bình Kho Bắc` | Token-based matching chịu thứ tự tốt hơn edit distance; có thể tạo nhầm. |
| **Lỗi gõ** | `Gió Mới` / `Gió Mói` | Edit distance phát hiện khác một vài ký tự; chưa đủ xác nhận danh tính. |
| **Tên cũ/tên mới** | `Gió Mới` / `Gió Mới Việt Nam` | Cần lịch sử đổi tên, khoảng hiệu lực và chứng cứ. |
| **Cùng tên ở nhiều tổ chức** | Hai công ty `An Bình` khác nhau. | Điểm giống 100% vẫn có thể là hai thực thể. |

Đặc biệt với tiếng Việt, việc tách dấu làm giảm độ phân biệt giữa các chuỗi; `Đ` và `D` không phải cùng ký tự. Một hệ thống có thể **fold dấu cho bước tìm kiếm ứng viên**, nhưng giữ bản gốc và **so lại trường xác minh** trước khi quyết định gộp.

## 4. Chuẩn hóa văn bản: tạo tín hiệu, không sửa sự thật

Một pipeline chuẩn hóa tên có thể gồm:

1. **Giữ raw:** lưu chuỗi gốc, encoding và source; không ghi đè.
2. **Chuẩn hóa Unicode:** chọn `NFC` hoặc `NFKC` theo hợp đồng và test dữ liệu thực. `NFKC` có thể hợp nhất một số ký tự tương thích vốn mang nghĩa riêng.
3. **Đổi chữ thường theo chính sách:** ví dụ `Locale.ROOT` cho xử lý kỹ thuật ổn định; với locale khác cần đánh giá riêng.
4. **Chuẩn hóa whitespace:** gom nhiều khoảng trắng, trim đầu/cuối và Unicode separators.
5. **Chuẩn hóa dấu câu có kiểm soát:** chỉ khi punctuation không phải thành phần nhận diện của tên thuộc dataset.
6. **Mở rộng alias được duyệt:** `CTY` → `CÔNG TY` trong ngữ cảnh nhà cung cấp nếu mapping có bằng chứng.
7. **Tạo bản không dấu riêng:** phục vụ search/blocking, **không thay tên chuẩn dùng làm chứng cứ cuối**.
8. **Lưu `normalization_version` và các biến thể** để tái lập điểm số.

### 4.1. Ba cột khác mục đích

| Cột | Ví dụ | Vai trò |
| --- | --- | --- |
| `raw_name` | `"  Công  ty Gió-Mới  "` | Dữ liệu gốc, audit và hiển thị tham chiếu. |
| `name_normalized` | `"công ty gió mới"` | Cùng ký tự có dấu, whitespace và punctuation theo policy. |
| `name_folded` | `"cong ty gio moi"` | Bản bỏ dấu/phục vụ candidate generation; độ phân biệt thấp hơn. |

Hai dòng có `name_folded` bằng nhau **chưa chắc cùng thực thể**, đặc biệt khi khác mã pháp lý, quốc gia, chủ sở hữu hoặc loại hình.

### 4.2. Khi nào không nên dùng fuzzy normalization?

- **Mã giao dịch, mã định danh:** `INV001` và `INV002` cách một ký tự nhưng là hai hóa đơn khác nhau.
- **Mã sản phẩm/SKU:** `500ML` và `500G` là hai đơn vị khác dimension; không được bỏ ký tự phân biệt.
- **Mã bưu chính hoặc số nhà:** sửa một chữ số có thể đổi vị trí.
- **Mã đăng ký doanh nghiệp đã xác minh:** so **chính xác** theo phạm vi, không suy gần đúng từ edit distance.
- **Dữ liệu nhạy cảm:** sử dụng tên, số liên hệ, địa chỉ hay thông tin cá nhân phải có mục đích và quyền truy cập phù hợp; không lưu tràn lan dữ liệu gốc trong log đánh giá.

**Rule quan trọng:** Cần phân loại trường **dùng để tạo ứng viên** và trường **được phép xác nhận danh tính**. Một số trường chỉ cho phép exact match hoặc không được dùng để xác định danh tính.

### 4.3. Unicode và khả năng tái lập

Một chuỗi `ế` có thể được mã hóa theo dạng composed hoặc decomposed. Các thuật toán đếm ký tự cần xử lý thống nhất; trong Java, `String.length()` đếm **UTF-16 code units**, không phải số ký tự người dùng nhìn thấy. Java `codePoints()` xử lý Unicode code points, nhưng một grapheme hiển thị vẫn có thể gồm nhiều code point. Bước normalize giúp giảm khác biệt, không loại bỏ toàn bộ trường hợp grapheme phức tạp.

Đối với tiếng Việt, khi bỏ dấu bằng phân rã Unicode, **`đ` không tự biến thành `d`**; nếu cần phải có bước mapping tường minh. Không triển khai thuật toán bỏ dấu ở môi trường A khác với môi trường B rồi mong điểm similarity nhất quán.

## 5. Phép đo 1: Levenshtein edit distance

**Levenshtein distance** là số phép **chèn, xóa hoặc thay thế một ký tự** ít nhất để biến chuỗi A thành B, mỗi phép có chi phí 1 trong phiên bản cơ bản.

```text
A = "gio moi"
B = "gio mai"

Thay 'o' của từ "moi" bằng 'a' -> edit_distance = 1
Độ dài của mỗi chuỗi = 7 code points
```

Để chuyển khoảng cách thành điểm có thể so sánh sơ bộ:

```text
name_similarity =
    1 - levenshtein_distance(a,b) / MAX(length(a),length(b))

"gio moi" vs "gio mai":
    score = 1 - 1 / 7 ≈ 0.8571
```

Giá trị từ **0 đến 1** nếu dùng edit distance và độ dài theo cùng quy tắc. Cả hai chuỗi rỗng cần xử lý riêng (không nên cho `PASS` match chỉ vì cả hai không có tên).

### 5.1. Ưu điểm

- Dễ giải thích: khác bao nhiêu phép chỉnh sửa tối thiểu.
- Phù hợp lỗi gõ, thiếu/dư một vài ký tự và chuỗi khá ngắn.
- Có thể làm rule gợi ý sau khi đã chọn một tập ứng viên nhỏ.

### 5.2. Hạn chế

- Không hiểu ngữ nghĩa: `O100` và `O101` rất giống chuỗi nhưng khác đơn.
- Đảo thứ tự từ gây nhiều edit dù có thể là cùng tên.
- Dấu tiếng Việt và Unicode làm distance tăng nếu không normalize.
- Các chuỗi rất ngắn dễ có điểm cao do một ký tự chung, gây báo sai.
- Bản Levenshtein cơ bản không coi **đảo hai ký tự liền kề** là một thao tác; Damerau–Levenshtein có định nghĩa khác.
- Tính trên mọi cặp dữ liệu lớn có chi phí cao: với mỗi cặp thường cần khoảng `O(m*n)` thời gian, tùy thuật toán và độ dài `m,n`.

Điểm `0.86` **không phải xác suất 86% cùng thực thể**. Nếu chưa có hiệu chuẩn trên nhãn thật, nó chỉ là một hàm tương đồng.

## 6. Phép đo 2: N-gram và trigram similarity

**N-gram** chia một chuỗi thành các đoạn liên tiếp dài `n` ký tự/token. Với `n=3`, các đoạn được gọi là **trigram**. Hai tên cùng nhiều mảnh văn bản thường có điểm tương đồng cao.

Ví dụ minh họa đơn giản trên chuỗi không thêm padding:

```text
"giomoi" -> "gio", "iom", "omo", "moi"
"giomai" -> "gio", "iom", "oma", "mai"

Trigram chung: "gio", "iom"
```

Điểm có thể dùng **Jaccard** trên tập trigram:

```text
Jaccard(A,B) = |trigrams(A) ∩ trigrams(B)|
               / |trigrams(A) ∪ trigrams(B)|

Với ví dụ trên: 2 / 6 ≈ 0.3333
```

Đây là **Jaccard do bài học định nghĩa**, **không đồng nhất** với công thức `similarity()` của extension `pg_trgm` trong PostgreSQL. `pg_trgm` có quy tắc tạo trigram và xử lý từ/ranh giới riêng, vì vậy điểm số không nhất thiết khớp số 0,3333 ở trên.

### 6.1. Khi nào trigram hữu ích?

- Tìm nhanh các tên gần giống trong danh mục lớn.
- Chịu được một số lỗi gõ, thêm/bớt ký tự.
- Kết hợp được với **GIN/GiST indexes** của PostgreSQL `pg_trgm` để giảm thời gian truy vấn ứng viên.

### 6.2. Khi nào dễ gây nhầm?

- Tên rất ngắn như `An`, `Án`, `A1`: số trigram ít, điểm thiếu ổn định.
- Hai tên có phần tiền tố phổ biến `CÔNG TY`, `NHÀ MÁY`, `CỬA HÀNG` có thể gần giống vì từ chung hơn là vì danh tính.
- Ký tự đặc biệt, dấu câu và tiếng Việt có dấu có thể bị xử lý khác nếu các nguồn lưu không thống nhất.
- Chỉ dùng trigram trên `name_folded` làm mất khác biệt dấu và có thể tăng false positive.

Cần hiệu chỉnh threshold riêng theo loại tên, độ dài, nguồn và chất lượng dữ liệu; **không có ngưỡng 0,8 hay 0,9 đúng cho mọi dataset**.

## 7. Phép đo 3: tương đồng theo token, thứ tự từ và ngữ nghĩa

Với tên có nhiều từ, có thể tách token và so tập token:

```text
A = "cong ty gio moi"
B = "cty gio moi"

tokens(A) = {cong, ty, gio, moi}
tokens(B) = {cty, gio, moi}

intersection = {gio, moi} -> 2 token
union = {cong, ty, cty, gio, moi} -> 5 token
token_jaccard = 2 / 5 = 0.40
```

Nếu alias đã được duyệt `cty -> cong ty`, B có thể trở thành `cong ty gio moi` và token similarity tăng. **Không suy alias từ hai dòng đang kiểm** vì có thể tạo vòng tự xác nhận mà thiếu bằng chứng.

### 7.1. Token-set và token-sort

- **Token-set similarity:** phù hợp trường hợp có từ chung nhưng thứ tự khác; có thể bỏ qua số lần lặp nếu dùng tập.
- **Token-sort similarity:** sắp xếp token sau chuẩn hóa rồi so chuỗi; giảm nhạy cảm với đảo thứ tự.
- **Weighted tokens:** giảm trọng số từ thường gặp như `công ty`, tăng vai trò từ đặc thù; phải học/thiết kế trên dữ liệu thật, không tự loại toàn bộ hậu tố pháp lý.
- **Jaro/Winkler:** các phép đo phù hợp một số tên ngắn và lỗi gõ; phiên bản Winkler có thể ưu tiên tiền tố chung, làm tăng báo sai với tên cùng tiền tố phổ biến.

Một tên `Công ty An Bình Logistics` có nhiều token chung với `Công ty An Bình` nhưng có thể là **pháp nhân khác**. Do đó ngay cả token-set similarity cao cũng chỉ tạo **ứng viên**.

### 7.2. Mô hình ngữ nghĩa và embedding

Embedding có thể tìm tên/chuỗi gần nghĩa dù khác nhiều chữ. Nhưng khoảng cách embedding **không phải bằng chứng cùng pháp nhân, cùng SKU hay cùng địa chỉ**. Với dữ liệu có tên và thông tin nhạy cảm, cần chính sách quyền riêng tư và kiểm soát nơi gửi dữ liệu đến dịch vụ mô hình.

Đối sánh gần đúng tên truyền thống thường hiệu quả nhất khi **kết hợp nhiều tín hiệu có giải thích**, dữ liệu ngữ cảnh và quy trình xác nhận; không nên coi một mô hình black-box có điểm cao là sự thật.

## 8. Không so mọi cặp: candidate generation và blocking

Nếu có `N` bản ghi, số cặp không trùng thứ tự là:

```text
pairs = N * (N - 1) / 2

N = 100,000 -> 4,999,950,000 cặp
```

Tính Levenshtein trên gần **5 tỷ cặp** thường không thực tế. Vì vậy hệ thống tạo **candidate pairs** trước:

1. **Blocking theo điều kiện chắc chắn/tương đối ổn định:** cùng quốc gia, loại thực thể, khu vực pháp lý, tenant hoặc nhóm sản phẩm.
2. **Canopy/phonetic/trigram retrieval:** tìm nhóm tên gần nhau bằng inverted index hoặc ANN tùy giải pháp.
3. **Lấy top-K ứng viên** cho mỗi record để giảm công việc scoring.
4. **Scoring đa tín hiệu** trên từng cặp ứng viên.
5. **Review/xác minh** bằng bằng chứng độc lập trước khi nối danh tính.

### 8.1. Blocking giảm chi phí nhưng có thể bỏ sót

Ví dụ khóa `region_code` có thể giúp giảm số cặp nhưng sẽ **bỏ sót** một nhà cung cấp đã chuyển trụ sở từ HN sang HCM hoặc nguồn nhập region sai. Vì thế:

- Không dùng blocking quá chặt nếu có tính năng chuyển địa chỉ/đổi tên.
- Có thể có **nhiều đường sinh ứng viên**: cùng region **hoặc** cùng mã đăng ký đã xác minh, hoặc tên rất gần giống toàn nguồn trên một tập fallback có giới hạn.
- Theo dõi **candidate recall**: trong tập cặp trùng thật, bao nhiêu cặp đã lọt vào danh sách ứng viên?
- Giữ riêng các record **không có tên hoặc thiếu region**; không tự tuyên bố `NO_MATCH` khi không từng được so.
- Giới hạn số cặp/CPU, ghi chi phí và độ bao phủ, phát hiện group quá lớn do tên phổ biến.

### 8.2. Vì sao top-K không thay thế xác minh?

Nếu một record có 30 tên rất giống vì là chuỗi cửa hàng chung thương hiệu, việc chỉ lấy top-1 có thể chọn sai chi nhánh. Có trường hợp **nhiều quan hệ thật** (một pháp nhân có nhiều tài khoản), có trường hợp rule yêu cầu **một-một** (chọn đúng một mã pháp nhân theo nguồn). Cardinality phải là một phần của hợp đồng.

## 9. Từ điểm tương đồng đến quyết định có bằng chứng

Một mô hình điểm đơn giản để **ưu tiên review**, không dùng làm xác suất:

```text
candidate_score =
    0.70 * normalized_name_similarity
  + 0.20 * region_agreement
  + 0.10 * category_agreement
```

Ví dụ `name_similarity = 0.88`, cùng region/cùng category:

```text
score = 0.70 * 0.88 + 0.20 * 1 + 0.10 * 1
      = 0.616 + 0.20 + 0.10
      = 0.916
```

Đây là **trọng số giả định để dạy**, không phải mô hình đã hiệu chuẩn. Nếu region/category bị thiếu, không tự gán chúng bằng 0 rồi kết luận hai thực thể khác nhau; nên có chính sách `UNKNOWN`, đánh giá chất lượng metadata và có thể dùng công thức được thiết kế riêng.

### 9.1. Hard constraints và tín hiệu mềm

| Tín hiệu | Cách dùng có căn cứ |
| --- | --- |
| Hai định danh pháp lý **đã xác minh** giống nhau trong cùng hệ đăng ký, cùng loại thực thể | Bằng chứng mạnh; có thể xác nhận match nếu hợp đồng cho phép và không có xung đột scope/version. |
| Hai định danh pháp lý đã xác minh **khác nhau** theo chính sách một mã/một pháp nhân | Bằng chứng mạnh chống gộp hai pháp nhân, dù tên giống. |
| Tên tương đồng rất cao | Ưu tiên review; **không tự động chứng minh cùng thực thể**. |
| Cùng khu vực, cùng ngành hàng, cùng địa chỉ hiển thị | Tăng độ ưu tiên, nhưng nhiều chi nhánh/doanh nghiệp có thể chung địa chỉ. |
| Thiếu định danh, thiếu tên hoặc nguồn tham chiếu chưa sẵn sàng | Giữ trạng thái chưa thể xác minh; không ép `NO_MATCH`. |
| Một mã đăng ký thuộc registry chưa được kiểm phiên bản/phạm vi | Không coi là authoritative ID. |

Nếu đối tượng cần match là **chi nhánh**, việc hai bản ghi có cùng mã pháp nhân có thể chỉ chứng minh cùng **pháp nhân cha**, không chứng minh cùng **chi nhánh**. Định nghĩa thực thể luôn đi trước logic.

### 9.2. Hai lớp kết quả không được lẫn

**Lớp candidate/identity decision**:

| Nhãn | Nghĩa |
| --- | --- |
| `CANDIDATE` | Đủ gần để đưa vào danh sách kiểm chứng. |
| `REVIEW_REQUIRED` | Cần người/nguồn có thẩm quyền phân xử. |
| `CONFIRMED_SAME_ENTITY` | Có bằng chứng cùng thực thể theo grain và scope. |
| `CONFIRMED_DIFFERENT_ENTITY` | Có bằng chứng hai thực thể khác nhau. |
| `INSUFFICIENT_EVIDENCE` | Thiếu dữ liệu/ngữ cảnh để ra quyết định. |
| `NOT_RETRIEVED` | Cặp không nằm trong tập ứng viên đã xem; **không đồng nghĩa** là khác thực thể. |

**Lớp data-quality outcome theo rule**:

| Rule ví dụ | `PASS` | `FAIL` | `INSUFFICIENT_DATA` |
| --- | --- | --- | --- |
| `ONE_ACTIVE_RECORD_PER_LEGAL_ENTITY` | Pháp nhân chỉ có một bản ghi active theo policy. | Hai bản ghi active được xác minh là cùng pháp nhân và policy cấm lặp. | Chưa xác minh danh tính/candidate chưa review đủ. |
| `ENTITY_LINK_REFERENCE_EXISTS` | Liên kết tới entity chuẩn tồn tại đúng phiên bản. | Link trỏ entity không tồn tại sau khi reference đã chốt. | Reference chưa sẵn sàng. |
| `MATCH_EVIDENCE_REQUIRED` | Link được lưu có evidence theo policy. | Link đã được dùng nhưng thiếu bằng chứng bắt buộc được xác nhận. | Evidence đang được chờ hoặc chưa có readiness. |

Một candidate bị reviewer xác nhận **khác thực thể** **không phải** một lỗi DQ tự thân. Một candidate giống tên cũng **không được tự biến thành `FAIL` uniqueness** trước khi xác minh đúng grain.

## 10. PostgreSQL: khảo sát tên và xây cột phục vụ đối sánh

Các ví dụ dùng PostgreSQL, tập dữ liệu học tập:

```text
supplier_records(
    run_id text,
    tenant_id text,
    source_system text,
    record_id text,
    display_name text,
    name_normalized text,
    name_folded text,
    region_code text,
    supplier_category text,
    verified_registry_id text,
    registry_id_is_verified boolean,
    is_active boolean
)
```

**Giả định:** `(run_id,tenant_id,source_system,record_id)` là khóa duy nhất của snapshot; `name_normalized` và `name_folded` do ETL tạo theo **`normalization_version` cố định**; `region_code` và `supplier_category` đã được chuẩn hóa. Để giữ ví dụ gọn, cột `normalization_version` không xuất hiện trong schema trên nhưng **production bắt buộc lưu** ở metadata/cột kết quả.

### 10.1. Profiling các vấn đề gây lỗi match

```sql
SELECT
    tenant_id,
    source_system,
    COUNT(*) AS received_rows,
    COUNT(*) FILTER (
        WHERE display_name IS NULL OR BTRIM(display_name) = ''
    ) AS missing_display_name_rows,
    COUNT(*) FILTER (
        WHERE name_folded IS NULL OR BTRIM(name_folded) = ''
    ) AS missing_normalized_name_rows,
    COUNT(*) FILTER (
        WHERE region_code IS NULL OR BTRIM(region_code) = ''
    ) AS missing_region_rows,
    COUNT(*) FILTER (
        WHERE registry_id_is_verified IS TRUE
          AND verified_registry_id IS NOT NULL
    ) AS verified_id_rows,
    COUNT(DISTINCT name_folded) AS distinct_known_folded_names
FROM supplier_records
WHERE run_id = :run_id
GROUP BY tenant_id, source_system
ORDER BY tenant_id, source_system;
```

`COUNT(DISTINCT name_folded)` **bỏ qua `NULL`**, nên phải báo missing riêng. `distinct_known_folded_names` thấp chỉ cho biết nhiều tên đã fold giống nhau, **không kết luận duplicate entity**. Nếu một source/batch mất toàn bộ record, profiling nhóm từ bảng này không tự thấy nguồn vắng; cần manifest đầu vào và expected count/keys.

### 10.2. Nhóm tên fold giống nhau chỉ là ứng viên

```sql
SELECT
    tenant_id,
    name_folded,
    COUNT(*) AS record_rows,
    COUNT(DISTINCT source_system) AS sources_seen
FROM supplier_records
WHERE run_id = :run_id
  AND name_folded IS NOT NULL
  AND BTRIM(name_folded) <> ''
GROUP BY tenant_id, name_folded
HAVING COUNT(*) > 1
ORDER BY record_rows DESC, tenant_id, name_folded;
```

Kết quả có thể gồm hai bản ghi của **một pháp nhân**, hoặc **hai pháp nhân cùng tên**. Cần join trở lại danh sách ID và evidence, không xóa `DISTINCT` rồi coi đã sửa trùng.

## 11. PostgreSQL: `pg_trgm` tìm ứng viên tương tự

PostgreSQL có extension `pg_trgm` cung cấp phép tính `similarity(text,text)`, toán tử `%` và các index operators để tìm tên gần giống.

### 11.1. Chuẩn bị index phục vụ ứng viên

```sql
-- Chỉ thực hiện trong môi trường được phép tạo extension/index.
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX idx_supplier_name_folded_trgm
ON supplier_records
USING gin (name_folded gin_trgm_ops);
```

Index trigram trên **cột đã được ETL chuẩn hóa** giúp tránh phụ thuộc tính immutable của một biểu thức `unaccent(...)` tùy cấu hình. Nếu dùng PostgreSQL `unaccent` để bỏ dấu, cần cấp quyền extension và kiểm dictionary, phiên bản và chữ `đ`. **Không tự giả định biểu thức `lower(unaccent(display_name))` có thể tạo expression index an toàn như một hàm immutable** trên mọi môi trường; hãy materialize `name_folded` qua transform versioned và index cột đó.

Index có thể hỗ trợ truy vấn ứng viên, nhưng PostgreSQL planner còn cân nhắc selectivity, predicate và số dòng. Phải đo trên dữ liệu đủ đại diện, không hứa rằng mọi phép JOIN sẽ luôn dùng GIN index.

### 11.2. Chọn ngưỡng cho toán tử gần giống

```sql
-- Threshold ví dụ để minh họa candidate retrieval, không phải ngưỡng
-- chứng minh cùng thực thể. Cấu hình có hiệu lực trong session.
SET pg_trgm.similarity_threshold = 0.35;

SELECT
    similarity('cong ty gio moi', 'cty gio moi') AS name_score,
    similarity('cong ty an binh', 'cong ty an binh logistics')
        AS similar_but_maybe_different_score;
```

`similarity()` cho điểm kỹ thuật (thường trong khoảng 0–1), **không trả xác suất match**. `%` được đánh giá theo ngưỡng `pg_trgm.similarity_threshold` của session; trong production nên quản trị threshold theo version và cấu hình nhất quán giữa các worker.

### 11.3. Tạo candidate giữa hai nguồn trong cùng tenant/khu vực

```sql
WITH candidate_pairs AS (
    SELECT
        a.tenant_id,
        a.source_system AS left_source,
        a.record_id AS left_record_id,
        a.display_name AS left_display_name,
        b.source_system AS right_source,
        b.record_id AS right_record_id,
        b.display_name AS right_display_name,
        a.region_code,
        similarity(a.name_folded, b.name_folded) AS name_score,
        a.verified_registry_id AS left_registry_id,
        b.verified_registry_id AS right_registry_id,
        a.registry_id_is_verified AS left_id_verified,
        b.registry_id_is_verified AS right_id_verified
    FROM supplier_records AS a
    JOIN supplier_records AS b
      ON b.run_id = a.run_id
     AND b.tenant_id = a.tenant_id
     AND b.source_system > a.source_system
     AND b.region_code = a.region_code
     AND b.name_folded % a.name_folded
    WHERE a.run_id = :run_id
      AND a.is_active IS TRUE
      AND b.is_active IS TRUE
      AND a.name_folded IS NOT NULL
      AND BTRIM(a.name_folded) <> ''
      AND b.name_folded IS NOT NULL
      AND BTRIM(b.name_folded) <> ''
      AND a.region_code IS NOT NULL
)
SELECT *
FROM candidate_pairs
ORDER BY name_score DESC, tenant_id, left_source, left_record_id;
```

**Giải thích quan trọng:**

- So sánh `b.source_system > a.source_system` giúp chỉ lấy **một chiều cặp khác nguồn**, giảm cặp đối xứng A–B/B–A. Nó **không kiểm trùng trong cùng một source**; cần một pass khác nếu hợp đồng yêu cầu.
- Điều kiện `b.region_code = a.region_code` là **blocking minh họa**. Nó có thể bỏ sót nhà cung cấp chuyển khu vực, region lỗi hoặc thiếu dữ liệu. Đo recall blocking và thiết kế đường candidate bổ sung.
- Toán tử `%` sinh ứng viên theo threshold, **không chứng minh** cùng pháp nhân. Các `left/right` ID cần được truyền cho reviewer cùng các thuộc tính bằng chứng.
- Tên fold thiếu phải được tính trong metric `NOT_SCORED`/coverage, **không tự xem là no-match**.
- Nếu tenant có nhiều nguồn, số candidate có thể rất lớn. Nên lọc source/scope theo lịch chạy, theo dõi chi phí, giới hạn top-K và quản lý index/partition.
- `name_folded` phải được tái tạo nhất quán khi thay `normalization_version`; không để một nguồn dùng chuẩn cũ, nguồn khác chuẩn mới mà không ghi nhận.

### 11.4. Lấy tối đa K ứng viên theo mỗi bản ghi

```sql
WITH candidate_pairs AS (
    -- Cùng logic sinh cặp ở mục 11.3, tối thiểu có:
    -- tenant_id, left_source, left_record_id,
    -- right_source, right_record_id, name_score.
    SELECT *
    FROM dq_candidate_pairs
    WHERE run_id = :run_id
),
ranked AS (
    SELECT
        c.*,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, left_source, left_record_id
            ORDER BY
                name_score DESC,
                right_source,
                right_record_id
        ) AS candidate_rank
    FROM candidate_pairs AS c
)
SELECT *
FROM ranked
WHERE candidate_rank <= 5
ORDER BY tenant_id, left_source, left_record_id, candidate_rank;
```

`dq_candidate_pairs` ở đây là **bảng kết quả trung gian minh họa** được ghi từ mục 11.3, với `run_id` và khóa cặp duy nhất. Không tự chạy câu lệnh như thể bảng đã tồn tại. `K=5` là **ngân sách ví dụ**; giảm K có thể bỏ sót cặp đúng xếp hạng thứ 6, làm tăng FN của hệ thống tổng thể.

### 11.5. Chặn gộp khi định danh xác minh mâu thuẫn

Giả định `dq_candidate_pairs` đã có dữ liệu **từ hai registry IDs được xác minh độc lập và có cùng phạm vi định danh pháp nhân**:

```sql
SELECT
    tenant_id,
    left_source,
    left_record_id,
    right_source,
    right_record_id,
    name_score,
    CASE
        WHEN left_id_verified IS TRUE
         AND right_id_verified IS TRUE
         AND left_registry_id IS NOT NULL
         AND right_registry_id IS NOT NULL
         AND left_registry_id <> right_registry_id
            THEN 'BLOCKED_BY_VERIFIED_ID_CONFLICT'
        WHEN left_id_verified IS TRUE
         AND right_id_verified IS TRUE
         AND left_registry_id IS NOT NULL
         AND left_registry_id = right_registry_id
            THEN 'CONFIRMED_BY_VERIFIED_ID'
        WHEN name_score >= 0.85
            THEN 'REVIEW_REQUIRED'
        ELSE 'LOW_PRIORITY_CANDIDATE'
    END AS match_decision_proposal
FROM dq_candidate_pairs
WHERE run_id = :run_id;
```

**Đây chỉ là proposal:** `CONFIRMED_BY_VERIFIED_ID` được phép là kết luận cuối **chỉ khi registry IDs thật sự authoritative cho entity grain này**, code set và phạm vi pháp lý đúng, không phải ID tự nhập; nếu không, đổi thành `REVIEW_REQUIRED`. `LOW_PRIORITY_CANDIDATE` **không chứng minh khác thực thể**. Đổi ngưỡng 0,85 cần hiệu chuẩn, không chỉ vì muốn giảm số alert.

## 12. Java 17: Unicode normalization và Levenshtein theo code point

Đoạn mã minh họa dưới đây xử lý **hai tên của pháp nhân** và đưa ra đề xuất; **không tự merge bằng tên**. Chạy với Java 17, không cần thư viện bên ngoài.

```java
import java.text.Normalizer;
import java.util.Locale;
import java.util.Objects;

public final class VietnameseEntityNameMatcher {
    public enum Decision {
        CONFIRMED_BY_VERIFIED_ID,
        BLOCKED_BY_VERIFIED_ID_CONFLICT,
        REVIEW_REQUIRED,
        LOW_PRIORITY_CANDIDATE,
        INSUFFICIENT_EVIDENCE
    }

    public record Supplier(
        String source,
        String recordId,
        String displayName,
        String regionCode,
        String registryId,
        boolean registryIdVerified
    ) {}

    public record MatchAssessment(
        Decision decision,
        String reasonCode,
        String leftFoldedName,
        String rightFoldedName,
        double nameSimilarity
    ) {}

    // Dùng cho sinh và đánh giá ứng viên, KHÔNG là khóa danh tính.
    public static String foldForCandidateSearch(String raw) {
        if (raw == null) {
            return "";
        }

        // NFKC có thể thay đổi ký tự compatibility.
        String s = Normalizer.normalize(
            raw, Normalizer.Form.NFKC
        ).toLowerCase(Locale.ROOT);

        // Bỏ combining marks và ánh xạ đ -> d theo policy ví dụ.
        s = Normalizer.normalize(s, Normalizer.Form.NFD);
        s = s.replaceAll("\\p{M}+", "");
        s = s.replace('đ', 'd');

        // Dấu câu thành khoảng trắng; không áp dụng cho mã định danh.
        s = s.replaceAll("[\\p{P}\\p{S}]", " ");
        s = s.replaceAll("[\\p{Z}\\s]+", " ").trim();
        return s;
    }

    public static int levenshteinCodePoints(
        String left, String right
    ) {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");
        int[] a = left.codePoints().toArray();
        int[] b = right.codePoints().toArray();

        int[] previous = new int[b.length + 1];
        int[] current = new int[b.length + 1];
        for (int j = 0; j <= b.length; j++) {
            previous[j] = j;
        }
        for (int i = 1; i <= a.length; i++) {
            current[0] = i;
            for (int j = 1; j <= b.length; j++) {
                int replaceCost =
                    a[i - 1] == b[j - 1] ? 0 : 1;
                current[j] = Math.min(
                    Math.min(
                        previous[j] + 1,       // xóa
                        current[j - 1] + 1     // chèn
                    ),
                    previous[j - 1] + replaceCost
                );
            }
            int[] temp = previous;
            previous = current;
            current = temp;
        }
        return previous[b.length];
    }

    public static double normalizedNameSimilarity(
        String foldedA, String foldedB
    ) {
        int lenA = foldedA.codePointCount(0, foldedA.length());
        int lenB = foldedB.codePointCount(0, foldedB.length());
        int maximum = Math.max(lenA, lenB);
        if (maximum == 0) {
            return 0.0;  // Không coi hai tên rỗng là match.
        }
        int distance = levenshteinCodePoints(foldedA, foldedB);
        return 1.0 - (double) distance / maximum;
    }

    public static MatchAssessment assessPair(
        Supplier left, Supplier right
    ) {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");
        String a = foldForCandidateSearch(left.displayName());
        String b = foldForCandidateSearch(right.displayName());
        double sim = normalizedNameSimilarity(a, b);

        // ID chỉ có ý nghĩa nếu cùng hệ đăng ký và cùng loại pháp nhân:
        // caller phải xác minh scope/registry trước khi gọi.
        boolean haveVerifiedIds =
            left.registryIdVerified()
            && right.registryIdVerified()
            && notBlank(left.registryId())
            && notBlank(right.registryId());

        if (haveVerifiedIds) {
            if (!left.registryId().equals(right.registryId())) {
                return new MatchAssessment(
                    Decision.BLOCKED_BY_VERIFIED_ID_CONFLICT,
                    "AUTHORITATIVE_IDS_DIFFER", a, b, sim
                );
            }
            return new MatchAssessment(
                Decision.CONFIRMED_BY_VERIFIED_ID,
                "AUTHORITATIVE_IDS_AGREE", a, b, sim
            );
        }

        if (a.isEmpty() || b.isEmpty()) {
            return new MatchAssessment(
                Decision.INSUFFICIENT_EVIDENCE,
                "NAME_MISSING_AND_NO_VERIFIED_ID", a, b, sim
            );
        }
        if (sim >= 0.80) {
            return new MatchAssessment(
                Decision.REVIEW_REQUIRED,
                "HIGH_NAME_SIMILARITY_NEEDS_IDENTITY_EVIDENCE",
                a, b, sim
            );
        }
        return new MatchAssessment(
            Decision.LOW_PRIORITY_CANDIDATE,
            "NAME_SCORE_BELOW_REVIEW_THRESHOLD",
            a, b, sim
        );
    }

    private static boolean notBlank(String s) {
        return s != null && !s.isBlank();
    }
}
```

### 12.1. Vì sao ví dụ không tự gộp khi `sim >= 0.80`?

Tên có thể trùng hoàn toàn giữa hai pháp nhân khác nhau. Giá trị `0.80` ở đây chỉ là **ngưỡng đẩy vào hàng đợi review minh họa**, không phải ngưỡng đã được hiệu chuẩn. Một rule production phải có:

- Định nghĩa legal entity vs branch vs supplier account.
- Chính sách nhận biết registry ID đáng tin và **cùng registry scope**.
- Cơ chế phân giải khi thuộc tính mâu thuẫn, kể cả ID giống nhau nhưng tên/loại thực thể khác.
- Bằng chứng reviewer/chứng từ đã được phê duyệt và lưu version.
- Kiểm một-nhiều, đối sánh lịch sử đổi tên và dữ liệu đến muộn.

Code Java chỉ đánh giá **cặp đã được truyền vào**. Nó không tự sinh ứng viên, kiểm missing source records hay chống stale reference; các nhiệm vụ đó thuộc pipeline.

### 12.2. Giới hạn Unicode và hiệu năng

- `codePoints()` tốt hơn việc so trực tiếp từng UTF-16 `char`, nhưng không xử lý đầy đủ mọi **grapheme clusters**; cần thử dữ liệu quốc tế nếu ứng dụng đa ngôn ngữ.
- `NFKC` và bỏ dấu có thể làm hai tên khác nhau trông giống; lưu raw và `normalization_version`.
- Thay dấu câu bằng khoảng trắng giúp một số tên, nhưng có thể làm `C++` và `C` gần nhau sai nghĩa; điều chỉnh theo loại entity.
- Levenshtein minh họa có thời gian `O(m*n)`, bộ nhớ `O(n)` theo chuỗi phải. Không dùng trực tiếp cho mọi cặp hàng triệu record.
- `LOW_PRIORITY_CANDIDATE` không đồng nghĩa **`CONFIRMED_DIFFERENT_ENTITY`**. Một thực thể có thể đổi tên hoàn toàn.
- `nameSimilarity` dùng `double` cho điểm số kỹ thuật là phù hợp; **không** suy ra giá trị tiền, tỷ lệ pháp lý hay xác suất hiệu chuẩn từ nó.

### 12.3. Các ca kiểm thử tối thiểu

| Trường hợp | Điểm/đề xuất cần kiểm |
| --- | --- |
| `Công ty Gió Mới` vs `Cong ty Gio Moi` | Fold tên giống; có thể đưa review, **không tự chứng minh cùng công ty**. |
| `Gió Mới` vs `Gió Mói` | Có chỉnh sửa nhỏ sau fold; đo edit distance. |
| Hai `Công ty An Bình` khác registry ID đã xác minh | `BLOCKED_BY_VERIFIED_ID_CONFLICT`, dù tên giống hệt. |
| Cùng registry ID đã xác minh, khác tên do đổi thương hiệu | Có thể `CONFIRMED_BY_VERIFIED_ID` nếu cùng registry/entity grain. |
| Tên rỗng và không có registry ID | `INSUFFICIENT_EVIDENCE`, không trả match vì hai chuỗi rỗng. |
| `C++ Lab` vs `C Lab` | Phải kiểm chính sách punctuation; có nguy cơ false positive. |
| `000123` vs `123` ở trường ID | Không áp hàm fuzzy name; so ID theo hợp đồng. |
| Hai record giống tên nhưng khác tenant/loại entity | Không được tự link ngoài scope đã phê duyệt. |

## 13. Đánh giá precision, recall, candidate recall và chi phí

### 13.1. Bảng nhầm lẫn cho quyết định dự đoán match

Khi có tập nhãn **độc lập, cùng grain và được review**, có thể coi một cặp được dự đoán match là positive:

| Dự đoán | Thật sự cùng thực thể | Thật sự khác thực thể |
| --- | ---: | ---: |
| Match | **TP**: đúng cặp cùng entity | **FP**: gộp nhầm hai entity |
| Non-match | **FN**: bỏ sót cặp thật | **TN**: loại đúng cặp khác |

Ví dụ **1.000 cặp đã gán nhãn**, trong đó 70 cặp thật sự cùng thực thể. Bộ quyết định dự đoán match 60 cặp, gồm 50 cặp đúng và 10 cặp khác thực thể:

```text
TP = 50
FP = 10
FN = 70 - 50 = 20
TN = (1000 - 70) - 10 = 920

precision = TP / (TP + FP) = 50 / 60 ≈ 83.33%
recall    = TP / (TP + FN) = 50 / 70 ≈ 71.43%
FPR       = FP / (FP + TN) = 10 / 930 ≈ 1.08%
FNR       = FN / (FN + TP) = 20 / 70 ≈ 28.57%
```

**Lưu ý:** đây là bộ số liệu minh họa. Nếu 1.000 cặp được lấy chủ yếu từ những ứng viên fuzzy điểm cao thì precision/recall trên mẫu đó **không tự đại diện** cho mọi cặp trong quần thể.

### 13.2. Candidate recall khác classification recall

Một hệ thống match gồm hai bước:

1. **Blocking/retrieval** tạo danh sách cặp ứng viên.
2. **Scoring/decision** chọn cặp match trong danh sách.

Nếu blocking bỏ sót một cặp thật, classifier **không bao giờ thấy cặp đó**. Vì vậy:

```text
candidate_recall =
    số cặp match thật có mặt trong candidate set
    / tổng số cặp match thật trong tập đối chứng đầy đủ
```

Khi đo recall cuối cùng, phải tính các match thật **không được retrieve** vào FN. **Không** chỉ đo recall trên cặp mà classifier đã nhận, nếu muốn tuyên bố recall của toàn pipeline.

### 13.3. Lấy mẫu để đo báo sai và bỏ sót

- Có cả **cặp điểm cao**, **cặp điểm trung bình**, **cặp điểm thấp**.
- Lấy mẫu từ **ngoài candidate set** hoặc từ nhiều blocking strategies để phát hiện match thật bị bỏ sót.
- Lấy mẫu theo nguồn, loại entity, độ dài tên, có/không có dấu, vùng và phiên bản normalization.
- Reviewer nhận được **bằng chứng độc lập**, không chỉ điểm similarity.
- Ghi trạng thái `UNRESOLVED` nếu chưa thể kết luận; đừng biến nhãn chưa chắc thành TN.
- Nếu lấy mẫu không ngẫu nhiên, ghi sampling probabilities/trọng số khi suy rộng tỷ lệ.

Một phương án thực tế là review ngẫu nhiên có phân tầng theo score và source, cộng thêm các nhóm high-impact (gộp có thể ảnh hưởng công nợ lớn). Nên đo cả **false merge** và **missed merge** bằng tác động nghiệp vụ, không chỉ số lượng cặp.

### 13.4. Không đánh giá chỉ bằng accuracy tổng

Trong tập dữ liệu lớn, số cặp **khác thực thể** thường vượt xa số cặp thật sự cùng thực thể. Một bộ phân loại luôn nói “khác” có thể đạt **accuracy tổng rất cao** nhưng recall bằng 0. Vì vậy cần precision/recall/F1 và KPI chi phí/ảnh hưởng thực tế, không chỉ `(TP+TN)/all_pairs`.

### 13.5. Công thức chi phí minh họa

```text
total_cost_estimate =
    false_merge_count * average_false_merge_cost
  + missed_merge_count * average_missed_merge_cost
  + review_cases * average_review_cost
  + compute_and_storage_cost
```

Hậu quả gộp nhầm hai nhà cung cấp có thể lớn hơn nhiều so với giữ hai bản ghi để review thêm, nhưng tỷ lệ chi phí phải do owner nghiệp vụ đánh giá. **Không tối ưu threshold chỉ để giảm số alert** nếu nó tăng FN ở nguồn rủi ro cao.

## 14. Từ cặp match sang nhóm thực thể: tránh lỗi bắc cầu

Giả sử:

- A gần giống B, và reviewer xác nhận A–B là cùng một pháp nhân.
- B khá giống C về tên, nên thuật toán gắn cờ B–C.
- A và C có hai registry IDs **khác nhau đã xác minh**.

Không thể suy “A cùng B và B gần giống C ⇒ A cùng C”. **Điểm tương đồng không có tính bắc cầu**. Chỉ quan hệ “cùng thực thể” **đã xác minh nhất quán về scope** mới có thể dùng để tạo nhóm.

### 14.1. Cảnh báo khi dùng graph/connected components

Nếu mỗi cạnh có điểm trên 0,85 được nối vào một graph và lấy connected components, một cạnh false positive có thể gộp hai nhóm lớn. Phương án an toàn hơn:

1. Lưu graph các **candidate edges** riêng với graph các **verified identity links**.
2. Chỉ tạo verified edge khi có đủ evidence và không có **cannot-link** constraints.
3. Kiểm toàn nhóm trước merge: registry IDs, loại thực thể, tenant/scope, phiên bản, các quan hệ đã xác nhận khác.
4. Đảm bảo quy tắc cardinality (ví dụ tối đa một legal entity chuẩn cho mỗi đăng ký đã xác minh) không bị phá vỡ.
5. Lưu `merge_version`, reviewer, thời điểm, lý do và **cơ chế split/undo** nếu phát hiện nhầm.

### 14.2. Tách bản ghi nguồn với entity chuẩn

Thiết kế minh họa:

```text
source_records(
    source_system, record_id, display_name, normalized_name, ...
)

candidate_pairs(
    run_id, left_source, left_id,
    right_source, right_id, score, retrieval_reason, ...
)

verified_entity_links(
    entity_id, source_system, record_id,
    evidence_id, valid_from, valid_to, decision_version, ...
)

golden_entities(
    entity_id, canonical_display_name, entity_type,
    entity_status, version, ...
)
```

Các bảng là **thiết kế học tập**, không phải schema bắt buộc. Không xóa record gốc khi tạo `golden_entities`; một tên nguồn có thể còn giá trị lịch sử hoặc cho mục đích kiểm toán.

## 15. Đo chất lượng và giám sát pipeline đối sánh

### 15.1. Những số đo nên hiển thị

| KPI | Định nghĩa | Cảnh báo khi diễn giải |
| --- | --- | --- |
| `input_arrival_coverage` | Số record ID nguồn đã đến / số kỳ vọng từ manifest. | Không tự tạo expected từ số đã nhận. |
| `name_usable_share` | Số record có tên parse/normalize được / tổng record trong phạm vi. | Không tự loại tên rỗng khỏi mẫu số. |
| `candidate_generation_coverage` | Số record được xem qua ít nhất một blocking strategy / số record đủ điều kiện. | Có candidate không đồng nghĩa có match thật. |
| `candidate_pairs_per_record` | Số candidate trung bình/từng phân vị theo record. | Nhiều candidate có thể là tên quá phổ biến, tăng chi phí. |
| `candidate_recall` | Match thật được retrieve / match thật trong tập đối chứng. | Cần nhãn ngoài tập retrieved. |
| `verified_match_precision` | TP/(TP+FP) trên tập đã gán nhãn đúng thiết kế. | Không tính cặp chưa review là TN. |
| `verified_match_recall` | TP/(TP+FN), bao gồm FN do blocking. | Cần biết matching universe và sampling. |
| `review_queue_age` | Thời gian chờ các candidate chưa phân xử. | Định SLA theo rủi ro, owner. |
| `cannot_link_conflicts` | Số candidate/cluster xung đột verified IDs. | Không tự bỏ cảnh báo chỉ vì score cao. |
| `normalization_drift` | Thay đổi phân phối tên/mã nguồn khi version đổi. | Điểm score có thể biến động dù entity không đổi. |
| `match_decision_coverage` | Số cặp có nhãn xác minh / tập cặp cần xác minh theo policy. | Không dùng toàn bộ `N*(N-1)/2` nếu rule chỉ áp trong scope. |
| `reconciliation_rework` | Số link bị undo/split do sai. | Đo chi phí gộp nhầm sau khi đưa vào sản xuất. |

### 15.2. Một ví dụ mẫu số quyết định

Batch có **600 candidate pairs** được xếp vào diện review:

- `CONFIRMED_SAME_ENTITY = 90`.
- `CONFIRMED_DIFFERENT_ENTITY = 210`.
- `INSUFFICIENT_EVIDENCE = 270`.
- `NOT_APPLICABLE = 30` vì ngoài phạm vi policy sau khi kiểm.

```text
candidate_pairs = 600
applicable_candidates = 90 + 210 + 270 = 570
decided = 90 + 210 = 300
decision_coverage = 300 / 570 ≈ 52.63%
confirmed_same_share_among_decided = 90 / 300 = 30%
```

`30%` ở ví dụ là **tỷ lệ các cặp đã review được xác nhận cùng thực thể**, **không phải precision** của detector nếu không định nghĩa dự đoán positive/negative và nhãn đối chứng trên cùng tập. Cũng không được suy `90/600 = 15%` là tỷ lệ bản ghi nguồn bị trùng, vì một record có thể tham gia nhiều pair.

### 15.3. Giám sát thiếu dữ liệu và nhóm không được xét

Một nguồn không gửi bản ghi trong batch sẽ không sinh candidate, dẫn đến 0 FP/0 FN **trên tập quan sát**, nhưng không có nghĩa pipeline tốt. Cần:

- Đối chiếu `expected_source_records` từ manifest, số record nhận và số ID duy nhất.
- Kiểm `source_watermark`, `ingested_at`, `published_at` theo nhóm.
- Báo số record thiếu `display_name`, `region_code`, verified ID.
- Báo số record không được retrieve do blocking và số candidate bị cắt bởi top-K.
- Phân biệt `execution_status` (timeout, index unavailable, job failed) với `INSUFFICIENT_EVIDENCE` của kết luận danh tính.

### 15.4. Luồng xử lý an toàn

```mermaid
flowchart TD
    A["Raw source records + manifest"] --> B["Profile, parse, preserve raw"]
    B --> C["Normalize names, versioned aliases"]
    C --> D["Blocking/trigram candidate retrieval"]
    D --> E["Score text & context signals"]
    E --> F{"Evidence sufficient?"}
    F -->|Verified authoritative IDs| G["Verify scope + confirm match/conflict"]
    F -->|Only name similarity| H["Review queue"]
    F -->|Missing fields/reference| I["INSUFFICIENT_EVIDENCE + recheck"]
    H --> J["Independent human/reference review"]
    G --> K["Verified link/cannot-link versioned"]
    J --> K
    K --> L["Check cluster constraints & publish entity links"]
    I --> M["Reference readiness / source correction"]
    M --> D
    L --> N["Precision/recall, coverage, drift, split/undo metrics"]
```

### 15.5. Evidence log minh họa

```yaml
run_id: "dq-20261210-1030"
dataset: "master.suppliers"
left_source: "PROCUREMENT"
left_record_id: "P001"
right_source: "FINANCE"
right_record_id: "F801"
entity_grain: "legal_entity"
rule_id: "SUPPLIER_FUZZY_NAME_MATCH"
rule_version: "1.0"
normalization_version: "vi-name-v2"
blocking_strategy: "same_tenant_and_region_pgtrgm"
name_similarity_method: "pg_trgm"
name_similarity: 0.91
score_threshold_version: "thresholds-v1"
match_decision: "REVIEW_REQUIRED"
reason_code: "NAME_SIMILARITY_WITHOUT_VERIFIED_ID"
reference_ready: false
evaluated_at: "2026-12-10T10:30:00+07:00"
execution_status: "SUCCEEDED"
owner: "supplier-master-data"
recheck_at: "2026-12-10T14:00:00+07:00"
```

**Các điểm số và thời gian trong YAML là số minh họa**, không phải kết quả đo thực từ hai tên. `reference_ready=false` nghĩa là chưa có chứng cứ độc lập đủ; không được biến `match_decision` thành `CONFIRMED_SAME_ENTITY` chỉ vì `0.91` vượt threshold.

Với dữ liệu có thông tin cá nhân, chỉ lưu khóa truy vết và metadata tối thiểu, có chính sách lưu trữ/quyền truy cập rõ. **Không giả định hash trần của tên/email bảo đảm ẩn danh**: các giá trị có thể dễ đoán từ từ điển; phải cân nhắc giải pháp bảo vệ phù hợp cùng yêu cầu đối sánh.

## 16. Bài thực hành

### Bài 1 — Tương đồng tên và kết luận danh tính

Phân loại các cặp giả định:

| Cặp | Tín hiệu tên | Kết luận đủ bằng chứng? |
| --- | --- | --- |
| `Công ty Gió Mới` / `Cong ty Gio Moi` | Fold dấu có thể giống. | **Chưa**, cần ID đăng ký hoặc chứng cứ độc lập. |
| `Công ty An Bình` / `Công ty An Bình` | Tên giống 100%. | **Chưa**, có thể là hai pháp nhân. |
| Hai bản ghi tên khác nhau, **cùng mã đăng ký đã xác minh** trong cùng registry scope | Điểm tên có thể thấp. | Có thể **cùng pháp nhân** theo contract, vẫn kiểm type/scope. |
| Tên rất giống nhưng **hai mã đăng ký đã xác minh khác nhau** | Tương đồng cao. | **Không gộp hai pháp nhân** nếu registry xác nhận khác thực thể. |
| Tên rỗng, không có ID và context | Không tính hữu ích. | `INSUFFICIENT_EVIDENCE`. |

**Câu hỏi:** Vì sao không auto-merge cặp đầu? Vì bỏ dấu chỉ tạo **khả năng giống cách viết**, chưa phải bằng chứng cùng pháp nhân.

### Bài 2 — Tính Levenshtein

Cho `a = "gio moi"`, `b = "gio mai"`, dùng edit distance một phép thay thế và độ dài theo code point.

```text
levenshtein(a,b) = 1
max_length = 7
normalized_similarity = 1 - 1/7 = 6/7 ≈ 0.8571
```

**Hỏi:** `0.8571` có nghĩa có 85,71% xác suất là cùng công ty không? **Không.** Nó là điểm dựa trên khoảng cách chữ, chưa có hiệu chuẩn xác suất hay chứng cứ định danh.

### Bài 3 — Jaccard token với alias

Hai tên không dấu:

```text
A = "cong ty gio moi"
B = "cty gio moi"
```

**Đáp án trước mapping alias:** giao 2 token `{gio,moi}`, hợp 5 token, Jaccard = `2/5 = 0.40`. Sau alias `cty -> cong ty` **đã được duyệt**, hai tập token có thể bằng nhau, nhưng không vì thế tự gộp thực thể.

**Thử thêm:** Nếu từ `"logistics"` xuất hiện trong một tên, hãy phân tích tác động khi loại toàn bộ hậu tố pháp lý/thương hiệu; việc xóa token phân biệt có thể làm FP tăng.

### Bài 4 — Blocking và phép đếm cặp

Có `N=100000` bản ghi. Nếu không blocking, số cặp không thứ tự là **4.999.950.000**. Giả sử blocking tạo 120.000 candidate pairs, nhưng tập truth có 500 cặp match thật, trong đó 450 cặp xuất hiện trong candidate set.

```text
candidate_recall = 450 / 500 = 90%
blocking_missed_true_pairs = 500 - 450 = 50
```

**Hỏi:** Một classifier hoàn hảo trên 120.000 candidate pairs có thể đạt recall cuối cùng 100% không? **Không**, vì vẫn bỏ sót 50 cặp thật ngoài candidate set; recall tối đa dưới thiết kế này là **90%**.

### Bài 5 — Precision/recall toàn hệ thống

Tập nhãn 1.000 cặp có 70 cặp cùng thực thể. Hệ thống chọn 60 cặp match, trong đó 50 đúng.

**Đáp án:**

```text
TP = 50
FP = 10
FN = 20
TN = 920
precision ≈ 83.33%
recall ≈ 71.43%
FPR ≈ 1.08%
FNR ≈ 28.57%
```

**Câu hỏi:** Nếu tập nhãn chỉ được chọn từ các candidate điểm cao, có thể công bố recall toàn nguồn không? **Không**, cần tính cả match bị blocking bỏ sót hoặc đánh giá qua mẫu phù hợp.

### Bài 6 — SQL `pg_trgm` và nhóm khác khu vực

1. Tạo `GIN` index trên cột `name_folded`.
2. Dùng `similarity()` và toán tử `%` sinh cặp giữa `PROCUREMENT` với `FINANCE`.
3. Ghi lại những record không có `region_code` bị loại bởi blocking để tính coverage.
4. Thử một nhà cung cấp đổi trụ sở HN → HCM; giải thích vì sao blocking `same_region` có thể bỏ sót.
5. Thêm đường retrieval độc lập cho **verified registry ID** hoặc một fallback có ngân sách giới hạn.
6. Đánh giá kết quả trước và sau đổi threshold, báo candidate count, precision và recall trên tập nhãn độc lập.

**Gợi ý:** Đừng sửa `region_code` cho giống nhau chỉ để JOIN có kết quả. Sử dụng version và evidence để biết vì sao region khác.

### Bài 7 — Java, Unicode và dấu tiếng Việt

Dùng `VietnameseEntityNameMatcher`:

1. Kiểm `"Gió Mới"` và `"Gio Moi"` sau fold có chuỗi giống nhau.
2. Kiểm khác biệt ký tự `đ` và `d`; phải có mapping chính sách.
3. Kiểm tên chỉ có whitespace cho kết quả thiếu bằng chứng.
4. Kiểm hai mã registry **đã xác minh khác nhau** không auto-merge dù similarity bằng 1.
5. Kiểm hai mã registry đã xác minh giống nhau nhưng tên đổi; phải yêu cầu caller xác nhận chúng thuộc **cùng scope pháp lý**.
6. Kiểm `"C++ Lab"` và `"C Lab"` để thấy điểm nguy hiểm của việc bỏ ký hiệu; điều chỉnh normalization theo loại tên.

### Bài 8 — Ghép nhóm và tính bắc cầu

Ba record A, B, C:

- A và B có tên gần giống và cùng registry ID đã xác minh.
- B và C có điểm tên 0,95 nhưng **khác registry ID đã xác minh**.
- A và C có tên không giống nhau.

**Yêu cầu:** Có được gộp A, B, C thành một entity bằng connected components trên cạnh score ≥ 0,9 không?

**Đáp án:** Không. Cạnh B–C chỉ là **tín hiệu tên**, có xung đột ID đã xác minh. Phải lưu `cannot-link` và chỉ gộp A–B khi cùng grain, scope và evidence nhất quán.

### Bài 9 — Thiết kế một rule DATA_QUALITY

Một bảng `legal_entities_current` yêu cầu **một bản ghi active trên một pháp nhân đã xác minh**. Hãy thiết kế:

- Phạm vi `tenant + legal_registry_scope + legal_entity`.
- Bằng chứng xác nhận ID, mapping và phiên bản danh mục.
- Rule định danh `ONE_ACTIVE_RECORD_PER_ENTITY`: `FAIL` nếu cùng legal entity đã xác minh xuất hiện hai lần khi cấm lặp.
- `INSUFFICIENT_DATA` với candidate mới giống tên nhưng chưa xác minh.
- Manifest và arrival coverage để phát hiện nguồn chưa đến.
- Metrics riêng: confirmed duplicate entities, candidate pairs, review backlog, precision/recall, false merges, rework.

**Bài học:** Gặp hai tên giống nhau không đủ để tạo `FAIL` uniqueness; phải xác nhận hai bản ghi cùng pháp nhân và rằng **grains** của bảng không cho phép nhiều dòng.

### Bài 10 — Đúng hay sai?

| Phát biểu | Đúng/Sai | Lý do |
| --- | --- | --- |
| “Tên giống nhau 100% chắc chắn là cùng một thực thể.” | **Sai** | Có thể trùng tên giữa các pháp nhân. |
| “Tên khác dấu tiếng Việt có thể là ứng viên của cùng thực thể.” | **Đúng** | Fold giúp retrieval, không đủ để auto-merge. |
| “Điểm `similarity=0.9` là xác suất 90% cùng thực thể.” | **Sai** | Điểm kỹ thuật chưa hiệu chuẩn xác suất. |
| “Mã đăng ký đã xác minh có thể là evidence mạnh khi đúng scope.” | **Đúng** | Nhưng cần cùng registry, entity grain và version. |
| “Blocking giúp giảm số cặp phải so.” | **Đúng** | Đồng thời có thể làm tăng FN nếu quá chặt. |
| “Không có candidate có nghĩa hai thực thể chắc chắn khác nhau.” | **Sai** | Có thể bị bỏ sót do blocking hoặc thiếu metadata. |
| “Gộp record khi `name_folded` bằng nhau là đủ an toàn.” | **Sai** | Fold làm giảm khả năng phân biệt. |
| “A gần giống B, B gần giống C thì A, B, C luôn cùng thực thể.” | **Sai** | Tương đồng không có tính bắc cầu. |
| “Precision/recall cần tập truth đủ đại diện.” | **Đúng** | Chỉ review alert không đo được FN toàn nguồn. |
| “Bảng kết quả match phải giữ evidence, owner, version và khả năng undo.” | **Đúng** | Bảo đảm truy vết và xử lý false merge. |

## 17. Ghi nhớ

- **Đối sánh gần đúng tìm ứng viên, không tự chứng minh danh tính.** Điểm tên cao, tên không dấu giống nhau hoặc cùng nhiều token chỉ là tín hiệu; cần xác minh **entity grain, scope và bằng chứng độc lập**.
- Chuẩn hóa tên tiếng Việt phải có chính sách cho **Unicode, dấu, chữ `đ`, viết tắt, khoảng trắng, dấu câu**; giữ raw và `normalization_version`. Không áp fuzzy cho mã giao dịch/định danh mà khác một ký tự đã là khác thực thể.
- Kết hợp **Levenshtein, trigram, token similarity** với **blocking**, context và verified identity constraints; theo dõi **candidate recall** để không bỏ sót match thật trước khi scoring.
- Tách **candidate decision** (`REVIEW_REQUIRED`, `CONFIRMED_SAME_ENTITY`...) khỏi **DQ outcome** (`PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE`); không đổi candidate thành lỗi uniqueness hoặc xóa record khi chưa đủ chứng cứ.
- Với DATA_QUALITY, đo **precision/recall, false merge, missed merge, review SLA, coverage, chi phí, drift**; triển khai SQL PostgreSQL `pg_trgm`, Java 17, lưu lineage, xử lý replay/merge có version và tiếp tục kiểm **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời** của toàn pipeline.
