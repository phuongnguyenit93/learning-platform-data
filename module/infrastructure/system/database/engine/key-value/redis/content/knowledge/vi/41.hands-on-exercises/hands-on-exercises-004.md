# Theo dõi người dùng hoạt động bằng Bitmap và HyperLogLog

Bài thực hành ghi nhận người dùng hoạt động theo ngày bằng hai cấu trúc Redis: Bitmap để đếm chính xác khi có ánh xạ ID phù hợp, và HyperLogLog để ước lượng số phần tử khác nhau với bộ nhớ nhỏ. Bạn sẽ dùng cùng một tập sự kiện để so kết quả, kiểm tra trùng lặp, hợp nhiều ngày và đo dung lượng thật.

Điểm cần làm rõ là mỗi cấu trúc trả lời được câu hỏi nào. Bitmap có thể kiểm tra một người dùng đã hoạt động hay chưa nếu biết offset của họ. HyperLogLog chỉ phục vụ ước lượng cardinality; nó không có API liệt kê hoặc kiểm tra membership của từng người dùng.

Các lệnh lấy Redis 7.2 làm mốc, mã Java minh họa dùng Jedis 5.1. Chỉ thao tác trên Redis thực hành hoặc các key fixture được cấp riêng cho lượt thử.

## 1. Định nghĩa chỉ số trước khi ghi dữ liệu

Hợp đồng của bài:

| Thuộc tính | Quy ước |
|---|---|
| Phạm vi | Một tenant trong một ngày nghiệp vụ |
| Ngày nghiệp vụ | Theo Asia/Ho_Chi_Minh |
| Người dùng | Một ID ổn định, chuẩn hóa theo hợp đồng |
| Hoạt động | Có ít nhất một sự kiện hợp lệ trong ngày |
| Nhiều sự kiện cùng người/ngày | Chỉ tính là một người dùng hoạt động |
| Tổng hợp nhiều ngày | Đếm tập hợp người khác nhau, không cộng số ngày một cách máy móc |

Số người hoạt động hằng ngày, thường gọi là DAU, khác số request hoặc số sự kiện. Một người gửi 100 request vẫn chỉ góp một phần tử vào tập người hoạt động của ngày đó.

Bài dùng ngày lịch. Hợp bảy bucket ngày không tự là một cửa sổ chính xác “168 giờ tính từ thời điểm hiện tại”. Nếu cần cửa sổ trượt, phải chọn cách chia thời gian và tổng hợp khác phù hợp.

## 2. Chọn cấu trúc theo câu hỏi

| Khả năng | Bitmap | HyperLogLog |
|---|---|---|
| Đếm distinct | Chính xác nếu ánh xạ ID đúng và dữ liệu đủ | Ước lượng |
| Kiểm tra một user có hoạt động không | GETBIT với offset tương ứng | Không hỗ trợ membership |
| Hợp nhiều ngày | BITOP OR rồi BITCOUNT | PFCOUNT nhiều key hoặc PFMERGE |
| Giao các tập ngày | Có thể dùng BITOP AND | Không có phép giao chính xác tương đương |
| Xóa một user khỏi tập | Có thể xóa bit nếu đúng ngữ nghĩa | Không có lệnh xóa một phần tử riêng |
| Bộ nhớ | Phụ thuộc offset lớn nhất, không chỉ số bit 1 | Cấu trúc HLL có kích thước bị chặn theo representation |
| Điều kiện ID | Cần offset số nguyên ổn định, không va chạm | Có thể dùng ID dạng chuỗi ổn định |

Bitmap không phải một kiểu dữ liệu Redis độc lập ở tầng TYPE; nó dùng String và các lệnh bit. HyperLogLog cũng được giữ trong String theo định dạng riêng. TYPE trả String không chứng minh hai loại key có cùng hợp đồng byte.

## 3. Ánh xạ user ID sang offset là một phần tính đúng

Tập fixture nhỏ:

| User ID | Offset Bitmap |
|---|---:|
| u-alice | 0 |
| u-binh | 1 |
| u-chi | 2 |
| u-dung | 3 |

Một offset phải thuộc đúng một danh tính trong phạm vi mapping và được giữ ổn định qua các ngày cần tổng hợp. Nếu ngày thứ nhất offset 1 là u-binh nhưng ngày thứ hai là u-dung, phép OR không còn đếm đúng người khác nhau.

