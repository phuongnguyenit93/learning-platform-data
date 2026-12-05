# Thiết kế thời hạn cố định và thời hạn theo từng mục

## Mục tiêu học tập

Trong chương **TTL và hết hạn** của module **DATA_CACHING**, bài học này giúp bạn thiết kế thời hạn sử dụng cache để giảm độ trễ và tải nguồn dữ liệu, đồng thời kiểm soát tính đúng đắn, độ mới và dung lượng. Sau bài học, bạn có thể:

- Phân biệt **TTL cố định** (*fixed TTL*), **TTL theo từng mục** (*per-entry TTL*) và **thời điểm hết hạn tuyệt đối** (*absolute expiration deadline*).
- Hiểu sự khác biệt giữa **expire-after-write**, **expire-after-access**, **TTL vật lý**, **soft TTL** và **giới hạn độ cũ**.
- Lựa chọn TTL dựa vào đặc tính thay đổi dữ liệu, nhu cầu đọc lại, thời điểm nghiệp vụ và ngân sách độ mới; nhận diện các trường hợp **không nên cache**.
- Thiết kế thời hạn riêng cho kết quả tìm thấy, kết quả không tồn tại, cấu hình ít thay đổi, dữ liệu theo chiến dịch và dữ liệu theo phạm vi tenant.
- Thực hành cấu hình và lưu ý vận hành với **Caffeine, Redis, Spring Cache**.
- Xác minh hiệu quả bằng hit ratio, độ trễ, số lượt đọc nguồn, eviction, stale data và hành vi khi nhiều key hết hạn cùng lúc.

## 1. TTL là gì và nó kiểm soát điều gì?

**Time to Live (TTL)** là thời hạn một mục cache được coi là còn hiệu lực theo chính sách vòng đời đã đặt. Trong một thiết kế phổ biến, khi entry hết hạn, lần đọc kế tiếp sẽ không dùng giá trị đó như một cache hit hợp lệ; ứng dụng phải tải lại, tái kiểm chứng hoặc xử lý theo chiến lược khác.

Ví dụ, một entry được ghi lúc **10:00:00** với TTL **300 giây**:

```text
10:00:00                          10:05:00
    |--------------------------------|
    |      khoảng thời gian TTL      |
    |                                |
 Ghi cache                       Hết hạn
```

Trong mô hình **expire-after-write**:

```text
expiresAt = timeOfWrite + configuredTTL
```

Công thức biểu diễn ý tưởng đơn giản; cách provider quản lý mốc thời gian, độ chính xác và làm sạch entry tùy công nghệ. Một lần **đọc** trong khoảng TTL không tự làm mới hạn theo chính sách expire-after-write. Một lần **ghi cập nhật** vào entry thường đặt lại mốc expire-after-write.

**Điều TTL không chứng minh:** nguồn dữ liệu còn nguyên tại 10:04. Nếu database đã được cập nhật lúc 10:01 mà không có invalidation hay revalidation, entry còn TTL vẫn có thể chứa dữ liệu cũ.

Cần phân biệt:

| Khái niệm | Ý nghĩa | Điều thường dễ nhầm |
| --- | --- | --- |
| **TTL** | Khoảng thời gian dự định giữ entry hợp lệ | Không đồng nghĩa thời gian dữ liệu chắc chắn đúng |
| **Expiration** | Entry hết hạn và không còn được chấp nhận theo chính sách | Không nhất thiết entry bị xóa vật lý ngay đúng mili giây hết hạn |
| **Eviction** | Provider loại entry vì hạn mức/cơ chế quản lý bộ nhớ | Có thể xảy ra **trước TTL** |
| **Invalidation** | Ứng dụng chủ động xóa/làm mất hiệu lực do dữ liệu đổi | Không cần chờ TTL hết |
| **Refresh/revalidation** | Đọc lại hoặc xác minh dữ liệu với nguồn | Có thể diễn ra trước khi entry hết hạn |
| **Freshness** | Dữ liệu có còn phù hợp với trạng thái nguồn và nghiệp vụ hay không | Không thể suy ra chỉ từ tuổi entry |

Một thiết kế TTL tốt phải xác định **giá trị nào được phép sử dụng, trong bao lâu, sau sự kiện nào phải bỏ, và điều gì xảy ra khi hết hạn**.

## 2. TTL cố định: một quy tắc thời hạn chung

**TTL cố định** dùng cùng một thời lượng cho các entry thuộc một phạm vi cấu hình, thường là một cache, domain hoặc loại kết quả:

```text
product-detail: tất cả entry có TTL = 5 phút
category-tree:  tất cả entry có TTL = 30 phút
```

Một cache sản phẩm có thể dùng:

```text
product:123 -> cache lúc 10:00 -> hết hạn lúc 10:05
product:456 -> cache lúc 10:03 -> hết hạn lúc 10:08
product:789 -> cache lúc 10:04 -> hết hạn lúc 10:09
```

Ở đây **thời lượng** bằng nhau, còn **mốc hết hạn tuyệt đối** khác nhau vì entry được ghi vào các thời điểm khác nhau.

### 2.1. Ưu điểm

- Đơn giản, dễ giải thích và kiểm chứng.
- Thuận tiện đặt TTL theo từng cache name/domain trong Spring Cache hoặc Caffeine.
- Dễ dự báo tuổi bản sao tối đa *theo thời điểm ghi cache*, khi có giả định rõ về nguồn và cách nạp.
- Ít metadata phải lưu hơn so với việc tính deadline riêng cho từng entry.

### 2.2. Giới hạn

