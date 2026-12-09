# Thiết kế bộ nhớ đệm phù hợp với phiên bản dữ liệu trên tệp

## 1. Vì sao cache phải gắn với phiên bản dữ liệu?

Bộ nhớ đệm giúp giảm số lần đọc tệp, giải mã record, kiểm tra checksum và dựng lại cấu trúc dữ liệu. Nhưng cache chỉ đúng khi giá trị được lưu trong cache tương ứng với đúng phiên bản dữ liệu mà yêu cầu đang đọc.

Giả sử một ứng dụng lưu hồ sơ vào segment trên đĩa. Cache lưu hồ sơ theo đường dẫn tệp và record ID. Sau khi compaction tạo segment mới, record ID vẫn giống cũ nhưng nội dung đã được chuyển đổi hoặc cập nhật. Nếu cache key không có generation/version, ứng dụng có thể trả lại object cũ dù tệp hiện hành đã đổi.

Các lỗi thường gặp:

- Dùng Path làm cache key duy nhất.
- Dùng record ID nhưng bỏ qua revision hoặc generation.
- Chỉ xóa cache trong process ghi, trong khi process khác vẫn giữ cache riêng.
- Dùng TTL để giả định dữ liệu cũ tự biến mất đúng lúc.
- Cập nhật cache trước khi dữ liệu đã commit bền vững.
- Tái sử dụng generation ID sau khi xóa tệp cũ.

Nguyên tắc cốt lõi: **cache key phải nhận diện phiên bản dữ liệu, không chỉ nhận diện vị trí của dữ liệu**.

## 2. Xác định hợp đồng nhất quán trước khi thiết kế cache

Trước khi chọn LRU, TTL hay cấu trúc map, hãy xác định ứng dụng cam kết loại dữ liệu nào được trả về:

| Hợp đồng đọc | Ý nghĩa | Cách chọn phiên bản |
| --- | --- | --- |
| Latest/strong read | Đọc phiên bản đã commit mới nhất tại thời điểm bắt đầu request | Resolve manifest/current generation trước khi tra cache |
| Snapshot read | Đọc nhất quán theo một snapshot đã chọn | Request mang generation ID cố định |
| Bounded staleness | Chấp nhận dữ liệu cũ tối đa một khoảng xác định | Refresh current generation theo chu kỳ có giới hạn |
| Eventual consistency | Các process có thể cập nhật cache chậm khác nhau | Dùng thông báo thay đổi và cơ chế reconcile |

TTL không tự tạo ra strong consistency. Nếu cache entry còn TTL 10 phút nhưng generation đã đổi, request yêu cầu latest vẫn có thể nhận dữ liệu cũ nếu không kiểm tra phiên bản hiện hành.

Một hệ thống có thể hỗ trợ nhiều hợp đồng: truy vấn báo cáo dùng snapshot read, API đọc trạng thái mới nhất dùng latest read, còn dashboard có thể chấp nhận bounded staleness.

## 3. Phiên bản dữ liệu trong kho tệp

Nên có một định danh phiên bản ổn định ở cấp store hoặc generation. Metadata của generation có thể gồm:

~~~json
{
  "storeId": "orders-main",
  "generationId": "gen-000042",
  "commitSequence": 918273,
  "schemaVersion": 4,
  "createdAt": "2026-12-09T04:30:00Z",
  "segments": [
    {
      "segmentId": 17,
      "file": "segment-000017.dat",
      "firstSequence": 900001,
      "lastSequence": 918273,
      "sizeBytes": 73400320,
      "sha256": "..."
    }
  ]
}
~~~

Trong ví dụ:

- storeId phân biệt kho dữ liệu.
- generationId nhận diện một ảnh chụp hoặc thế hệ tệp bất biến.
- commitSequence xác định ranh giới record đã commit.
- schemaVersion chọn decoder tương thích.
- segmentId và sequence range xác định phạm vi dữ liệu trong generation.
- digest giúp xác minh nội dung tệp khi nạp cache.