Không dùng một hàm băm tùy tiện để biến user ID thành bit rồi vẫn gọi kết quả là chính xác. Hai user va chạm sẽ cùng bật một bit và gây đếm thiếu.

Trong hệ thống thật, có thể cần một nguồn cấp ID số liên tiếp hoặc bảng ánh xạ hai chiều được quản lý. Chi phí lưu mapping, đồng thời cấp ID và khôi phục mapping cũng phải được tính; nó không miễn phí chỉ vì Bitmap nhỏ.

## 4. Tránh offset thưa và quá lớn

Độ dài nội dung Bitmap gần đúng:

```text
số byte cần có = floor(offset_lớn_nhất / 8) + 1
```

Đặt một bit ở vị trí rất xa có thể làm Redis cấp phát một String chứa nhiều byte 0 ở giữa. Bitmap không tự là một cấu trúc sparse theo danh sách ID được bật.

Ở mốc Redis của bài, offset SETBIT nằm trong miền giới hạn của String bitmap tương ứng, với mức tối đa rất lớn so với nhiều bài thực hành. Nhưng giới hạn máy chủ không phải ngân sách phù hợp cho ứng dụng.

Ví dụ ID ngoài nghiệp vụ tới cỡ một tỷ có thể kéo theo khoảng 125 triệu byte nội dung chỉ để đặt một bit. Không thử cấp phát như vậy trên Redis dùng chung. Đặt giới hạn offset nhỏ, có chủ đích trong fixture.

Một vũ trụ mười triệu offset cần khoảng 1,25 triệu byte nội dung mỗi Bitmap dù chỉ một phần user hoạt động ở cuối miền. HLL có thể phù hợp hơn nếu chỉ cần số lượng gần đúng và không cần membership.

## 5. Thiết kế key để hợp nhiều ngày

Quy ước fixture:

```text
activity:{exercise-001}:bitmap:2026-11-29
activity:{exercise-001}:bitmap:2026-11-30
activity:{exercise-001}:hll:2026-11-29
activity:{exercise-001}:hll:2026-11-30
```

Thay `exercise-001` bằng mã lượt thực hành riêng nếu nhiều người dùng chung Redis. Các ngày cố định ở đây là dữ liệu fixture, không tự được hiểu là ngày hiện tại.

Cùng hash tag giúp các key tham gia lệnh nhiều khóa ở cùng slot khi chạy Cluster. Đổi lại, dữ liệu của tag đó tập trung vào một slot; không dùng tag cố định cho toàn bộ tenant của một hệ thống lớn nếu mục tiêu là phân tán.

Trong dịch vụ thật, tag có thể dựa trên tenant/phạm vi tổng hợp, ngày nằm ở phần ngoài. Nếu phân tán mỗi ngày sang slot khác nhau, phải xem lại cách thực hiện phép hợp nhiều ngày; một lệnh BITOP hoặc PFCOUNT nhiều key không tùy ý vượt các slot.

## 6. Chuẩn bị tập sự kiện có trùng lặp

Fixture:

```text
Ngày 1: u-alice, u-binh, u-binh, u-chi
Ngày 2: u-binh, u-dung
```

Nguồn sự thật chính xác:

```text
Ngày 1: {u-alice, u-binh, u-chi} -> 3
Ngày 2: {u-binh, u-dung}         -> 2
Hợp:    {u-alice, u-binh, u-chi, u-dung} -> 4
Giao:   {u-binh} -> 1
```

Tổng DAU hai ngày bằng 5, còn unique trong hai ngày bằng 4. Sự khác biệt là một trong những kết quả cần chứng minh.

Với fixture đã tồn tại từ lần chạy trước, dọn đúng các key của lượt thử hoặc dùng tag mới. Không dùng FLUSHALL/FLUSHDB trên một Redis chia sẻ.

## 7. Bước A: ghi và đọc Bitmap

Ngày thứ nhất:

```redis
SETBIT activity:{exercise-001}:bitmap:2026-11-29 0 1
SETBIT activity:{exercise-001}:bitmap:2026-11-29 1 1
SETBIT activity:{exercise-001}:bitmap:2026-11-29 1 1
SETBIT activity:{exercise-001}:bitmap:2026-11-29 2 1
BITCOUNT activity:{exercise-001}:bitmap:2026-11-29
```