- Các entry cùng domain có thể có mức biến động và độ cũ cho phép khác nhau.
- Một TTL đủ ngắn cho nhóm giá khuyến mãi có thể làm các sản phẩm ít thay đổi liên tục cache miss.
- Một TTL đủ dài để tăng hit ratio có thể che sự kiện thay đổi giá hoặc thông tin nhạy cảm.
- TTL cố định không tự căn theo mốc nghiệp vụ: vé hết bán lúc 18:00, chương trình khuyến mãi kết thúc lúc 23:59, token hết hiệu lực tại thời điểm nguồn xác định.

TTL cố định **phù hợp nhất** khi nhóm entry có hành vi cập nhật, yêu cầu độ mới và chi phí truy vấn tương đối giống nhau.

## 3. TTL theo từng mục: mỗi entry có thời lượng riêng

**Per-entry TTL** cho phép mỗi key/value có một khoảng sống được tính riêng. TTL có thể khác theo:

- **Loại kết quả:** FOUND và NOT_FOUND; negative caching thường cần thời gian ngắn hơn vì tài nguyên có thể sớm được tạo.
- **Thời điểm nghiệp vụ:** giá ưu đãi chỉ hợp lệ đến lúc kết thúc chương trình.
- **Đặc tính nguồn:** bản ghi thường đổi và bản ghi ít đổi có giới hạn độ mới khác nhau.
- **Phạm vi dữ liệu:** tenant, khu vực, dòng dữ liệu, quy định riêng theo hợp đồng.
- **Mức độ rủi ro:** nội dung công khai có thể chịu dữ liệu cũ; trạng thái quyền hoặc giá trị quyết định giao dịch yêu cầu cách xử lý nghiêm ngặt hơn.

Ví dụ:

| Entry | Bối cảnh | TTL lựa chọn để thử nghiệm |
| --- | --- | --- |
| `product:SKU-123` | Mô tả ít thay đổi | 10 phút |
| `product:SKU-999` | Tra cứu thành công nhưng **không tìm thấy** | 20 giây |
| `promotion:campaign-7` | Chương trình kết thúc sau 90 giây | Tối đa 90 giây, thường trừ biên an toàn |
| `config:tenant-42` | Có yêu cầu đồng bộ cấu hình trong 60 giây | Tối đa 60 giây hoặc invalidation theo sự kiện |
| `availability:warehouse-3:SKU-123` | Tồn kho đổi liên tục | Có thể không cache cho quyết định đặt hàng; cần thiết kế riêng |

Đây là **ví dụ chính sách**, không phải các TTL chuẩn của Caffeine, Redis hay Spring Cache. Mỗi giá trị phải được hiệu chỉnh theo nghiệp vụ và số liệu vận hành.

### 3.1. Hai cách tổ chức TTL theo từng mục

**Cách A: chia thành các cache/domain có TTL khác nhau.**

```text
positive-product-cache -> 10 phút
negative-product-cache -> 20 giây
promotion-cache        -> 1 phút
```

Cách này đơn giản nếu số nhóm nhỏ và mỗi nhóm có chính sách rõ ràng.

**Cách B: mỗi entry mang thông tin thời hạn riêng.**

```json
{
  "key": "pricing:prod:offer:v2:sku-SKU-123",
  "cachedAt": "2026-12-05T03:00:00Z",
  "businessDeadline": "2026-12-05T03:02:30Z",
  "sourceVersion": 42,
  "data": {
    "price": 199000,
    "currency": "VND"
  }
}
```

Ứng dụng tính TTL ngay lúc ghi từ `businessDeadline` hoặc một quy tắc động; cache provider phải **thực sự nhận TTL đó**. Chỉ lưu thêm trường `businessDeadline` trong JSON không làm Redis/Caffeine tự hết hạn đúng lúc.

Nếu chọn cách B, hãy quản lý **giới hạn TTL tối thiểu/tối đa, đồng hồ, giá trị âm và overflow**, đồng thời kiểm tra giá trị/nguồn có còn hợp lệ trước khi đưa vào cache.

## 4. TTL tương đối, deadline tuyệt đối và gia hạn khi truy cập

Ba chính sách sau có hành vi khác nhau dù có thể cùng biểu diễn bằng “300 giây”.

### 4.1. Expire-after-write: tính từ lần ghi

```text
10:00 ghi key       10:02 đọc key     10:05 hết hạn
     |-------------------|-------------------|
     |         lần đọc không kéo dài hạn       |
```

Nếu key được ghi lại lúc 10:04, thời hạn expire-after-write **có thể được đặt lại** theo cấu hình provider. Điều này hợp lý khi bản mới đã được tải hoặc kiểm chứng theo yêu cầu. Nhưng nếu ứng dụng ghi lại chính dữ liệu cũ để kéo dài tuổi cache mà không kiểm tra nguồn, nó có thể làm thời gian stale kéo dài ngoài ý định.

### 4.2. Expire-after-access: tính từ lần truy cập gần nhất

```text
10:00 ghi      10:04 đọc      10:08 đọc      10:13 hết hạn nếu không đọc tiếp
     |--------------|--------------|----------------|
         TTL 5 phút được kéo dài sau mỗi lần truy cập hợp lệ
```

Chính sách **expire-after-access** hữu ích khi muốn loại các entry ít dùng để giải phóng bộ nhớ, nhưng **không nên dùng làm cơ chế duy nhất giới hạn độ mới**. Một hot key được đọc liên tục có thể tồn tại vô thời hạn về mặt tuổi bản sao, nếu không có giới hạn từ lần ghi, refresh hoặc invalidation.

Nếu mục tiêu vừa giữ key đang hoạt động vừa hạn chế dữ liệu cũ, có thể kết hợp **giới hạn không hoạt động** và **giới hạn thời gian từ lần ghi/kiểm chứng**. Đừng mô tả expire-after-access như TTL bảo đảm dữ liệu không quá 5 phút cũ.