Generation ID phải không được tái sử dụng. Có thể dùng số tăng đơn điệu, UUID hoặc ID duy nhất do store cấp. Nếu một tên generation cũ được tái dùng cho byte mới, cache entry cũ có thể bị hiểu nhầm là dữ liệu mới.

## 4. Cache key cần chứa những thành phần nào?

Một cache key cho record có thể gồm:

| Thành phần | Vai trò |
| --- | --- |
| storeId | Tránh đụng key giữa các kho |
| generationId | Phân biệt thế hệ dữ liệu |
| segmentId | Xác định phân đoạn |
| recordSequence hoặc recordId | Xác định record |
| schemaVersion | Chọn cách giải mã byte |
| decoderVersion | Phân biệt phiên bản logic giải mã nếu cần |
| projection/locale/policy | Phân biệt kết quả dẫn xuất phụ thuộc cách trình bày hoặc policy |

Nếu cache lưu raw bytes bất biến, schemaVersion có thể chưa cần nằm trong key của raw-byte cache, nhưng phải có trong key của decoded-object cache. Nếu cache lưu kết quả đã chuẩn hóa theo policy, policy version cũng phải nằm trong key.

Ví dụ:

~~~text
orders-main
+ gen-000042
+ segment-000017
+ sequence-918273
+ schema-v4
+ decoder-v2
~~~

Không đưa mọi trường vào key một cách máy móc. Chỉ cần chứa mọi yếu tố có thể làm thay đổi kết quả được cache. Nhưng không được bỏ yếu tố có ý nghĩa.

## 5. Vì sao Path hoặc tên tệp không đủ làm cache key?

Path xác định tên trong namespace filesystem, không xác định nội dung bất biến.

Một đường dẫn như data/current.dat có thể trỏ tới:

- Nội dung cũ trước atomic replace.
- Generation mới sau khi manifest/pointer được thay.
- Một tệp khác được tạo lại sau khi tệp cũ bị xóa.
- Cùng tên nhưng schema hoặc cách diễn giải đã đổi.

Ngay cả các thuộc tính file metadata cũng không đủ để làm version token mạnh:

- lastModifiedTime có thể có độ phân giải thấp hoặc thay đổi không phản ánh mọi nội dung.
- size không đổi khi byte bên trong bị sửa.
- fileKey phụ thuộc provider, có thể không tồn tại và không phải ID toàn cục vĩnh viễn.
- inode hoặc file identity có thể được tái sử dụng sau delete.

Có thể dùng size, mtime và fileKey làm tín hiệu phát hiện thay đổi best-effort, nhưng correctness nên dựa trên generation ID hoặc revision được giao thức commit quản lý.

## 6. Ưu tiên generation bất biến

Thiết kế dễ cache nhất là dữ liệu sau khi publish không bị sửa tại chỗ.

~~~text
generation-41/
  manifest.json
  segment-0001.dat
  segment-0002.dat

generation-42/
  manifest.json
  segment-0001.dat
  segment-0002.dat

CURRENT -> generation-42
~~~

Writer tạo generation mới trong thư mục riêng, ghi đủ các segment, force, xác minh checksum và sau cùng cập nhật CURRENT/manifest. Sau khi generation đã publish, nội dung segment không đổi.

Lợi ích:

- Cache key có generation ID nên không cần xóa đồng loạt mỗi lần publish.
- Reader đã pin generation cũ vẫn đọc nhất quán.
- Reader mới resolve generation mới và dùng key khác.
- Có thể giữ generation cũ cho rollback và reader đang hoạt động.
- Không xảy ra tình huống cache cùng key nhưng nội dung tệp bị sửa tại chỗ.

Generation bất biến giúp đơn giản hóa cache invalidation và snapshot consistency.

## 7. Công bố generation bằng manifest

Một quy trình publish có thể là:

1. Cấp generation ID mới.
2. Tạo thư mục/tệp generation mới.
3. Ghi segment và metadata.
4. Force từng tệp theo durability policy.
5. Xác minh checksum, sequence và schema.
6. Ghi manifest tạm chứa generation ID và commit sequence.
7. Force manifest tạm.
8. Atomic move manifest thành CURRENT hoặc thay pointer.
9. Đồng bộ thư mục theo yêu cầu durability và khả năng nền tảng.
10. Chỉ sau mốc commit mới ACK writer.

Manifest phải trỏ tới generation đã hoàn chỉnh. Nếu crash trước bước publish, generation mới là orphan và manifest cũ vẫn quyết định dữ liệu hiện hành. Nếu crash sau publish nhưng trước ACK, commit có thể đã thành công; request retry cần idempotency key.

Atomic move giúp reader tránh thấy một manifest bị ghi dở khi provider hỗ trợ. Nó không tự force nội dung generation hoặc metadata thư mục.

## 8. Quy trình đọc latest có cache

Một latest read nên thực hiện theo thứ tự:

~~~text
Nhận request cần dữ liệu mới nhất
          |
          v
Đọc/resolve manifest hiện hành
          |
          v
Lấy generationId + commitSequence
          |
          v
Tạo cache key có generation
          |
          v
Tra cache
    /           \
   hit          miss
   |              |
   v              v
Trả object     Đọc segment
đúng generation  |
                  v
              Xác minh length/checksum
                  |
                  v
              Decode theo schema version
                  |
                  v
              Đưa vào cache dưới key đó
                  |
                  v
              Trả object
~~~

Điểm quan trọng là resolve generation trước khi tra cache. Nếu tra cache theo key chỉ chứa record ID rồi mới kiểm tra manifest, cache có thể trả dữ liệu cũ ngay từ đầu.

Nếu manifest được cache trong process, hợp đồng đọc phải quy định rõ khoảng refresh tối đa. Với strong latest read, cần một cách quan sát commit mới nhất đủ tin cậy trước khi chọn key.

## 9. Snapshot reader cần pin generation

Một báo cáo dài có thể đọc hàng nghìn record. Nếu mỗi lần đọc lại resolve CURRENT, báo cáo có thể trộn record từ generation 41 và 42.

Thay vào đó, lúc bắt đầu báo cáo:

1. Resolve manifest một lần.
2. Ghi nhận generation ID và commit sequence.
3. Pin generation đó trong suốt request.
4. Tạo mọi cache key theo generation đã pin.
5. Nhả pin sau khi request hoàn tất.

Cache key của snapshot reader luôn dùng generation đã chọn, kể cả CURRENT đã chuyển sang generation mới trong lúc báo cáo chạy.

Cần có retention protocol để generation đã pin không bị xóa. Reference count trong một process không đủ nếu có nhiều process; cần lease, lock hoặc cơ chế epoch/grace period được chia sẻ.

## 10. Invalidation và versioned key giải quyết hai việc khác nhau

Invalidation xóa entry cũ để giải phóng bộ nhớ hoặc giảm khả năng vô tình sử dụng. Versioned key bảo đảm phiên bản mới không trùng key cũ.

Ví dụ:

~~~text
Cache:
  (gen-41, order-100) -> value A
  (gen-42, order-100) -> value B
~~~

Khi generation đổi từ 41 sang 42:

- Latest read dùng key gen-42 và không thể nhận value A.
- Snapshot reader đã pin gen-41 vẫn có thể dùng value A.
- Entry gen-41 có thể được evict sau khi hết reader và rollback window.

Vì vậy, correctness không nên phụ thuộc vào việc xóa entry cũ thành công đúng thời điểm. Invalidation chủ yếu quản lý tài nguyên và giảm stale state; generation trong key tạo ranh giới dữ liệu.

## 11. Cache invalidation trong một process

Nếu chỉ có một process ghi dữ liệu, sau commit có thể cập nhật active generation trong bộ nhớ:

- Writer ghi và force dữ liệu mới.
- Publish manifest/generation mới.
- Cập nhật biến activeGeneration.
- Các latest read tiếp theo dùng generation mới.
- Cache entry cũ được giữ hoặc evict theo retention.

Không cập nhật activeGeneration trước khi commit. Nếu cache hiển thị generation chưa bền vững rồi process crash, caller có thể đã đọc dữ liệu sẽ biến mất sau restart.

Nếu cache chứa giá trị đã commit, chỉ đưa giá trị vào sau khi commit point đã được xác nhận. Dữ liệu speculative nên nằm trong transaction context riêng, không dùng chung namespace với cache committed.

## 12. Cache invalidation giữa nhiều process

Mỗi process có heap và cache riêng. Khi process A publish generation mới, process B không tự biết ngay nếu không có giao thức thông báo hoặc kiểm tra metadata.

Các lựa chọn:

- Mỗi latest read đọc manifest nhỏ từ filesystem.
- Poll manifest theo chu kỳ và chấp nhận bounded staleness.
- Gửi thông báo qua IPC/message bus, sau đó process nhận thông báo đọc lại manifest.
- Dùng WatchService như tín hiệu gợi ý để refresh manifest.
- Dùng một commit index hoặc metadata store có consistency phù hợp.

WatchService không nên là nguồn sự thật duy nhất: event có thể bị gộp, trễ, overflow hoặc bỏ lỡ khi process không chạy. Khi nhận event, process nên đọc lại manifest và xác minh generation.

Với strong latest read, process phải có cách xác nhận generation hiện hành ở thời điểm đọc. Với bounded staleness, ghi rõ refresh interval và độ trễ tối đa mà sản phẩm chấp nhận.

## 13. Không dùng TTL thay cho phiên bản

TTL có ích để giới hạn thời gian giữ object và dọn cache không còn truy cập. Nhưng TTL không đảm bảo dữ liệu mới được nhìn thấy đúng lúc.

Ví dụ TTL là 60 giây:

- Writer commit generation mới ngay sau khi cache entry cũ được tạo.
- Process reader không nhận event invalidation.
- Trong 60 giây còn lại, entry cũ vẫn có thể được trả về.

Nếu hợp đồng cho phép stale tối đa 60 giây, hành vi đó có thể chấp nhận. Nếu yêu cầu latest, phải kiểm tra generation trước khi tra cache.

Nên dùng TTL cho lifecycle và bounded-staleness policy, không dùng làm bằng chứng rằng nội dung cache vẫn đúng.

## 14. Negative cache cũng phải có version

Negative cache lưu kết quả "không tìm thấy" để tránh lặp lại thao tác đọc tệp. Nhưng một record có thể được tạo trong generation mới.

Ví dụ:

- Generation 41 không có order-100.
- Cache lưu NOT_FOUND cho order-100.
- Writer publish generation 42 có order-100.
- Nếu negative key không chứa generation, reader vẫn nhận NOT_FOUND.

Negative cache nên dùng cùng version token với positive cache. Có thể đặt TTL ngắn hơn vì dữ liệu mới có thể xuất hiện thường xuyên. Lỗi I/O hoặc checksum mismatch không nên bị biến thành NOT_FOUND và cache như một kết quả hợp lệ.

## 15. Tránh cache stampede khi nhiều request cùng miss

Khi một generation mới được publish, nhiều request có thể cùng miss một key và cùng đọc/giải mã một record lớn. Đây là cache stampede.

Có thể dùng single-flight: chỉ một loader thực hiện I/O cho một cache key; các request còn lại chờ cùng kết quả.

~~~text
Request A ----\
Request B -----+----> Cache miss cùng key
Request C ----/             |
                             v
                      Một loader duy nhất
                             |
                             v
                     Read + verify + decode
                             |
                 +-----------+-----------+
                 |           |           |
               A nhận      B nhận      C nhận
                 cùng một kết quả đã xác minh
~~~