BITCOUNT phải bằng 3 nếu fixture mới và không có writer khác. SETBIT trả bit cũ tại offset, không trả tổng số user. Lần bật lại offset 1 không làm count tăng.

Ngày thứ hai:

```redis
SETBIT activity:{exercise-001}:bitmap:2026-11-30 1 1
SETBIT activity:{exercise-001}:bitmap:2026-11-30 3 1
BITCOUNT activity:{exercise-001}:bitmap:2026-11-30
```

Kỳ vọng count 2.

Kiểm tra membership:

```redis
GETBIT activity:{exercise-001}:bitmap:2026-11-29 1
GETBIT activity:{exercise-001}:bitmap:2026-11-29 3
```

Kết quả lần lượt là 1 và 0 theo mapping đã chọn. GETBIT trả 0 trên một offset chưa bật không tự cho biết user chưa từng được cấp mapping; việc hiểu danh tính vẫn thuộc hợp đồng ứng dụng.

## 8. Bước B: ghi HyperLogLog trên cùng tập ID

```redis
PFADD activity:{exercise-001}:hll:2026-11-29 u-alice u-binh u-binh u-chi
PFADD activity:{exercise-001}:hll:2026-11-30 u-binh u-dung
PFCOUNT activity:{exercise-001}:hll:2026-11-29
PFCOUNT activity:{exercise-001}:hll:2026-11-30
```

Các ước lượng cần được so với cardinality thật 3 và 2. Với tập nhỏ có thể quan sát đúng các con số đó, nhưng không biến một fixture nhỏ thành lời hứa HLL luôn chính xác.

PFADD trả thông tin representation có thay đổi theo kết quả lệnh, không trả DAU và cũng không phải một API membership chính xác cho từng user.

Thêm lại cùng ID:

```redis
PFADD activity:{exercise-001}:hll:2026-11-29 u-binh
PFCOUNT activity:{exercise-001}:hll:2026-11-29
```

Thêm lại cùng phần tử không tạo một phần tử distinct mới. Tuy nhiên, không dùng giá trị PFADD trả về để kết luận rằng một ID chắc chắn đã/ chưa thuộc tập người dùng như kiểm tra một Set chính xác.

## 9. Hiểu sai số HLL đúng cách

Redis HyperLogLog có sai số chuẩn khoảng 0,81% theo thiết kế ước lượng của nó. Đây không phải một biên cứng rằng mọi lần chạy đều nằm trong cộng/trừ 0,81%.

Khi đánh giá:

```text
relativeError = abs(estimated - exact) / exact
```

Với exact bằng 0, xử lý riêng thay vì chia cho 0.

Không viết một test cho mọi tập dữ liệu đều bắt buộc relativeError không quá 0,0081 rồi coi mọi trường hợp ngoài đó là bug Redis. Một tiêu chí sản phẩm phải dựa trên mức sai số chấp nhận, nhiều tập dữ liệu đại diện và mô hình xác suất phù hợp.

Nếu yêu cầu là hạn mức cứng, tính tiền hoặc danh sách chính xác của từng user, HLL có thể không đáp ứng vai trò đó chỉ bằng cách chọn một ngưỡng sai số trong test.

## 10. Bước C: hợp nhiều ngày bằng Bitmap

Tạo key tổng hợp riêng của lượt thử:

```redis
BITOP OR activity:{exercise-001}:query:union-days activity:{exercise-001}:bitmap:2026-11-29 activity:{exercise-001}:bitmap:2026-11-30
BITCOUNT activity:{exercise-001}:query:union-days
```

BITCOUNT kết quả phải bằng 4. BITOP trả độ dài String đích theo byte, không trả số user trong hợp.

Thử giao:

```redis
BITOP AND activity:{exercise-001}:query:intersection-days activity:{exercise-001}:bitmap:2026-11-29 activity:{exercise-001}:bitmap:2026-11-30
BITCOUNT activity:{exercise-001}:query:intersection-days
```

Kỳ vọng 1. Điều này dựa trên cùng một mapping offset ở hai ngày.

Key tổng hợp có vòng đời riêng. BITOP ghi đích và không tự sao chép TTL từ các nguồn; khi ghi lại đích, cần kiểm tra và gắn lại thời hạn theo hợp đồng, không giả định TTL cũ được giữ.