### 4.3. Deadline tuyệt đối: không được vượt mốc nghiệp vụ

Ví dụ, chương trình khuyến mãi kết thúc lúc **12:03:00 UTC**. Entry được cache lúc 12:01:30 UTC nên **thời gian còn lại chỉ 90 giây**, dù TTL mặc định của domain là 10 phút.

```text
TTL ghi = min(TTL chính sách, thời gian còn lại tới deadline)
```

Nếu có biên an toàn cho clock skew hoặc truyền thông, có thể giảm thêm TTL. Nếu deadline đã qua, **không cache theo điều kiện ưu đãi cũ**. Với mốc thay đổi theo lịch có tính dự đoán, việc invalidation hoặc dựng dữ liệu mới tại đúng thời điểm vẫn có thể cần thiết.

**Điểm khác biệt:** TTL tương đối quyết định bao lâu kể từ khi lưu; deadline tuyệt đối quyết định một thời điểm cuối không thể vượt qua. Redis hỗ trợ cả lệnh thời hạn tương đối và tuyệt đối, trong khi cache nội bộ có thể phải tự tính khoảng còn lại.

## 5. Cách lựa chọn TTL có căn cứ

Không nên chọn TTL chỉ vì “5 phút nghe có vẻ hợp lý”. Hãy đánh giá năm nhóm thông tin:

1. **Yêu cầu độ mới:** có thể chấp nhận dữ liệu cũ bao lâu? Điều gì xảy ra khi nguồn cập nhật ngay sau lần nạp cache?
2. **Đặc tính cập nhật:** dữ liệu đổi theo sự kiện, theo chu kỳ hay bất kỳ lúc nào? Có timestamp/version hoặc deadline nghiệp vụ đáng tin không?
3. **Độ lặp lại của lượt đọc:** key có được hỏi lại trong khoảng TTL hay không? Hot set có thay đổi theo thời gian không?
4. **Chi phí nguồn:** một lần miss có tốn database I/O, CPU, network hoặc quota API cao không?
5. **Ngân sách bộ nhớ và tải khi hết hạn:** TTL dài giữ nhiều key; TTL ngắn tăng miss, có thể kích hoạt stampede.

### 5.1. Bảng lựa chọn ban đầu

| Đặc tính dữ liệu | Điểm khởi đầu thường phù hợp | Điều phải xác minh |
| --- | --- | --- |
| Cấu hình ít đổi, có invalidation đáng tin | Fixed TTL tương đối dài theo domain | Invalidation đến đúng instance/tầng cache, kể cả lỗi sự kiện |
| Mỗi item có mốc kết thúc riêng | Per-entry TTL căn theo deadline | Không trả value sau deadline; kiểm tra clock và phiên bản |
| Kết quả tìm thấy và không tìm thấy | TTL khác nhau theo loại kết quả | Resource vừa tạo không bị negative entry che khuất |
| Session/credential có hạn gốc riêng | Không cache quá thời hạn gốc, thường cần kiểm tra nguồn/quyền | Cơ chế thu hồi sớm, quyền và tính đúng đắn |
| Kết quả biến động rất nhanh, hậu quả sai lớn | TTL rất ngắn hoặc **không cache** cho quyết định nghiệp vụ | Nguồn có thẩm quyền và giao dịch cần thiết |
| Dữ liệu lớn, truy cập thưa | TTL ngắn và eviction/admission thích hợp | Bộ nhớ, số key, lợi ích hit thực tế |

### 5.2. Một công thức an toàn hơn cho entry có deadline

Giả sử:

- `baseTTL` là TTL tối đa được phép theo domain.
- `deadline` là thời điểm giá trị sẽ **chắc chắn mất hiệu lực** theo một quy tắc nghiệp vụ đáng tin.
- `now` là thời điểm quyết định ghi cache.
- `safetyMargin` là khoảng dự phòng cho sai lệch đồng hồ/độ trễ theo chính sách.

Khi đó:

```text
remaining = deadline - now - safetyMargin
entryTTL  = min(baseTTL, remaining)

Nếu entryTTL <= 0: không ghi entry theo trạng thái hiện tại.
```

Ví dụ: cache lúc **12:00:00**, `baseTTL = 600 giây`, giá kết thúc hiệu lực lúc **12:03:10**, `safetyMargin = 10 giây`.

```text
Thời gian còn lại tới deadline = 190 giây
remaining = 190 - 10 = 180 giây
entryTTL  = min(600, 180) = 180 giây

Hạn dự kiến: 12:03:00 (trước mốc 12:03:10).
```

Đây vẫn là **cận trên có tính đến deadline đã biết**. Nếu nguồn thay đổi giá sớm hơn lịch, TTL không phát hiện được: phải có invalidation, revalidation hoặc quy tắc nguồn phù hợp.

### 5.3. Cần tránh hiểu sai về bảo đảm freshness

Nếu nguồn ghi dữ liệu lúc 10:01 và app nạp một bản sao cũ lúc 10:02 (ví dụ đọc từ replica chưa bắt kịp), gán TTL 30 giây **không làm bản sao thành đúng** trong 30 giây. TTL chỉ kiểm soát vòng đời của **giá trị đã nạp**, không kiểm tra tính đúng của lần nạp đó.

Một số ứng dụng lưu thêm `sourceVersion`, `sourceUpdatedAt` và `validatedAt`; chúng giúp quyết định kiểm tra lại dữ liệu, nhưng **metadata nội bộ vẫn không tự chứng minh nguồn chưa thay đổi** sau lần kiểm chứng.

## 6. TTL theo từng mục và các tình huống khó

### 6.1. Kết quả âm cần thời hạn riêng