Cần giới hạn số tác vụ nạp đồng thời và thời gian chờ. Nếu loader lỗi, không giữ future lỗi vĩnh viễn như cache value; xóa trạng thái in-flight để lần sau có thể retry theo policy.

Không dùng một khóa toàn cục cho mọi key vì nó biến cache thành điểm nghẽn. Single-flight nên được điều phối theo từng key.

## 16. Ví dụ CacheKey bất biến trong Java

Ví dụ sau dùng class tương thích Java 11, khóa theo store, generation, segment, sequence và phiên bản decoder:

~~~java
import java.util.Objects;

final class FileCacheKey {
    private final String storeId;
    private final String generationId;
    private final long segmentId;
    private final long sequence;
    private final int schemaVersion;
    private final int decoderVersion;

    FileCacheKey(
            String storeId,
            String generationId,
            long segmentId,
            long sequence,
            int schemaVersion,
            int decoderVersion) {

        this.storeId = Objects.requireNonNull(storeId);
        this.generationId = Objects.requireNonNull(generationId);

        if (segmentId < 0 || sequence < 0
                || schemaVersion <= 0 || decoderVersion <= 0) {
            throw new IllegalArgumentException("Cache key không hợp lệ");
        }

        this.segmentId = segmentId;
        this.sequence = sequence;
        this.schemaVersion = schemaVersion;
        this.decoderVersion = decoderVersion;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof FileCacheKey)) return false;

        FileCacheKey that = (FileCacheKey) other;
        return segmentId == that.segmentId
                && sequence == that.sequence
                && schemaVersion == that.schemaVersion
                && decoderVersion == that.decoderVersion
                && storeId.equals(that.storeId)
                && generationId.equals(that.generationId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(
                storeId,
                generationId,
                segmentId,
                sequence,
                schemaVersion,
                decoderVersion);
    }
}
~~~

Key không chứa Path vì generation và segment ID đã xác định nội dung bất biến. Nếu cùng record có thể được decode theo locale, projection hoặc policy khác nhau, thêm các version đó vào key của decoded-value cache.

## 17. Nạp cache sau khi xác minh tệp

Không đưa byte vừa đọc vào cache trước khi kiểm tra framing và checksum.

Một loader nên:

1. Dùng generation đã pin để tìm segment.
2. Mở đúng tệp thuộc generation.
3. Kiểm tra segment ID và sequence range.
4. Đọc đủ record theo offset/length.
5. Kiểm tra length, version và checksum.
6. Decode thành object bất biến.
7. Chỉ sau đó mới publish object vào cache.

Nếu checksum sai, trả lỗi corruption và ghi metric. Không cache một object được decode từ dữ liệu chưa xác minh. Không chuyển lỗi I/O thành một giá trị mặc định vì điều đó che giấu tình trạng lưu trữ.

Với file mapping, buffer đã map cũng phải gắn với generation. Khi CURRENT đổi, mapping cũ vẫn đại diện generation cũ; không gán lại mapping đó cho key generation mới chỉ vì đường dẫn hiển thị giống nhau.

## 18. Chống thay đổi dữ liệu trong object đã cache

Cache object mutable có thể làm một caller thay đổi dữ liệu mà caller khác nhìn thấy. Điều này tạo ra một lớp lỗi giống stale cache dù tệp không hề thay đổi.

Ưu tiên:

- Immutable DTO hoặc value object.
- Defensive copy cho byte array khi đưa vào và trả ra.
- Immutable collection.
- Không chia sẻ ByteBuffer có position/limit đang thay đổi giữa các thread.
- Nếu cache ByteBuffer, tạo read-only duplicate hoặc slice riêng cho từng reader.

Ví dụ:

~~~java
final class CachedBytes {
    private final byte[] bytes;

    CachedBytes(byte[] source) {
        this.bytes = source.clone();
    }

    byte[] copyForCaller() {
        return bytes.clone();
    }
}
~~~