## 11. Bước D: hợp nhiều ngày bằng HLL

Có thể ước lượng hợp trực tiếp:

```redis
PFCOUNT activity:{exercise-001}:hll:2026-11-29 activity:{exercise-001}:hll:2026-11-30
```

Nó ước lượng tập hợp distinct, không cộng hai PFCOUNT độc lập.

Hoặc tạo HLL tổng hợp với key đích mới:

```redis
PFMERGE activity:{exercise-001}:query:hll-union-run1 activity:{exercise-001}:hll:2026-11-29 activity:{exercise-001}:hll:2026-11-30
PFCOUNT activity:{exercise-001}:query:hll-union-run1
```

Đích mới giúp tránh nhiễm dữ liệu từ một lần tổng hợp trước. Với PFMERGE, một HLL đã có ở đích có thể tham gia vào tập merge theo ngữ nghĩa lệnh; không tái sử dụng tùy tiện cùng đích cho các cửa sổ khác nhau rồi mong nó chỉ còn đúng các nguồn vừa liệt kê.

Nếu không cần lưu kết quả, PFCOUNT nhiều key có thể tránh việc quản lý một key scratch. Vẫn cần giới hạn số nguồn và chi phí hợp theo nhu cầu.

Không lấy hai cardinality HLL cộng/trừ nhau để tuyên bố giao chính xác. Sai số và thông tin đã mất trong representation làm bài toán khác với BITOP AND trên mapping chính xác.

## 12. Bước E: gắn TTL và kiểm tra nguồn/đích

Fixture có thể dùng TTL ngắn như 900 giây cho các key được tạo:

```redis
EXPIRE activity:{exercise-001}:bitmap:2026-11-29 900
EXPIRE activity:{exercise-001}:bitmap:2026-11-30 900
EXPIRE activity:{exercise-001}:hll:2026-11-29 900
EXPIRE activity:{exercise-001}:hll:2026-11-30 900
EXPIRE activity:{exercise-001}:query:union-days 900
EXPIRE activity:{exercise-001}:query:intersection-days 900
EXPIRE activity:{exercise-001}:query:hll-union-run1 900
```

Đọc PTTL từng nhóm để xác minh. Đây là TTL fixture để cleanup; dịch vụ thật nên tính thời hạn giữ theo ngày nghiệp vụ và cửa sổ query cần phục vụ, chẳng hạn giữ đủ các ngày cho báo cáo bảy ngày.

Không mặc định cập nhật mỗi lần hoạt động sẽ đặt lại một TTL trượt ngoài ý định. Có thể dùng mốc tuyệt đối được tính một lần cho bucket ngày.

Nếu một ngày nguồn đã hết hạn hoặc bị mất, phép hợp có thể xem nguồn vắng như tập rỗng theo lệnh. Kết quả số không tự phân biệt “không có ai hoạt động” với “dữ liệu ngày đó không còn”. Báo cáo cần biết độ đầy đủ của dữ liệu theo hợp đồng vận hành.

## 13. Ghi từ Java với các lệnh idempotent theo cùng sự kiện

Giả sử tầng trước đã xác thực tenant, ánh xạ user sang offset, xác định ngày và tính expiresAt. Mẫu adapter có thể dùng pipeline để giảm lượt chờ mạng:

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.Pipeline;
import redis.clients.jedis.Response;

public final class ActivityWriter {
    private final JedisPool pool;

    public ActivityWriter(JedisPool pool) {
        this.pool = pool;
    }