Một ID chưa tồn tại có thể xuất hiện sau khi người dùng tạo resource mới. Nếu negative cache giữ marker `NOT_FOUND` trong 10 phút, các request sau create có thể tiếp tục thấy “không tìm thấy”.

Ví dụ:

```text
FOUND     -> TTL 10 phút
NOT_FOUND -> TTL 20 giây
```

Khi tạo mới, xóa hoặc khôi phục resource, cần **invalidation** cả trạng thái FOUND/NOT_FOUND liên quan sau commit theo hợp đồng. TTL âm ngắn giảm thời gian sai lệch nhưng không tự ngăn request cũ ghi lại marker NOT_FOUND sau create; hệ thống nghiêm ngặt có thể cần version/fencing, phối hợp nạp hoặc xác minh lại.

**Không cache timeout hoặc lỗi nguồn như NOT_FOUND.** Lỗi kỹ thuật không chứng minh key không tồn tại.

### 6.2. Thời hạn gắn với giá trị do nguồn trả về

Một API có thể trả:

```json
{
  "productId": "SKU-123",
  "price": 199000,
  "validUntil": "2026-12-05T03:02:30Z",
  "sourceVersion": 42
}
```

Ứng dụng chỉ nên sử dụng `validUntil` nếu đó là **mốc hợp lệ có ý nghĩa trong hợp đồng nguồn**. Phải chuyển đổi timezone, kiểm soát dữ liệu đầu vào, áp giới hạn domain và bảo đảm việc tính TTL gần thời điểm **ghi thực tế** vào cache. Nếu xử lý thông điệp mất 20 giây rồi mới ghi Redis với TTL tính từ 20 giây trước, khoảng lưu còn lại sẽ bị kéo dài sai nếu không tính lại.

### 6.3. Các entry của cùng domain có chính sách khác nhau

Giả sử cùng domain `product-detail` nhưng:

- Sản phẩm A có nội dung công khai ít thay đổi;
- Sản phẩm B có nội dung chỉ hợp lệ trong một chương trình giới hạn;
- Sản phẩm C phụ thuộc tenant và chỉ trả về khi quyền truy cập còn hiệu lực.

Một TTL duy nhất cho cả domain có thể không đạt yêu cầu. Có thể:

1. **Tách cache name/namespace** theo loại giá trị và policy;
2. **Dùng per-entry TTL** từ metadata đáng tin;
3. **Không cache** trường hợp cần xác nhận quyền/trạng thái tại nguồn ở mỗi quyết định.

Không dùng per-entry TTL làm lý do bỏ kiểm tra phân quyền. Hai request thuộc tenant hoặc quyền khác nhau vẫn phải dùng key đúng phạm vi và tuân thủ authorization.

### 6.4. TTL khi một value phụ thuộc nhiều nguồn

Một view tổng hợp từ catalog, pricing và inventory có thể chịu nhiều deadline:

```text
catalog còn hợp lệ theo chính sách: 10 phút
pricing hết khuyến mãi sau:        90 giây
inventory cần kiểm chứng lại sau:  15 giây
```

Nếu cache **cả view** như một khối, TTL thực tế phải đáp ứng yêu cầu của **mọi thành phần**; có thể bắt đầu bằng `min(600, 90, 15) = 15 giây`. Cách này dễ làm hit giảm. Đôi khi tốt hơn nên cache từng phần riêng, áp TTL và invalidation thích hợp rồi ghép kết quả khi đọc.

Đây là quyết định về **phạm vi dữ liệu được cache**, không chỉ về một con số TTL.

## 7. Hết hạn đồng loạt và cache stampede

Khi ứng dụng làm nóng cache cho nhiều key trong cùng một thời điểm, tất cả có thể có hạn giống nhau nếu dùng fixed TTL. Khi đó một lượng lớn key hết hạn gần đồng thời, tạo đột biến lượt tải xuống nguồn.

```mermaid
flowchart TD
    A[Nhiều entry được ghi cùng lúc] --> B[Cùng TTL 300 giây]
    B --> C[Nhiều entry hết hạn cùng mốc]
    C --> D[Nhiều cache miss]
    D --> E[Tăng QPS database/API nguồn]
    E --> F[Độ trễ p95/p99 tăng, có thể quá tải]
```

Với key được đọc rất nhiều, ngay cả **một key đơn lẻ** hết hạn cũng có thể khiến hàng trăm request đồng thời nạp lại. Đó là **cache stampede**. TTL theo entry giúp phân tán thời điểm hết hạn trong một số trường hợp, nhưng không tự ngăn các request cạnh tranh để tải cùng key.

### 7.1. TTL jitter có giới hạn

**Jitter** là cách thay đổi TTL một lượng nhỏ ngẫu nhiên nhằm tránh mọi key cùng hết hạn một lúc. Nếu `baseTTL = 300 giây` là **giới hạn độ mới tối đa**, có thể chỉ rút ngắn TTL:

```text
jitterPercent = 0,10
randomFactor  = một giá trị trong [0, 1]

effectiveTTL = baseTTL × (1 - jitterPercent × randomFactor)

Khoảng TTL ví dụ: 270–300 giây
```

Nếu cộng thêm jitter dương thành 300–330 giây, bạn có thể **vượt chính sách độ mới** nếu 300 giây đã là cận trên. Do đó phải phân biệt “TTL mục tiêu” với “TTL tối đa cho phép”.

Jitter không thay cho **single-flight** (gộp các request cùng nạp một key), tải lại sớm có kiểm soát, giới hạn nạp đồng thời hoặc các cơ chế bảo vệ nguồn dữ liệu khi cache miss.

### 7.2. Soft TTL và hard TTL

Một số hệ thống tách:

- **Soft TTL:** sau mốc này hệ thống nên bắt đầu revalidation/làm mới, có thể tạm phục vụ value cũ nếu nghiệp vụ cho phép.
- **Hard TTL:** sau mốc này không được sử dụng value chưa đủ mới theo chính sách; entry bị loại hoặc phải kiểm chứng lại.

Ví dụ `softTTL=4 phút` và `hardTTL=5 phút`. Từ phút thứ tư tới phút thứ năm, một request có thể nhận dữ liệu cũ đồng thời kích hoạt refresh nền, **nếu hợp đồng nghiệp vụ cho phép**. Sau mốc hard TTL, không được âm thầm phục vụ stale vô hạn khi nguồn lỗi.

Đây là **thiết kế ứng dụng**; cấu hình một lệnh TTL trong Redis hoặc một annotation Spring Cache đơn lẻ chưa chắc tự hỗ trợ đủ soft/hard TTL.

## 8. Áp dụng TTL cố định và theo từng mục với Caffeine

**Caffeine** là cache trong tiến trình Java, phù hợp cho dữ liệu đọc nhiều cần độ trễ thấp và có chính sách dung lượng rõ ràng. Nó cung cấp các chiến lược hết hạn và có thể xác định thời gian theo entry.

### 8.1. Fixed TTL với expireAfterWrite

Ví dụ Java:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, Product> productCache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .build();
```

Các entry trong `productCache` có thời gian expire-after-write là **5 phút từ lần ghi tương ứng**. `maximumSize` giới hạn **số entry**, không phải số byte. Nếu kích thước value rất khác nhau, cần đánh giá cơ chế giới hạn theo trọng số và bộ nhớ thực.

Caffeine không phải nguồn dữ liệu bền vững. Khi ứng dụng có nhiều instance, mỗi JVM có bản cache riêng; một lần ghi/xóa ở instance này không tự invalidation instance kia.

### 8.2. Fixed TTL theo khoảng không hoạt động

```java
Cache<String, Product> rarelyUsedCache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterAccess(Duration.ofMinutes(5))
        .build();
```

Ví dụ này làm entry hết hạn nếu không được truy cập trong khoảng 5 phút theo chính sách provider. **Nó không đặt giới hạn tổng tuổi dữ liệu từ lần ghi.** Với dữ liệu yêu cầu độ mới, cần thêm expire-after-write, invalidation hoặc refresh/validation theo chính sách.

### 8.3. Per-entry TTL với Expiry

Caffeine có API `Expiry<K, V>` để quyết định thời gian hết hạn biến thiên theo entry. Ví dụ value chứa một TTL đã được kiểm tra:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.time.Duration;

record CachedOffer(Offer value, Duration ttl) {}

Expiry<String, CachedOffer> policy = new Expiry<>() {
    @Override
    public long expireAfterCreate(
            String key, CachedOffer value, long currentTime) {
        return value.ttl().toNanos();
    }

    @Override
    public long expireAfterUpdate(
            String key, CachedOffer value, long currentTime,
            long currentDuration) {
        return value.ttl().toNanos();
    }

    @Override
    public long expireAfterRead(
            String key, CachedOffer value, long currentTime,
            long currentDuration) {
        return currentDuration;
    }
};

Cache<String, CachedOffer> offerCache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfter(policy)
        .build();
```

Trong ví dụ, TTL của mỗi entry được quyết định bởi `CachedOffer.ttl`, tính bằng **nano giây**. Khi đọc, hàm `expireAfterRead` trả về `currentDuration` nên **không cố ý gia hạn thời hạn**. Khi cập nhật value, `expireAfterUpdate` thiết lập thời lượng từ lần cập nhật theo quy tắc code.

**Điều kiện bắt buộc khi dùng mẫu:** `ttl` phải dương, hữu hạn và được giới hạn trước khi đưa vào cache; không chuyển `Duration` quá lớn làm `toNanos()` overflow. Nếu giá trị đã hết hạn, đừng lưu như một offer đang hợp lệ. Callback expiry phải nhẹ và không gây tác dụng phụ ngoài ý muốn. Hạn mức bộ nhớ/eviction vẫn phải cấu hình độc lập.

Ví dụ code này chưa xử lý đồng thời với cập nhật từ nguồn, invalidation khi khuyến mãi bị hủy trước hạn, hoặc luồng đọc có soft TTL. Các vấn đề đó phải thiết kế ở tầng ứng dụng.

## 9. Áp dụng với Redis: TTL là thuộc tính của từng key

**Redis** hỗ trợ đặt thời hạn ở mức key; ngay cả khi nhiều key thuộc cùng prefix, chúng có thể có TTL khác nhau.

### 9.1. TTL tương đối khi ghi value

```text
SET catalog:prod:product:v1:SKU-123 "<product-json>" EX 300
SET catalog:prod:product-missing:v1:SKU-999 "NOT_FOUND" EX 20
SET pricing:prod:offer:v2:SKU-123 "<offer-json>" PX 90000
```

- `EX 300` đặt hạn **300 giây**.
- `PX 90000` đặt hạn **90.000 mili giây**.
- `SET key value EX/PX` kết hợp ghi value và TTL trong cùng một lệnh, tránh khoảng hở giữa việc ghi value và đặt expire bằng hai lệnh riêng.

Các chuỗi `<product-json>` và `<offer-json>` đại diện cho dữ liệu đã serialize. Khi dùng Redis thật, ứng dụng cần chuẩn hóa key, serialize an toàn và xử lý timeout/lỗi.

### 9.2. TTL theo deadline tuyệt đối

Nếu nguồn cung cấp deadline đáng tin cậy, Redis có các lựa chọn expiration theo thời điểm Unix:

```text
SET pricing:prod:offer:v2:SKU-123 "<offer-json>" EXAT <unix-seconds>
```

Trong lệnh minh họa, `<unix-seconds>` phải được thay bằng mốc Unix timestamp tính theo **giây** của deadline hợp lệ; các biến thể mili giây cần dùng đơn vị tương ứng. Thời hạn tuyệt đối được so theo đồng hồ server/cache, nên cần xét sai lệch đồng hồ và biên an toàn khi mốc nghiệp vụ nghiêm ngặt.

Một cách khác là tính **TTL còn lại** ở ứng dụng rồi dùng `EX` hoặc `PX`. Phải tính gần thời điểm ghi; nếu job bị xếp hàng lâu, không được lấy số giây còn lại tại thời điểm nhận request rồi dùng nguyên giá trị sau khi job đã chờ.

### 9.3. Kiểm tra TTL và những giá trị đặc biệt

```text
TTL catalog:prod:product:v1:SKU-123
PTTL catalog:prod:product:v1:SKU-123
```

Thông thường:

| Kết quả TTL | Ý nghĩa |
| --- | --- |
| Số dương | Thời gian còn lại trước khi hết hạn; `TTL` tính theo giây, `PTTL` tính theo mili giây |
| `-1` | Key tồn tại nhưng **không có thời hạn hết hạn** |
| `-2` | Key không tồn tại theo trạng thái Redis nhìn thấy |

**Bẫy quan trọng:** ghi đè bằng `SET key value` không kèm expire thường **xóa TTL cũ**, khiến key tồn tại không thời hạn. Khi cập nhật value, cần đặt lại TTL có chủ đích hoặc dùng hành vi giữ TTL nếu đúng với hợp đồng nghiệp vụ; đừng để lần ghi cập nhật vô tình biến key thành bất tử.

**Redis xóa key hết hạn:** Redis kết hợp cơ chế phát hiện khi truy cập và dọn dẹp nền; việc giải phóng bộ nhớ vật lý có thể không diễn ra chính xác ngay mốc hết hạn. Không nên dùng số key còn trong memory như bằng chứng rằng entry vẫn hợp lệ để đọc.

### 9.4. Redis TTL không tự giải quyết mọi yêu cầu

- Dữ liệu có thể **bị eviction trước TTL** nếu cấu hình bộ nhớ và chính sách Redis cho phép.
- Một key nóng vừa hết hạn vẫn có thể kích hoạt nhiều request cùng gọi nguồn.
- TTL của Redis **không tự invalidation L1 Caffeine** ở các tiến trình ứng dụng.
- Đặt TTL cho key không tự bảo vệ khỏi ghi đè giá trị cũ trong race condition.
- Những giá trị yêu cầu quyền riêng, tenant hoặc locale phải dùng cache key đúng phạm vi, dù TTL có ngắn đến đâu.

## 10. Spring Cache: cấu hình TTL theo cache name và theo entry

**Spring Cache** là lớp trừu tượng cho thao tác cache phương thức. Annotation `@Cacheable` mô tả chỗ tra cứu/lưu kết quả; **TTL do cache provider và cấu hình quyết định**.

### 10.1. Fixed TTL theo cache name