Không trả trực tiếp mảng nội bộ của cache. Nếu object cần mutable behavior, cache immutable representation rồi tạo object làm việc riêng cho mỗi caller.

## 19. Chọn tầng cache phù hợp

Một ứng dụng lưu trữ tệp có thể có nhiều tầng:

| Tầng | Nội dung phù hợp | Lợi ích |
| --- | --- | --- |
| OS page cache | Trang byte của tệp | Giảm đọc thiết bị khi truy cập lại |
| Raw block cache | Byte record/segment đã xác minh | Giảm I/O và thao tác đọc lặp |
| Decoded object cache | DTO hoặc record đã parse | Giảm decode và allocation |
| Index cache | Offset, key range, bloom filter | Giảm scan và tìm kiếm |
| Query/result cache | Kết quả truy vấn có version | Giảm tính toán lặp |

Không phải workload nào cũng cần mọi tầng. Nếu OS page cache đã giữ dữ liệu nóng, một raw-byte cache lớn có thể nhân đôi bộ nhớ mà lợi ích thấp. Nếu chi phí decode JSON hoặc protobuf cao, decoded-object cache có thể hữu ích hơn.

Đo hit rate, latency và memory cost theo từng tầng trước khi tăng cache.

## 20. Giới hạn dung lượng và chính sách eviction

Cache không được tăng vô hạn theo số generation hoặc record. Cần giới hạn theo byte hoặc trọng số, không chỉ số lượng entry.

Một entry có thể nặng khác nhau:

- Record 200 byte.
- Object đã decode 20 KiB.
- Index block 2 MiB.

Chính sách thường dùng:

- LRU: giữ entry được truy cập gần đây.
- LFU/TinyLFU: ưu tiên entry có tần suất truy cập cao.
- Segmented cache: tách hot/cold hoặc theo loại dữ liệu.
- Weighted eviction: tính theo ước lượng heap size/byte size.

Khi generation cũ hết reader và rollback window, có thể evict toàn bộ entry thuộc generation đó. Không xóa file nguồn chỉ vì cache entry đã bị evict; retention phải theo snapshot, log và reader pin.

## 21. Cache metadata và cache nội dung có freshness khác nhau

Manifest nhỏ có thể được đọc thường xuyên để xác định current generation. Nội dung record có thể được cache lâu vì generation bất biến.

Tách hai lớp:

- **Current pointer cache:** lưu generation hiện hành, cần refresh theo consistency contract.
- **Generation content cache:** lưu record/index theo generation ID, có thể giữ lâu cho đến eviction hoặc retention.

Nếu gộp hai lớp, TTL của toàn bộ record cache thường bị đặt quá ngắn để xử lý manifest freshness, làm mất lợi ích cache. Nếu đặt TTL dài, latest read có thể dùng generation cũ.

Đọc manifest mới rồi tra nội dung theo generation mới giúp vừa giữ record cache cũ cho snapshot reader vừa đảm bảo latest read dùng đúng key.

## 22. Khi dữ liệu bị cập nhật tại chỗ

Không phải kho tệp nào cũng dùng generation bất biến. Nếu một record bị sửa tại chỗ, cache cần revision ở cấp record hoặc page.

Tuy nhiên, chỉ tăng revision trong bộ nhớ là chưa đủ. Data bytes và revision phải được công bố theo một giao thức commit:

- Ghi record mới vào WAL hoặc slot khác.
- Force dữ liệu theo durability policy.
- Publish revision/commit metadata.
- Chỉ sau đó cập nhật cache committed.
- Reader lấy revision đã commit trước khi tạo cache key.

Nếu revision được tăng trước khi data bytes hoàn tất, cache có thể nạp dữ liệu cũ dưới revision mới. Nếu data bị thay trước revision, reader có thể trả dữ liệu mới dưới key cũ. Dùng WAL, dual-slot hoặc copy-on-write để tạo ranh giới rõ.