    public void record(
            String bitmapKey,
            String hllKey,
            String stableUserId,
            long denseOffset,
            long expiresAtEpochSecond) {
        if (denseOffset < 0 || denseOffset > 1_000_000) {
            throw new IllegalArgumentException("Offset exceeds exercise budget");
        }
        if (stableUserId == null || stableUserId.isBlank()) {
            throw new IllegalArgumentException("User ID is required");
        }

        try (Jedis jedis = pool.getResource();
             Pipeline pipeline = jedis.pipelined()) {
            Response<Boolean> oldBit = pipeline.setbit(
                    bitmapKey, denseOffset, true);
            Response<Long> hllChanged = pipeline.pfadd(hllKey, stableUserId);
            Response<Long> bitmapExpiry = pipeline.expireAt(
                    bitmapKey, expiresAtEpochSecond);
            Response<Long> hllExpiry = pipeline.expireAt(
                    hllKey, expiresAtEpochSecond);

            pipeline.sync();

            oldBit.get();
            hllChanged.get();
            if (bitmapExpiry.get() != 1L || hllExpiry.get() != 1L) {
                throw new IllegalStateException("Expiry was not applied");
            }
        }
    }
}
```

Đây là mẫu ghép lệnh, không phải một transaction nguyên tử. Có thể có một phần thành công hoặc kết quả chưa rõ khi lỗi. Mã sản phẩm cần kiểm tra key, mapping, mốc hạn, reply và chính sách lỗi đầy đủ hơn.

SETBIT lên 1 ở cùng offset và PFADD cùng ID có tính lặp lại phù hợp cho thao tác ghi nhận distinct. Retry có thể giúp hoàn tất một chuyển giao chưa đủ, nhưng phải giữ nguyên ngày, ID, mapping và mốc hết hạn. Không tính lại ngày hiện tại khi retry một hoạt động của ngày trước nếu hợp đồng đã chốt bucket từ lần nhận đầu.

Nếu cần hai cấu trúc luôn thay đổi cùng một phạm vi không bị client khác xen vào, có thể thiết kế Lua trên các key cùng slot. Vẫn phải kiểm tra đầu vào, lỗi từng lệnh và giới hạn không có rollback tổng quát; không chỉ đổi pipeline thành script rồi bỏ phần phục hồi.

## 14. Kiểm tra lỗi dữ liệu và namespace

Những ca cần thử trên key fixture riêng:

| Ca | Điều cần quan sát |
|---|---|
| Cùng user, cùng ngày, nhiều lần | Bitmap distinct không tăng thêm; HLL không tạo phần tử distinct mới |
| Hai user cùng offset do mapping lỗi | Bitmap đếm thiếu, phát hiện lỗi hợp đồng ID |
| Cùng user bị đổi offset giữa các ngày | Hợp Bitmap có thể đếm sai |
| Cùng user có hai cách viết ID | HLL có thể coi là hai phần tử nếu byte khác nhau |
| Key HLL bị ghi thành văn bản thường | Lệnh HLL báo lỗi dữ liệu/representation phù hợp |
| Key Bitmap bị service khác ghi đè | Bit có thể mất hoặc mang nội dung không đúng ý nghĩa |
| TTL nguồn thiếu | Dữ liệu tăng lâu hơn retention dự kiến |
| Hai nguồn khác slot trên Cluster | Lệnh nhiều khóa không được giả định tự chạy xuyên slot |

Không GET binary rồi chuyển tùy tiện sang String UTF-8 và SET lại như một cách sao chép Bitmap hoặc HLL. Việc giải mã/encode lại có thể làm đổi byte. Dùng API hoặc cơ chế sao chép phù hợp nếu thật sự cần giữ representation.

Namespace giúp tránh trộn một JSON String với String chứa Bitmap/HLL. TYPE chỉ là bước kiểm tra cấu trúc Redis, chưa đủ xác nhận đúng định dạng semantic.

## 15. Đo bộ nhớ bằng dữ liệu có kiểm soát

Đo từng key:

```redis
STRLEN activity:{exercise-001}:bitmap:2026-11-29
MEMORY USAGE activity:{exercise-001}:bitmap:2026-11-29 SAMPLES 5
STRLEN activity:{exercise-001}:hll:2026-11-29
MEMORY USAGE activity:{exercise-001}:hll:2026-11-29 SAMPLES 5
```

Một Bitmap chỉ cần một byte nội dung cho fixture offset 0 tới 3, nhưng MEMORY USAGE còn có overhead của object/key/allocator. Không mong kết quả tổng đúng bằng một byte.

Redis HLL ở dạng dense dùng khoảng 12 KiB cho cấu trúc chính; dạng sparse của tập nhỏ có thể dùng ít hơn. Tổng MEMORY USAGE còn có overhead, nên không coi “12 KiB” là kích thước tổng chính xác của mọi key HLL.

Thử các tập có số lượng và khoảng offset khác nhau trong ngân sách nhỏ đã định. Ghi nhận:

- Số user thật.
- Offset lớn nhất.
- Byte nội dung và MEMORY USAGE của Bitmap.
- MEMORY USAGE và ước lượng HLL.
- Chi phí của mapping nếu bài mở rộng có bảng mapping riêng.

Bộ nhớ phải được so theo cùng câu hỏi nghiệp vụ. Bitmap còn phục vụ membership và giao tập, HLL chủ yếu giữ cardinality gần đúng; chúng không cung cấp cùng lượng thông tin.

## 16. So HLL với nguồn sự thật lớn hơn

Tạo một tập hữu hạn, ví dụ các ID chuẩn hóa từ u-0 tới u-99999, rồi thêm sự kiện trùng có kiểm soát. Dùng HashSet Java hoặc nguồn exact tương ứng làm baseline trong bài thử.

Các bước:

1. Xác định exact distinct trước khi gửi.
2. Ghi cùng ID vào HLL; có thể chia batch hữu hạn.
3. Đọc PFCOUNT sau khi mọi thao tác đã có kết quả rõ ràng.
4. Tính relativeError.
5. Lặp với những tập phân bố/ID khác để quan sát, không chỉ dùng một tập duy nhất.

Nếu tạo Bitmap cho cùng tập, dùng một mapping injective đã biết. Đừng băm các ID xuống một miền nhỏ rồi dùng Bitmap đếm va chạm làm “ground truth”.

Giữ giới hạn số lệnh đang bay. Một bài đo cấu trúc dữ liệu không cần tạo hàng đợi future vô hạn hoặc làm đầy Redis dùng chung.

## 17. Những điều không suy ra từ kết quả

- Bitmap count đúng không chứng minh mapping vẫn đúng sau một lần cấp lại ID.
- HLL gần exact trên một tập không chứng minh mọi tập luôn trong cùng biên sai số.
- Hợp nhiều ngày không tự sửa ngày nguồn đã hết hạn hoặc bị mất.
- PFADD thành công không chứng minh một người cụ thể có thể được tra lại bằng HLL.
- Xóa một user ở Bitmap không tự xóa đóng góp của họ trong HLL đã ghi.
- Retry idempotent ở từng cấu trúc không tự tạo nguyên tử cho cả pipeline.
- Có replication không tự chứng minh mọi ghi hoạt động sống sót qua failover theo mọi cấu hình.

Nếu cần xóa/điều chỉnh một phần tử khỏi một HLL đã tổng hợp, thường phải dựng lại từ nguồn đủ thông tin hoặc đổi thiết kế. HLL không giữ danh sách user để gọi một phép remove chính xác.

## 18. Bảng nghiệm thu

| Tiêu chí | Bằng chứng |
|---|---|
| Mapping đúng | Một user một offset ổn định, có test va chạm/đổi mapping |
| Distinct theo ngày | Fixture Bitmap có count 3 và 2 |
| Không cộng DAU nhầm | Union Bitmap bằng 4, giao bằng 1 |
| HLL đúng vai trò | PFCOUNT được so với exact, không dùng làm membership |
| Merge có phạm vi | Key scratch mới hoặc được quản lý để không giữ nguồn ngoài cửa sổ |
| TTL đầy đủ | Nguồn và đích có hạn đúng; key mất không bị coi là ngày hoàn chỉnh |
| Bộ nhớ có số đo | So byte/overhead cùng offset và cardinality đã ghi |
| Java đúng tài nguyên | Pool dùng chung, lease ngắn, đọc lỗi từng lệnh |
| Retry có hợp đồng | Giữ ngày, ID, mapping và expiresAt qua attempt |
| Cluster có mô hình key | Các lệnh nhiều khóa thỏa điều kiện slot cần thiết |

Phần giải thích cuối bài cần trả lời: khi nào bạn chọn Bitmap, khi nào chọn HLL và thông tin nào phải giữ ở nguồn khác để có thể dựng lại báo cáo.

Bitmap phù hợp khi cần tính chính xác và có miền offset quản lý được; HyperLogLog phù hợp khi chỉ cần ước lượng distinct với bộ nhớ nhỏ. Khi cùng đo một tập sự kiện, kiểm chứng cả phép hợp, TTL và mapping, bạn sẽ thấy rõ sự đánh đổi giữa độ chính xác, thông tin lưu giữ và chi phí vận hành.