Ví dụ với Spring Data Redis:

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Bean
RedisCacheManager cacheManager(
        RedisConnectionFactory connectionFactory) {

    RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(5));

    return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(defaults)
            .withInitialCacheConfigurations(Map.of(
                "product-detail",
                defaults.entryTtl(Duration.ofMinutes(10)),
                "product-missing",
                defaults.entryTtl(Duration.ofSeconds(20))))
            .build();
}
```

Trong ví dụ, hai cache name có TTL khác nhau. Đây là cấu hình minh họa cần kiểm tra tương thích với **phiên bản Spring Data Redis thực tế** và các cấu hình serializer, prefix, quyền Redis của dự án.

Có thể dùng `@Cacheable(cacheNames = "product-detail", ...)` cho dữ liệu FOUND. Nếu nghiệp vụ muốn cache NOT_FOUND với TTL khác, cần phân luồng tới cache name tương ứng hoặc cấu hình provider hỗ trợ TTL theo trạng thái. Chỉ đặt hai cache name trong cấu hình **không tự chuyển kết quả null sang cache âm**.

### 10.2. TTL thay đổi theo từng value

Với Spring Cache, không nên giả định một biểu thức `@Cacheable` mặc định tự chọn TTL từ thuộc tính `validUntil` trong payload. Nếu cần per-entry TTL có thể cân nhắc:

- Tách nhiều cache name khi có một số nhóm TTL hữu hạn.
- Dùng cache provider hỗ trợ **TTL theo entry** và cấu hình phiên bản tương ứng.
- Dùng thao tác lưu Redis trực tiếp với `EX`/`PX`/`EXAT` từ kết quả tính TTL, nhưng phải duy trì hợp đồng key và invalidation với phần còn lại của ứng dụng.
- Tùy chỉnh `CacheManager`/adapter nếu hệ thống thật sự cần một cache name có TTL theo từng item.

Mỗi phương án cần thử cả **cache hit, cache miss, update, expire, evict và invalidation**, vì hình thức annotation có thể che đi khác biệt giữa provider.

## 11. TTL, eviction, invalidation và dung lượng phải được xem cùng nhau

TTL ngắn thường giảm thời gian giữ entry; TTL dài có thể tăng khả năng hit nếu request lặp lại. Nhưng **tăng TTL không luôn làm hệ thống nhanh hơn**.

Ví dụ, cache có giới hạn 1.000 entry nhưng trong 5 phút có 100.000 key phân biệt và mỗi key chỉ được đọc một lần. Dù đặt TTL 10 phút, nhiều entry vẫn bị eviction trước khi dùng lại; cache còn có chi phí ghi và bộ nhớ. Trong trường hợp này, phải phân tích hot set, admission, key cardinality và kích thước value, không chỉ điều chỉnh TTL.

| Thay đổi | Kỳ vọng có thể xảy ra | Rủi ro cần theo dõi |
| --- | --- | --- |
| Tăng fixed TTL | Giảm miss nếu key được đọc lại | Dữ liệu cũ lâu hơn; số entry/bộ nhớ tăng |
| Giảm fixed TTL | Giới hạn tuổi bản sao theo thời gian ghi | Origin QPS tăng, p95/p99 xấu, stampede |
| Thêm TTL riêng cho negative result | Tránh giữ NOT_FOUND quá lâu | Phức tạp ở invalidation sau create |
| TTL theo deadline nghiệp vụ | Không dùng giá trị sau mốc hợp lệ đã biết | Clock skew; business deadline thay đổi sớm |
| Thêm jitter | Giảm đồng loạt hết hạn | Không bảo đảm chống stampede của từng hot key |
| Thêm revalidation/soft TTL | Có cơ hội phục vụ nhanh trong lúc làm mới | Tốn truy cập metadata; stale được phục vụ có điều kiện |
| Bổ sung invalidation theo sự kiện | Giảm stale khi nguồn đổi trước TTL | Event trễ/mất, race và nhiều tầng cache |

Cần phân biệt **entry đang tồn tại** với **entry được phép phục vụ**. Một số ứng dụng chọn giữ value để phục vụ stale khi nguồn lỗi; khi đó phải có **giới hạn stale riêng**, không dùng TTL vô hạn làm cách né lỗi.

### 11.1. Cập nhật TTL khi ghi mới hoặc ghi lại

Nếu một value có `validUntil` cố định, việc ghi lại value vào cache **không được làm deadline nghiệp vụ dịch ra tương lai**. Với expire-after-write đơn giản, một lần put lại sau 2 phút có thể cho thêm đủ 5 phút nếu ứng dụng không tính lại phần thời gian còn lại. Vì vậy, với dữ liệu có hạn gốc phải **tính lại TTL theo deadline thực** trước mỗi lần ghi.

Nếu một resource cập nhật với version mới và validUntil mới, phải lưu **payload, sourceVersion và hạn tương ứng** một cách nhất quán. Tránh cho giá trị mới dùng TTL cũ hoặc ngược lại.

## 12. Cách kiểm thử và đo hiệu quả của thiết kế

Cần đo trước/sau với điều kiện lưu lượng tương đương, gồm cache lạnh và cache đã làm ấm. Một thiết kế tốt cân bằng **độ trễ, tải nguồn, độ mới và dung lượng**.

### 12.1. Chỉ số nên có

| Chỉ số | Cách diễn giải |
| --- | --- |
| **Hit ratio** | Tỷ lệ lookup được cache phục vụ; chia theo domain/loại TTL |
| **Miss / origin QPS** | Số lần thực sự đọc database/API nguồn, đặc biệt tại mốc expire |
| **Latency p50/p95/p99** | Trải nghiệm trung bình và phần request bị chậm vì tải lại |
| **Expiration và eviction rate** | Vì sao entry không còn: hết hạn hay áp lực bộ nhớ |
| **Entry count, serialized bytes, hot set** | TTL có khiến cache giữ quá nhiều dữ liệu ít dùng không |
| **Stale served / freshness violations** | Có trả dữ liệu đã không còn hợp lệ; cần đối chứng đáng tin từ nguồn |
| **Refresh/revalidation rate** | Chi phí bổ sung để giữ dữ liệu mới |
| **Stampede/concurrent load count** | Bao nhiêu request cùng tải lại khi một key hết hạn |
| **Per-entry TTL distribution** | Có entry bị gán TTL bằng 0, âm, quá dài hoặc không có hạn không |
| **Business-deadline violations** | Có request dùng giá trị sau `validUntil` hay không |

### 12.2. Ma trận kiểm thử bắt buộc

| Tình huống | Hành vi mong muốn |
| --- | --- |
| Fixed TTL 5 phút, chỉ có lượt đọc | Không gia hạn hạn của expire-after-write |
| Expire-after-access 5 phút, có đọc đều | Entry còn sống theo inactivity policy, nhưng freshness phải có ràng buộc khác |
| Entry có deadline gần hơn fixed TTL | Không tồn tại như bản hợp lệ sau deadline |
| Deadline đã qua khi ghi | Bỏ qua cache entry hoặc xử lý như giá trị không còn hợp lệ |
| Ghi đè entry Redis không kèm TTL | Phát hiện nguy cơ mất TTL; code phải giữ/đặt lại hạn có chủ đích |
| Nguồn thay đổi ngay sau khi cache | Invalidation/revalidation đúng yêu cầu, không nhầm TTL là đảm bảo nhất quán |
| Tạo resource sau negative hit | NOT_FOUND cũ không che resource quá giới hạn cho phép |
| Nhiều key hết hạn đồng loạt | Origin QPS và p99 không vượt ngưỡng thiết kế |
| Một hot key hết hạn, nhiều request | Cơ chế single-flight/giới hạn tải hoạt động nếu đã thiết kế |
| Cache đầy bộ nhớ | Eviction diễn ra trước TTL khi cần và không gây bão truy vấn |
| L1 Caffeine + L2 Redis | Hai tầng có chính sách TTL/invalidation tương thích với yêu cầu |
| Clock không đồng bộ hoặc dữ liệu deadline sai | Fail safe theo quy tắc, không tạo TTL âm hoặc quá lớn |

### 12.3. Quy trình chọn TTL bằng thử nghiệm

1. **Phân nhóm dữ liệu** theo thay đổi và độ mới cho phép; đừng gộp domain khác nhau chỉ vì chúng dùng chung database.
2. **Đo phân bố lượt đọc và nguồn tải:** key nào được hỏi lại, chi phí nạp là bao nhiêu, p95/p99 của miss ra sao.
3. **Chọn TTL ban đầu** từ yêu cầu độ mới và các deadline nghiệp vụ, chứ không chỉ từ hit ratio mong muốn.
4. **Đặt giới hạn dung lượng, chính sách eviction và stampede protection** tương ứng.
5. **Thử trên workload đại diện**, so sánh hit, origin QPS, độ trễ, eviction, memory và độ cũ thực sự.
6. **Điều chỉnh có kiểm soát:** tăng TTL khi dữ liệu cho phép và có hit hữu ích; giảm/tách TTL khi phát hiện vi phạm độ mới hoặc key có đặc tính khác biệt.
7. **Ghi rõ hợp đồng vận hành:** mỗi nhóm cache có owner, key format, nguồn dữ liệu, TTL tối đa, invalidation, fallback và metric.

## 13. Bài tập tình huống

Dịch vụ bán hàng dùng Redis làm cache chia sẻ và có một số xử lý trong Caffeine:

- **Danh mục sản phẩm:** 20.000 key, được cập nhật qua công cụ quản trị; nếu có thay đổi, cần phản ánh trong vòng 5 phút.
- **Giá khuyến mãi:** mỗi sản phẩm có `validUntil` khác nhau; sản phẩm A hết hạn sau 70 giây, B hết hạn sau 400 giây.
- **Tra cứu ID không tồn tại:** sản phẩm có thể được tạo mới bất kỳ lúc nào.
- **Thông tin tồn kho:** thường xuyên thay đổi và được dùng để quyết định có chấp nhận đơn hàng hay không.
- Nhóm đặt fixed TTL chung **10 phút** cho mọi loại dữ liệu vì muốn tăng hit ratio.

**Câu hỏi:**

1. Vì sao fixed TTL 10 phút cho toàn bộ key có thể vi phạm yêu cầu độ mới của danh mục?
2. Có nên để giá A và B đều sống thêm 10 phút? Giả sử TTL domain tối đa 5 phút và `safetyMargin=10 giây`, hãy tính TTL của A/B tại lúc tạo cache.
3. Với key NOT_FOUND, TTL 10 phút có nguy cơ gì khi người dùng tạo sản phẩm mới?
4. Vì sao không thể dùng riêng expire-after-access 5 phút để đảm bảo dữ liệu không quá 5 phút cũ?
5. Một entry Redis đang có TTL 60 giây; ứng dụng gọi `SET key value` không có `EX`/`PX`. Nêu nguy cơ.
6. Nếu 5.000 hot key được prewarm vào cùng giây và đều có fixed TTL 300 giây, chuyện gì có thể xảy ra sau 5 phút? Các biện pháp phù hợp?
7. Với hệ thống nhiều instance, thay TTL ở Caffeine có tự làm Redis hoặc các L1 khác invalidation không?
8. Chỉ số nào chứng minh TTL mới **thực sự giảm tải** mà vẫn bảo đảm độ mới?

**Gợi ý đối chiếu:**

- TTL 10 phút có thể khiến nội dung mới không hiển thị trong hơn mức 5 phút nếu không có invalidation; cần TTL phù hợp hoặc invalidation được bảo đảm theo yêu cầu.
- Với A: `70 - 10 = 60 giây`, `min(300, 60) = 60 giây`. Với B: `400 - 10 = 390 giây`, `min(300, 390) = 300 giây`. Nếu chiến dịch có thể thay đổi sớm, vẫn cần invalidation.
- NOT_FOUND có thể che sản phẩm mới; TTL âm ngắn hơn và invalidation sau create/restore là các biện pháp quan trọng.
- Expire-after-access gia hạn khi có lượt đọc; một key nóng có thể sống rất lâu và tiếp tục trả bản sao cũ.
- `SET` không kèm expire có thể làm mất TTL, tạo key không hết hạn trừ khi được xử lý lại.
- Hết hạn đồng loạt tạo nhiều miss và tăng origin QPS; dùng jitter trong giới hạn độ mới, nạp lại có điều phối/single-flight và giới hạn tải.
- Mỗi tầng có vòng đời riêng; phải thiết kế invalidation/TTL nhất quán theo topology.
- Quan sát hit/miss, origin QPS, p95/p99, expiration/eviction, stale served, memory và vi phạm business deadline trong workload tương đương.

## Ghi nhớ

**TTL cố định** đơn giản và phù hợp với những entry có yêu cầu vòng đời giống nhau. **TTL theo từng mục** phù hợp khi các giá trị có mức độ biến động, trạng thái FOUND/NOT_FOUND hoặc deadline nghiệp vụ khác nhau. Cần phân biệt expire-after-write với expire-after-access, thời lượng tương đối với thời điểm tuyệt đối, và expiration với eviction hoặc invalidation. Với dữ liệu có deadline, không ghi cache vượt thời điểm hợp lệ; với dữ liệu có thể đổi sớm, phải có chiến lược cập nhật/kiểm chứng ngoài TTL. Khi dùng Caffeine, Redis và Spring Cache, hãy kiểm tra **provider thực sự áp TTL thế nào**, khả năng cấu hình từng entry, tác động nhiều tầng và các lỗi khi ghi đè. Cuối cùng, chỉ đánh giá thiết kế TTL thành công khi đồng thời quan sát được **độ trễ, tải nguồn, độ mới, dung lượng và hành vi khi hàng loạt key hết hạn**.