Nếu không thể bảo đảm revision và data nhất quán, không cache dữ liệu mutable theo key lâu sống; đọc dưới lock và xác minh version/checksum mỗi lần.

## 23. Xử lý cache khi compaction, snapshot và retention

Các thao tác nền tác động trực tiếp tới cache:

**Snapshot:** tạo generation mới với trạng thái tại commit sequence S. Latest read sau publish dùng generation mới; snapshot reader cũ vẫn dùng generation trước.

**Compaction:** record có thể được chuyển sang segment khác, offset mới hoặc encoding mới. Cache key theo generation/segment/sequence ngăn offset cũ bị hiểu là record mới.

**Retention:** xóa segment hoặc generation hết hạn. Trước khi xóa, bảo đảm không còn reader pin, backup hoặc cache consumer cần dữ liệu nguồn.

**Restore:** generation có thể quay về snapshot cũ. Không tái sử dụng generation ID đã từng dùng cho nội dung khác; tạo ID mới hoặc restore vào generation mới để tránh cache key collision.

Sau restore, cache process phải resolve manifest mới và không tin active generation còn lưu trong heap từ trước sự cố.

## 24. Cache consistency và thứ tự commit

Một write có cache nên tuân thủ thứ tự:

~~~text
Serialize record
      |
      v
Append vào log / ghi generation mới
      |
      v
Force dữ liệu
      |
      v
Publish manifest hoặc commit sequence
      |
      v
Cập nhật active generation/revision
      |
      v
Đưa value đã xác minh vào cache
      |
      v
ACK caller
~~~

Nếu hệ thống cập nhật cache trước khi manifest commit, reader có thể nhìn thấy giá trị chưa durable. Nếu ACK trước khi cache/manifest được cập nhật, read-your-writes có thể thất bại tùy hợp đồng API.

Có thể cho phép cache miss sau write và đọc lại từ tệp; điều đó đơn giản hơn việc cache speculative data. Điều quan trọng là mọi cache entry committed phải gắn với commit token đã xác minh.

## 25. Metrics để biết cache có đúng và có ích

Nên theo dõi cả hiệu năng lẫn freshness:

| Metric | Ý nghĩa |
| --- | --- |
| cache_hits_total | Số lần hit |
| cache_misses_total | Số lần miss |
| cache_hit_ratio | Tỷ lệ hit |
| cache_bytes | Tổng byte đang giữ |
| cache_evictions_total | Số entry bị evict |
| cache_load_duration | Thời gian đọc và decode |
| cache_load_failures_total | Lỗi khi nạp |
| cache_inflight_loads | Số loader đang chạy |
| cache_singleflight_waiters | Request đang chờ cùng key |
| active_generation | Generation process đang dùng |
| manifest_refresh_age | Độ cũ của manifest đã quan sát |
| generation_change_lag | Độ trễ nhận biết generation mới |
| stale_version_rejections_total | Số lần phát hiện key/version cũ |
| checksum_failures_total | Số lỗi xác minh nội dung |

Hit ratio cao không đủ để kết luận cache đúng. Một cache luôn trả generation cũ có thể có hit ratio gần 100%. Cần theo dõi manifest age, generation lag và stale-version rejection.

Không ghi toàn bộ cache key chứa dữ liệu nhạy cảm vào log. Dùng store ID, generation ID và loại record đã được kiểm soát.

## 26. Kiểm thử cache theo phiên bản dữ liệu

| Tình huống | Điều cần xác minh |
| --- | --- |
| Đọc cùng record cùng generation | Lần sau có thể hit cache |
| Publish generation mới | Latest read dùng key mới |
| Snapshot reader giữ generation cũ | Vẫn đọc đúng snapshot đã pin |
| Hai process cùng chạy | Process còn lại nhận biết manifest mới theo SLA |
| WatchService mất event | Poll/reconcile vẫn phát hiện generation |
| Tệp bị thay nhưng Path giữ nguyên | Version token ngăn cache collision |
| Cùng sequence nhưng schema mới | Decoder/schema version tạo key phù hợp |
| Negative cache rồi record được tạo | Generation mới không nhận NOT_FOUND cũ |
| Nhiều request cùng miss | Chỉ một loader đọc dữ liệu |
| Loader gặp checksum mismatch | Không cache dữ liệu hỏng |
| Loader lỗi I/O | Future lỗi được dọn và retry theo policy |
| Caller sửa byte array | Cache value không bị thay đổi |
| Compaction đổi offset | Key generation/segment không trả record sai |
| Retention xóa generation | Reader pin được tôn trọng |
| Restore snapshot cũ | Generation ID mới tránh dùng cache cũ |
| Crash trước commit | Cache không giữ speculative value như committed |
| Crash sau commit, trước ACK | Retry idempotent và cache resolve đúng generation |

Nên kiểm thử bằng hai process riêng, không chỉ hai thread trong cùng JVM. Thử atomic replace trên filesystem mục tiêu và kiểm tra reader đang giữ mapping/channel cũ.

## 27. Quy trình triển khai cache gắn với generation

Một quy trình thực tế:

1. Xác định hợp đồng latest, snapshot hoặc bounded staleness.
2. Chọn generation ID và commit sequence làm version token.
3. Đưa store ID, generation, segment/record ID và decoder version vào cache key.
4. Tổ chức dữ liệu đã publish theo generation bất biến nếu có thể.
5. Ghi và force generation mới trước khi publish manifest.
6. Latest reader resolve manifest trước khi tra record cache.
7. Snapshot reader pin generation cho toàn bộ request.
8. Chỉ cache record sau khi xác minh checksum và decode thành công.
9. Dùng single-flight để hợp nhất các lần nạp trùng key.
10. Giới hạn cache theo byte và chính sách eviction.
11. Đồng bộ generation giữa process bằng manifest refresh và thông báo thay đổi.
12. Giữ generation cũ đến khi reader/backup/rollback không còn phụ thuộc.
13. Đo hit ratio cùng generation lag và freshness.
14. Kiểm thử crash, restore, compaction và invalidation liên tiến trình.

## 28. Checklist trước khi đưa cache vào production

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Cache key có generation/revision không? | Cùng vị trí nhưng khác version tạo key khác |
| Có store ID không? | Không đụng key giữa các kho |
| Có schema/decoder version không? | Không tái dùng object giải mã theo schema cũ |
| Latest read resolve version lúc nào? | Trước khi tra cache |
| Snapshot reader có pin generation không? | Không trộn nhiều generation |
| Generation đã publish có bất biến không? | Cache entry không đổi nội dung sau publish |
| Cache được cập nhật trước hay sau commit? | Sau commit được xác minh |
| Invalidation liên process có cơ chế không? | Manifest refresh/notification có SLA |
| WatchService có phải nguồn sự thật duy nhất không? | Có reconcile dự phòng |
| TTL đang làm nhiệm vụ gì? | Eviction hoặc bounded staleness được định nghĩa |
| Negative cache có version không? | Không giữ NOT_FOUND qua generation mới |
| Có chống stampede không? | Single-flight theo key |
| Cache có giới hạn byte không? | Có eviction và budget |
| Value có immutable không? | Caller không sửa nội dung chia sẻ |
| Retention có tôn trọng reader pin không? | Không xóa generation đang được dùng |
| Đã test hai process và crash chưa? | Có kiểm thử consistency thực tế |

Cache phù hợp với dữ liệu tệp phải nhận diện đúng phiên bản mà nó lưu. Generation ID, commit sequence và schema/decoder version tạo nên cache key có ý nghĩa; manifest xác định generation hiện hành; snapshot reader pin generation riêng; invalidation và TTL quản lý tài nguyên cùng độ trễ quan sát. Khi dữ liệu mới chỉ được đưa vào cache sau commit và xác minh, hệ thống có thể tăng tốc đọc mà không đánh đổi tính nhất quán của dữ liệu bền vững.
