# Xác định phiên bản dữ liệu tham chiếu dùng cho một lần xử lý

> **Chương:** Ghép và làm giàu  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **dữ liệu tham chiếu (reference/dimension data)** là gì, tại sao phiên bản của nó ảnh hưởng trực tiếp tới kết quả join và enrichment dù bản ghi nghiệp vụ không đổi.
2. Phân biệt **snapshot cố định cho một lần chạy**, **lookup trạng thái mới nhất** và **temporal/as-of join** theo thời điểm sự kiện; chọn cách phù hợp với hợp đồng nghiệp vụ.
3. Phân biệt **snapshot ID**, **schema version**, **business revision**, **thời gian hiệu lực** và **thời gian hệ thống ghi nhận thay đổi**.
4. Thiết kế một **run manifest** ghi rõ tập dữ liệu nguồn, phiên bản tham chiếu, hợp đồng, khóa join, chính sách unmatched, thời điểm chốt và định danh đầu ra để chạy lại nhất quán.
5. Viết ví dụ Java 17 với `Map`, `record`, `Collectors.toMap` và Stream API để làm giàu dữ liệu từ **một snapshot đã khóa**, phát hiện khóa trùng và đối soát.
6. Giải thích vấn đề version drift, cập nhật chậm, dữ liệu lịch sử, CDC, cache, checkpoint, phân vùng và backpressure trong batch, micro-batch hoặc streaming phân tán.
7. Kiểm thử khả năng tái lập, tính đúng theo thời gian, cardinality, dữ liệu không ghép được và trường hợp phiên bản tham chiếu bị thay đổi giữa chừng.

## 2. Bài toán: cùng một đơn hàng, hai lần chạy ra hai kết quả

Giả sử pipeline làm giàu các đơn hàng bằng **phân khúc khách hàng** để tổng hợp giá trị đơn theo phân khúc. Dữ liệu đơn hàng hợp lệ:

| orderId | customerId | occurredAt (UTC) | amountVnd |
| --- | --- | --- | ---: |
| O100 | A01 | 2026-11-10T10:00:00Z | 100000 |
| O101 | A02 | 2026-11-20T10:05:00Z | 50000 |
| O102 | A99 | 2026-11-20T10:10:00Z | 25000 |

Tổng giá trị đơn của tập nguồn: **175000 VND**, gồm **3 đơn**. Đây là *giá trị đơn đặt*, không mặc nhiên là tiền đã thu hoặc doanh thu kế toán.

Dữ liệu tham chiếu `customer_segments` có hai snapshot hợp lệ:

**Snapshot `seg-v1`:**

| customerId | segment |
| --- | --- |
| A01 | REGULAR |
| A02 | STANDARD |

**Snapshot `seg-v2`:**

| customerId | segment |
| --- | --- |
| A01 | VIP |
| A02 | STANDARD |
| A03 | VIP |

Phân khúc của A01 đã thay đổi giữa hai snapshot. Khi làm giàu **cùng ba đơn hàng** bằng `LEFT JOIN`, ta có:

| orderId | segment nếu dùng seg-v1 | segment nếu dùng seg-v2 |
| --- | --- | --- |
| O100 | REGULAR | VIP |
| O101 | STANDARD | STANDARD |
| O102 | null (unmatched) | null (unmatched) |

Dù **số đơn (3)** và **tổng giá trị (175000 VND)** không đổi, kết quả phân tích **theo phân khúc** thay đổi:

- Với `seg-v1`, nhóm REGULAR có 100000 VND, STANDARD có 50000 VND, chưa xác định có 25000 VND.
- Với `seg-v2`, nhóm VIP có 100000 VND, STANDARD có 50000 VND, chưa xác định có 25000 VND.

Một báo cáo ngày 20/11 có thể thay số liệu khi chạy lại vào ngày 29/11 chỉ vì bảng tham chiếu đã được cập nhật. Nếu nghiệp vụ yêu cầu **tái lập báo cáo đã công bố**, đó là lỗi thiết kế. Nếu nghiệp vụ chủ đích yêu cầu **phân tích lịch sử theo phân khúc hiện tại**, sự thay đổi có thể là **đúng**; nó phải được ghi rõ là báo cáo tính lại theo dữ liệu tham chiếu mới.

**Câu hỏi trọng tâm không phải “phiên bản nào mới nhất?”, mà là “phiên bản nào đáp ứng ý nghĩa của lần xử lý này?”**

## 3. Dữ liệu tham chiếu và những khái niệm phiên bản

### 3.1. Dữ liệu tham chiếu làm gì?

Dữ liệu tham chiếu cung cấp thuộc tính hoặc quy tắc dùng để hiểu và làm giàu bản ghi nghiệp vụ:

| Dữ liệu nghiệp vụ | Dữ liệu tham chiếu | Kết quả enrichment |
| --- | --- | --- |
| Đơn hàng có `customerId` | Khách hàng → phân khúc | Gắn `customerSegment` |
| Giao dịch có `productId` | Sản phẩm → danh mục | Gắn `categoryId` |
| Khoản tiền có `currency` | Bảng tỷ giá có ngày hiệu lực | Quy đổi sang đồng tiền báo cáo |
| Đơn hàng có `shippingCode` | Mã vận chuyển → nhà cung cấp | Gắn tên hãng vận chuyển |
| Sự kiện có `countryCode` | Mã quốc gia → vùng địa lý | Gắn khu vực |
| Giao dịch có `riskRuleId` | Bộ quy tắc rủi ro theo phiên bản | Gắn cấu hình đánh giá hợp lệ |

Bảng tham chiếu có thể được lưu ở database, file snapshot, bảng dimension, state store, cache, API hoặc topic CDC. **Nơi lưu** và **phiên bản được phép sử dụng** là hai khía cạnh khác nhau.

### 3.2. Năm khái niệm không nên gộp làm một

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Reference snapshot ID** | Định danh tập dữ liệu tham chiếu đã chốt | `seg-v2` |
| **Schema/contract version** | Cách hiểu tên trường, kiểu, nullability và ngữ nghĩa | `customer_segments.schema=2` |
| **Business revision** | Phiên bản cập nhật của một thực thể/khóa | `A01.revision=7` |
| **Valid time** | Khoảng thời gian giá trị **có hiệu lực trong nghiệp vụ** | A01 là VIP từ 15/11 |
| **System/recorded time** | Khoảng thời gian hệ thống **biết hoặc lưu** thông tin đó | Hệ thống nhận bản sửa lúc 18/11 |

Hai snapshot có thể cùng schema version nhưng khác dữ liệu; một snapshot có thể chứa nhiều business revision; bản sửa đến muộn có thể làm thay đổi cách nhìn về **quá khứ**. Do đó chỉ ghi `schemaVersion=2` **không đủ** để tái dựng snapshot tham chiếu đã dùng.

### 3.3. “Latest” là một khái niệm không ổn định

Các biểu thức như “lấy dữ liệu khách hàng mới nhất” có thể mang nhiều nghĩa:

- Bản ghi có `updatedAt` lớn nhất cho mỗi khách.
- Snapshot mới nhất **đã được kiểm tra và công bố**.
- Trạng thái database tại lúc job bắt đầu.
- Trạng thái database **ở mỗi lần lookup**, có thể thay đổi giữa các bản ghi.
- Bản ghi có hiệu lực tại **event time** của đơn hàng.
- Kiến thức lịch sử mà tổ chức **đã biết tại thời điểm công bố báo cáo**.

Chúng không tương đương. Để chạy lại có kết quả xác định, phải thay chữ **latest** bằng **một chính sách có thể kiểm chứng** và ghi lại version/cutoff cụ thể.

## 4. Ba chiến lược chọn phiên bản tham chiếu

### 4.1. Chiến lược A: snapshot cố định cho toàn bộ một lần chạy

Một batch xử lý ngày 29/11 có thể pin `customer_segments=seg-v2` trước khi đọc bản ghi đầu tiên. Mọi đơn hàng của batch này tra cùng snapshot đó, kể cả khi publisher vừa xuất `seg-v3` trong lúc job đang chạy.

~~~mermaid
flowchart LR
    M["Run manifest\nreferenceSnapshotId=seg-v2"] --> P["Load / verify seg-v2"]
    S["Orders snapshot"] --> J["Join theo customerId"]
    P --> J
    J --> A["Group-by theo segment"]
    A --> O["Output gắn runId + seg-v2"]
    N["seg-v3 công bố giữa chừng"] -. "Không tự thay snapshot của run" .-> P
~~~

**Phù hợp khi:**

- Muốn tất cả dữ liệu của một lần chạy được đánh giá theo **cùng một ảnh chụp** tham chiếu.
- Cần đối soát và phát lại kết quả đã xuất bằng **đúng input + rules + snapshot**.
- Cần đánh giá “toàn bộ lịch sử theo phân khúc của snapshot X”, chứ **không** nhất thiết theo phân khúc tại lúc đơn phát sinh.

**Lợi ích:** ổn định, dễ audit, ít nguy cơ drift giữa các partition. **Giới hạn:** giá trị của một đơn quá khứ có thể được gắn với phân khúc hiện tại, vì snapshot được pin theo **lần chạy**, không theo **thời điểm nghiệp vụ của đơn**.

Một snapshot nên **bất biến**: `seg-v2` phải luôn trỏ tới cùng tập nội dung. Nếu tên snapshot được tái sử dụng để ghi đè dữ liệu, pin mỗi ID là chưa đủ; cần quản lý immutable storage và fingerprint/digest để phát hiện thay đổi.

### 4.2. Chiến lược B: as-of/temporal join theo thời gian sự kiện

Nếu hợp đồng yêu cầu “phân khúc khách hàng **tại thời điểm đặt đơn**”, mỗi đơn phải lấy **bản ghi tham chiếu có hiệu lực ở `order.occurredAt`**.

Ví dụ lịch sử của A01:

| customerId | segment | validFrom (UTC) | validTo (UTC) |
| --- | --- | --- | --- |
| A01 | REGULAR | 2026-01-01T00:00:00Z | 2026-11-15T00:00:00Z |
| A01 | VIP | 2026-11-15T00:00:00Z | null — chưa có điểm kết thúc |

Quy tắc nửa mở:

\[
validFrom \le eventTime < validTo,
\]

với `validTo=null` nghĩa là chưa có giới hạn trên trong ví dụ.

- O100 xảy ra **10/11**, nên gắn **REGULAR**.
- Một đơn của A01 xảy ra **20/11** sẽ gắn **VIP**.
- Không được lấy `seg-v2` (VIP) và tự cho rằng nó cũng mô tả A01 vào **10/11**.

**Phù hợp khi:** báo cáo giao dịch theo trạng thái tại thời điểm xảy ra, áp dụng giá/quy tắc/tỷ giá có thời gian hiệu lực, hoặc tái dựng quan hệ lịch sử.

**Điều kiện:** dữ liệu lịch sử phải có khoảng hiệu lực và quy tắc xung đột. Nếu có hai dòng cùng khách cùng có hiệu lực tại một event time, join có thể nhân hàng hoặc cho hai kết luận khác nhau; không được âm thầm chọn một dòng bất kỳ.

### 4.3. Chiến lược C: lookup trạng thái hiện tại tại thời điểm xử lý

Một hệ thống phục vụ giao diện trực tuyến có thể đọc **segment mới nhất tại lúc tra**. O100 được xử lý lúc 10:00 có thể nhận REGULAR; cùng O100 chạy lại sau khi cập nhật có thể nhận VIP.

**Phù hợp khi:** yêu cầu là “trạng thái của khách lúc người dùng tra cứu”, không cần cố định báo cáo lịch sử, và chấp nhận eventual consistency theo hợp đồng.

**Rủi ro:** dữ liệu tham chiếu thay đổi giữa hai bản ghi hoặc giữa các worker. Cache của từng worker có TTL khác nhau có thể trả các phiên bản khác nhau trong cùng lần xử lý.

Chỉ thêm `cache TTL=5 phút` **không biến lookup latest thành snapshot nhất quán**. TTL quản lý thời điểm hết hạn cache, không xác định tất cả bản ghi trong run cùng dùng một version.

### 4.4. So sánh ba lựa chọn

| Tiêu chí | Snapshot cố định | As-of theo event time | Lookup latest |
| --- | --- | --- | --- |
| **Câu hỏi nghiệp vụ** | Phân tích theo tham chiếu của lần chạy | Giá trị có hiệu lực khi sự kiện xảy ra | Trạng thái mới nhất khi truy vấn |
| **Khóa lựa chọn** | `referenceSnapshotId` | `joinKey + eventTime` (và version lịch sử đã chốt) | `joinKey` tại thời điểm lookup |
| **Tái lập được** | Có, nếu snapshot và input bất biến | Có, nếu lịch sử/knowledge cutoff được chốt | Không mặc nhiên |
| **Độ phức tạp** | Thường đơn giản nhất để audit batch | Cần lịch sử valid time và xử lý overlap | Cần quản lý cache, drift và consistency |
| **Dữ liệu đến muộn** | Dùng snapshot đã pin của run | Lookup theo event time và late-event policy | Có thể trả trạng thái mới hơn lúc event xảy ra |
| **Rủi ro chính** | “Hiện tại hóa” dữ liệu lịch sử ngoài chủ ý | Bản lịch sử thiếu, overlap hoặc bị sửa | Một run có nhiều kết quả khác nhau theo thời gian |
| **Ví dụ** | Báo cáo đã chốt kỳ theo snapshot X | Phân khúc lúc đặt đơn, tỷ giá tại ngày giao dịch | Trang hồ sơ khách đang xem |

**Có thể kết hợp:** pin **phiên bản của toàn bộ bảng lịch sử** để đảm bảo lần chạy nhất quán, rồi trong bảng đó chọn **row có valid time phù hợp cho từng sự kiện**. Điều này giải quyết hai chiều khác nhau: **đúng lịch sử nghiệp vụ** và **tái lập phiên bản lịch sử được sử dụng**.

## 5. Khóa snapshot và lập run manifest

### 5.1. Quy trình chốt phiên bản trước khi xử lý

Với một job batch có nhiều worker, quy trình khuyến nghị:

1. **Định nghĩa hợp đồng lần chạy:** KPI là theo phân khúc hiện hành hay tại thời điểm đơn? Chọn loại join, khóa, policy unmatched và phạm vi nguồn.
2. **Xác định snapshot đã công bố:** chỉ dùng phiên bản tham chiếu có trạng thái **READY/VALIDATED** theo quy trình của hệ thống, tránh bản đang ghi dở.
3. **Đóng băng định danh:** lưu `snapshotId` (hoặc transaction version/commit ID) cùng định danh tệp/manifest và digest nội dung nếu nền tảng hỗ trợ.
4. **Kiểm tra ràng buộc:** schema, khóa duy nhất, số hàng, valid time, đơn vị, tính toàn vẹn file, thời gian chốt và quyền truy cập.
5. **Ghi run manifest bền vững:** mỗi worker lấy cùng tham số được chốt, không tự hỏi nguồn “latest” lần nữa.
6. **Thực thi và xuất kết quả:** output có `runId`, `referenceSnapshotId`, contract/rule version và trạng thái công bố.
7. **Xác minh:** đối soát count, unmatched, fan-out sau join, các nhóm KPI và fingerprint; chỉ sau đó mới công bố kết quả hoàn tất.
8. **Retry/replay:** nếu mục tiêu là tái lập, dùng **chính manifest cũ**, không tự động tăng phiên bản tham chiếu.

Việc chọn tham chiếu chốt từ đầu là một phần của **hợp đồng xử lý**, không nên để từng worker tự quyết định.

### 5.2. Mẫu run manifest

Đây là manifest minh họa cho pipeline **dùng snapshot cố định**, không phải định nghĩa của một chuẩn sản phẩm cụ thể:

~~~json
{
  "runId": "orders-report-2026-11-29-01",
  "factsSnapshotId": "orders-2026-11-29-closed",
  "referenceDataset": "customer_segments",
  "referenceSnapshotId": "seg-v2",
  "referencePolicy": "PINNED_SNAPSHOT",
  "schemaContractVersion": 2,
  "joinType": "LEFT",
  "joinKeys": ["customerId"],
  "unmatchedPolicy": "KEEP_NULL_AND_COUNT",
  "outputVersion": 1,
  "reportStatus": "PREPARING"
}
~~~

**Trường tối thiểu** phụ thuộc hạ tầng, nhưng cần mô tả được **input nào, tham chiếu nào, phép xử lý nào, output nào**. Ngoài các trường trên, thường nên lưu:

- Vị trí immutable snapshot hoặc commit ID cụ thể, số file, row count, checksum/content hash và metadata schema.
- Cấu hình timezone, cửa sổ thời gian, ngày chốt và quy tắc chuẩn hóa khóa.
- Phiên bản mã/rule chuyển đổi, các tham số nghiệp vụ và cách xử lý null/correction.
- Run start/end, trạng thái `PREPARING/RUNNING/VERIFIED/PUBLISHED/FAILED` và error reason.
- Lineage từ output về snapshot fact/ref và các phân vùng đã xử lý.

**Không đủ** nếu manifest chỉ ghi `"reference": "customer_segments_latest"` nhưng alias này luôn trỏ tới dữ liệu mới. Muốn tái lập, phải lưu **đích bất biến cụ thể** mà alias đã trỏ tới lúc pin.

### 5.3. Tính nhất quán khi công bố snapshot

Một snapshot không nên được consumer thấy trong trạng thái **mới có một phần file**. Với dữ liệu file/object storage, publisher có thể:

~~~text
Ghi dữ liệu tham chiếu vào version mới, chưa công bố
    -> validate schema/duplicate/row count/content digest
    -> ghi manifest version đầy đủ
    -> cập nhật con trỏ published version một cách nhất quán
    -> consumer pin đúng version đã công bố
~~~

Trên database có snapshot isolation/MVCC, có thể dùng transaction snapshot hoặc commit/LSN phù hợp để cố định ảnh nhìn. Tuy nhiên, việc **đọc lặp lại cùng snapshot qua nhiều kết nối/worker** phải được hạ tầng hỗ trợ bằng cơ chế tương ứng; không mặc định mọi DB cho chia sẻ transaction snapshot giữa các worker.

**Quan trọng:** nếu pipeline cần snapshot nhất quán **giữa fact và dimension**, phải chốt hoặc liên kết **cả hai phía** tới cùng mốc nghiệp vụ/nguồn có thể đối soát. Chỉ pin dimension không giải quyết được việc fact bị thay đổi trong khi job đang quét.

## 6. Java 17: enrichment bằng một snapshot cố định

Ví dụ sau minh họa **chọn một version trước khi xử lý**, lập bảng tra cứu không có khóa trùng và làm giàu từng đơn bằng snapshot đã chọn. Hai lần chạy với `seg-v1` và `seg-v2` được mô phỏng để thấy kết quả phân khúc thay đổi, trong khi số dòng và tổng đơn hàng không đổi.

~~~java
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

public class PinnedReferenceVersionExample {

    record Order(
        String orderId,
        String customerId,
        Instant occurredAt,
        long amountVnd
    ) {
        Order {
            if (orderId == null || orderId.isBlank()
                    || customerId == null || customerId.isBlank()
                    || occurredAt == null || amountVnd < 0) {
                throw new IllegalArgumentException("Invalid order");
            }
        }
    }

    record Customer(String customerId, String segment) {
        Customer {
            if (customerId == null || customerId.isBlank()
                    || segment == null || segment.isBlank()) {
                throw new IllegalArgumentException("Invalid reference");
            }
        }
    }

    record EnrichedOrder(
        String orderId,
        String customerId,
        long amountVnd,
        String segment,
        boolean matched,
        String referenceSnapshotId
    ) {}

    static Map<String, Customer> uniqueIndex(
        List<Customer> reference
    ) {
        return reference.stream().collect(Collectors.toMap(
            Customer::customerId,
            Function.identity(),
            (a, b) -> {
                throw new IllegalArgumentException(
                    "Duplicate reference customerId: " + a.customerId()
                );
            },
            HashMap::new
        ));
    }

    static List<EnrichedOrder> enrichPinned(
        List<Order> orders,
        Map<String, List<Customer>> snapshots,
        String pinnedSnapshotId
    ) {
        List<Customer> reference = snapshots.get(pinnedSnapshotId);
        if (reference == null) {
            throw new IllegalArgumentException(
                "Unknown snapshot: " + pinnedSnapshotId
            );
        }
        // Chỉ xây index một lần; không đọc alias 'latest' mỗi row.
        Map<String, Customer> index = uniqueIndex(reference);

        return orders.stream().map(order -> {
            Customer customer = index.get(order.customerId());
            return new EnrichedOrder(
                order.orderId(),
                order.customerId(),
                order.amountVnd(),
                customer == null ? null : customer.segment(),
                customer != null,
                pinnedSnapshotId
            );
        }).toList();
    }

    static void report(
        String snapshotId,
        List<EnrichedOrder> rows
    ) {
        long total = rows.stream()
            .mapToLong(EnrichedOrder::amountVnd)
            .reduce(0L, Math::addExact);

        long matched = rows.stream()
            .filter(EnrichedOrder::matched)
            .count();

        String orderSummary = rows.stream()
            .map(row ->
                row.orderId() + "="
                    + (row.matched() ? row.segment() : "UNMATCHED")
            )
            .collect(Collectors.joining(", "));

        System.out.println(
            snapshotId + ": " + orderSummary
                + "; count=" + rows.size()
                + "; matched=" + matched
                + "; total=" + total
        );
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order(
                "O100", "A01",
                Instant.parse("2026-11-10T10:00:00Z"), 100_000
            ),
            new Order(
                "O101", "A02",
                Instant.parse("2026-11-20T10:05:00Z"), 50_000
            ),
            new Order(
                "O102", "A99",
                Instant.parse("2026-11-20T10:10:00Z"), 25_000
            )
        );

        Map<String, List<Customer>> snapshots = Map.of(
            "seg-v1", List.of(
                new Customer("A01", "REGULAR"),
                new Customer("A02", "STANDARD")
            ),
            "seg-v2", List.of(
                new Customer("A01", "VIP"),
                new Customer("A02", "STANDARD"),
                new Customer("A03", "VIP")
            )
        );

        List<EnrichedOrder> runV1 =
            enrichPinned(orders, snapshots, "seg-v1");

        List<EnrichedOrder> runV2 =
            enrichPinned(orders, snapshots, "seg-v2");

        report("seg-v1", runV1);
        report("seg-v2", runV2);
    }
}
~~~

Kết quả:

~~~text
seg-v1: O100=REGULAR, O101=STANDARD, O102=UNMATCHED; count=3; matched=2; total=175000
seg-v2: O100=VIP, O101=STANDARD, O102=UNMATCHED; count=3; matched=2; total=175000
~~~

### 6.1. Tại sao ví dụ thể hiện được việc pin phiên bản?

- Hàm `enrichPinned` nhận **`pinnedSnapshotId`** như một tham số **không đổi trong suốt lời gọi**; nó lấy danh sách tham chiếu đúng một lần trước khi xử lý các order.
- `uniqueIndex` tạo `Map<customerId, Customer>` và **báo lỗi khi khóa trùng**, thay vì âm thầm ghi đè.
- Kết quả mang `referenceSnapshotId`, giúp truy vết mỗi bản ghi được làm giàu từ snapshot nào.
- `LEFT JOIN` mô phỏng bằng `index.get`, giữ mọi order và gắn `segment=null` khi không tìm thấy khách.
- `matched` phân biệt thiếu tham chiếu với một phân khúc thực sự; không mặc định A99 là REGULAR.
- `Math.addExact` phát hiện tràn số `long` khi đối soát tổng.
- Không có bước nào “thấy phiên bản mới thì tự đổi giữa chừng”; đó chính là quy tắc cần thực hiện bằng manifest và snapshot bất biến trong production.

**Lưu ý:** `Map.of` và `List.of` ở ví dụ đều không cho sửa cấu trúc, nhưng chúng **không thay thế tính bất biến bền vững của tệp/database snapshot** ở môi trường thực tế. Ví dụ chỉ giữ dữ liệu nhỏ trong một JVM, không kết nối object storage, schema registry, CDC, checkpoint hay transaction.

### 6.2. Bảo đảm bộ nhớ khi tham chiếu lớn

Ví dụ đọc hết snapshot vào `Map`, phù hợp nếu dimension đủ nhỏ so với ngân sách bộ nhớ. Với hàng chục triệu khóa, cần giải pháp khác:

- **Indexed lookup** trên database hoặc key-value store có thể định danh phiên bản.
- **Sort-merge join** nếu fact và reference cùng được sắp theo khóa.
- **Partitioned hash join** với spill nếu cả hai phía đều lớn.
- Engine phân tán hỗ trợ broadcast chỉ khi dimension **thực sự nhỏ**, kiểm tra memory và skew.
- Cache có **khóa phiên bản** như `(snapshotId, customerId)`, thay vì `customerId` đơn lẻ nếu nhiều version cùng tồn tại.

Đọc fact tuần tự chưa đảm bảo bộ nhớ thấp nếu `HashMap` của dimension hoặc state join tăng vô hạn. Đặt giới hạn record size, số request đang bay, batch, queue và state retention.

### 6.3. Bản ghi thiếu tham chiếu có được tiếp tục không?

Trong ví dụ, O102/A99 được giữ với `segment=null`. Đây là **chính sách minh họa**, không phải quy tắc chung. Với một bảng mã mang tính ràng buộc pháp lý hay tính toán tiền, thiếu reference có thể buộc **reject/quarantine**, thay vì cho phép kết quả thiếu.

Nếu chỉ cần báo cáo tổng mọi đơn, giữ unmatched và tách một nhóm `UNKNOWN` có thể đúng; nhưng nếu consumer không thể xử lý null hoặc sẽ ngầm coi null là STANDARD, kết quả sẽ sai. Phải đưa **unmatched policy** vào contract và metric.

## 7. SQL: snapshot pinned, temporal join và tính nhất quán

### 7.1. Nối theo snapshot ID rõ ràng

Giả sử dữ liệu tham chiếu được lưu nhiều version trong một bảng:

~~~sql
-- Cú pháp SQL có tính minh họa.
-- Tất cả order của run dùng cùng :reference_snapshot_id.
SELECT
    o.order_id,
    o.customer_id,
    o.amount_vnd,
    c.segment,
    :reference_snapshot_id AS reference_snapshot_id
FROM orders_for_run AS o
LEFT JOIN customer_segment_snapshots AS c
    ON c.customer_id = o.customer_id
   AND c.snapshot_id = :reference_snapshot_id;
~~~

Không nên viết:

~~~sql
-- Dễ drift giữa những lần chạy / nhiều lần truy vấn:
SELECT o.order_id, c.segment
FROM orders_for_run AS o
LEFT JOIN customer_segments_latest AS c
    ON c.customer_id = o.customer_id;
~~~

Vì `customer_segments_latest` có thể đổi dữ liệu hoặc alias khi job đang xử lý. Một số hệ quản trị bảo đảm snapshot ở cấp một câu lệnh, nhưng **không vì vậy** mà nhiều câu lệnh, nhiều transaction hay nhiều worker cùng nhìn một phiên bản, nếu không có chính sách isolation/snapshot dùng chung phù hợp.

### 7.2. Chọn bản ghi có hiệu lực ở event time

Giả sử bảng `customer_segment_history` có các cột `customer_id`, `segment`, `valid_from`, `valid_to`. Một temporal join theo thời điểm phát sinh đơn:

~~~sql
SELECT
    o.order_id,
    o.customer_id,
    o.occurred_at,
    o.amount_vnd,
    c.segment
FROM orders_for_run AS o
LEFT JOIN customer_segment_history AS c
    ON c.customer_id = o.customer_id
   AND c.valid_from <= o.occurred_at
   AND (
       c.valid_to > o.occurred_at
       OR c.valid_to IS NULL
   );
~~~

Đây là **as-of range join**, không phải lookup “snapshot hiện tại”. Nó trả đúng **khi lịch sử có khoảng hiệu lực hợp lệ, không chồng lấn và cùng ngữ nghĩa timezone**.

Nếu reference table chứa **nhiều lần sửa lịch sử khác nhau** (bitemporal), cần thêm **knowledge cutoff** để chọn phiên bản lịch sử mà run được phép biết:

~~~sql
-- Minh họa trường system time, tùy thiết kế data model.
-- :knowledge_cutoff là thời điểm kiến thức đã được chốt cho run.
AND c.recorded_from <= :knowledge_cutoff
AND (
    c.recorded_to > :knowledge_cutoff
    OR c.recorded_to IS NULL
)
~~~

Điều kiện này chỉ có nghĩa khi `recorded_from/to` thực sự lưu **lịch sử hệ thống theo khoảng hiệu lực**, không chỉ cột `updated_at` của bản ghi mới nhất.

**Hai trục thời gian cần phân biệt:**

- **Valid time:** thông tin *đúng trong nghiệp vụ lúc nào*?
- **Recorded/system time:** hệ thống *biết thông tin đó từ lúc nào*?

Ví dụ một lỗi phân khúc ngày 10/11 được phát hiện và sửa vào ngày 25/11. Báo cáo “theo kiến thức có vào ngày 20/11” có thể khác báo cáo “lịch sử đã được sửa đúng vào ngày 29/11”. Cả hai có thể hợp lý nhưng là **hai định nghĩa kết quả khác nhau**.

### 7.3. Đừng dùng `MAX(version)` trong từng bước của run

Một truy vấn như:

~~~sql
SELECT MAX(snapshot_id) FROM customer_segment_snapshots;
~~~

không tự đảm bảo đang lấy bản **được công bố, đầy đủ, mới nhất theo ngữ nghĩa thời gian**, bởi snapshot ID có thể không có thứ tự từ điển tương ứng với thứ tự công bố. Ngay cả khi có bảng manifest với `published_at`, query “latest” lặp lại ở nhiều worker vẫn có thể trả version khác nhau nếu có bản mới được công bố giữa chừng.

Chọn phiên bản **một lần** từ bảng manifest/publisher đáng tin cậy, xác minh sẵn sàng và ghi **ID/commit cụ thể** vào run manifest.

## 8. Cardinality, khóa ghép và dữ liệu thiếu

### 8.1. Unique key theo phạm vi snapshot

Với `snapshot pinned`, hợp đồng thường yêu cầu:

\[
\forall (snapshotId,customerId):\; \#matches \le 1.
\]

Nếu `seg-v2` chứa hai dòng cho A01, một đơn của A01 có thể thành **hai dòng** sau join và khiến tổng giá trị đơn bị cộng đôi. Không được dùng `DISTINCT` tùy tiện để che lỗi nếu hai dòng có segment khác nhau.

Một kiểm tra trước khi join:

~~~sql
SELECT snapshot_id, customer_id, COUNT(*) AS row_count
FROM customer_segment_snapshots
WHERE snapshot_id = :reference_snapshot_id
GROUP BY snapshot_id, customer_id
HAVING COUNT(*) > 1;
~~~

Kết quả phải rỗng nếu snapshot hứa mỗi khách chỉ có một phân khúc.

### 8.2. Khóa ghép cho nhiều tenant và nguồn

Một ID có thể được dùng lại ở nhiều tenant hoặc namespace. Nếu bảng tham chiếu có `tenantId`, khóa join phải là `(tenantId, customerId)`, không chỉ `customerId`. Với sản phẩm, có thể cần `(catalogId, productId)`; với tỷ giá cần `(baseCurrency, quoteCurrency, validTime)` theo hợp đồng.

Số hàng không tăng **không đủ để chứng minh join đúng**: hai tenant có thể có cùng customer ID nhưng một bên khớp nhầm vào **một** record khác tenant. Bên cạnh cardinality, phải kiểm tra **định danh và ngữ nghĩa khóa**.

### 8.3. Unmatched: không có bản tham chiếu hay không tìm thấy phiên bản?

Ba tình huống cần phân biệt:

1. **Khóa nguồn không hợp lệ:** `customerId` null/trống/sai kiểu; phải xử lý qua validation.
2. **Khóa hợp lệ nhưng không có bản ghi tham chiếu trong snapshot đã pin:** ví dụ A99 không có ở `seg-v2`; có thể giữ null, chờ bổ sung hoặc reject theo policy.
3. **Có lịch sử khách nhưng không có khoảng hiệu lực bao phủ event time:** là lỗi **temporal coverage**, khác với việc khách chưa từng tồn tại.

Nếu mục tiêu là tái lập kết quả theo snapshot cũ, không nên âm thầm “sửa” unmatched bằng cách tra `latest`. Điều đó trộn hai chính sách tham chiếu trong cùng run. Nếu cần bổ sung, hãy công bố **run/output version mới** hoặc correction theo hợp đồng.

### 8.4. Version drift là lỗi dễ bỏ sót

**Version drift** xảy ra khi các bản ghi của cùng run dùng các reference snapshot khác nhau ngoài chủ ý. Ví dụ:

~~~text
Worker 1 xử lý O100 khi latest=seg-v1 -> REGULAR
Publisher cập nhật latest=seg-v2
Worker 2 xử lý O101 khi latest=seg-v2 -> STANDARD
Job tái chạy O100 -> VIP
~~~

Kết quả có thể phụ thuộc lịch chạy, network và cache. Để kiểm soát:

- Tất cả worker nhận **pinnedSnapshotId** từ một run manifest.
- Cache key chứa cả `snapshotId`; không trộn bản ghi của hai snapshot.
- Sink ghi metadata xác nhận version đã dùng.
- Trước publish, đo **số referenceSnapshotId phân biệt trong run**; với policy PINNED_SNAPSHOT phải bằng **1**.
- Nếu có policy update version giữa các epoch/micro-batch, phải dùng **epoch/version boundary rõ ràng**, không thay giữa bản ghi ngẫu nhiên.

## 9. Batch, micro-batch và streaming: chọn mốc chốt khác nhau

### 9.1. Batch: chốt theo lần chạy hoặc theo kỳ báo cáo

Một job batch hằng ngày có thể pin tham chiếu tại **thời điểm chốt kỳ**. Ví dụ, báo cáo ngày 28/11 dùng `seg-v2` được công bố trước mốc chốt; dù `seg-v3` xuất hiện sau khi job bắt đầu, job vẫn dùng `seg-v2`.

Khi chạy lại để sửa lỗi code mà **không đổi định nghĩa KPI**, nên dùng chính **facts snapshot + reference snapshot + rule version** của run gốc; sau đó đối chiếu output. Nếu cố ý tính lại theo tham chiếu mới, hãy tạo **run mới** và ghi rõ phương pháp, không ghi đè kết quả gốc mà thiếu dấu vết.

Batch có thể dùng **manifest đa nguồn** để pin đồng bộ bảng đơn, bảng khách, bảng tỷ giá và các dimension khác. Chốt từng nguồn độc lập theo “latest” có thể tạo ảnh nhìn không nhất quán về một mốc nghiệp vụ.

### 9.2. Micro-batch: mốc phiên bản của mỗi lô

Với các micro-batch nối tiếp, có thể chấp nhận mỗi lô dùng một version riêng, **nếu hợp đồng định nghĩa đó là chính sách**. Ví dụ:

~~~text
batch-001 -> reference=seg-v1
batch-002 -> reference=seg-v1
publisher công bố seg-v2
batch-003 -> reference=seg-v2
~~~

Nhưng khi **replay batch-001**, phải ghi lại và dùng `seg-v1` nếu muốn tái lập kết quả. Không chỉ lưu `batchId`; hãy lưu thêm `referenceSnapshotId` hoặc mapping version của batch.

Nếu cùng một báo cáo tháng gộp dữ liệu từ nhiều micro-batch nhưng mỗi lô dùng snapshot khác nhau, **ngữ nghĩa tổng hợp** phải được kiểm tra. Có thể cần **tính lại cùng một snapshot** để có phân khúc nhất quán cho toàn kỳ, hoặc chấp nhận metric “theo segment tại lúc xử lý” và ghi rõ.

### 9.3. Streaming: version theo event, epoch hoặc thời gian hiệu lực

Với event streaming, tham chiếu có thể liên tục thay đổi qua CDC. Các chiến lược:

| Chiến lược streaming | Ý nghĩa | Rủi ro phải kiểm soát |
| --- | --- | --- |
| **Lookup latest** | Xử lý theo bảng tham chiếu đang biết | Replay khác kết quả; cache drift |
| **Pinned per epoch** | Mỗi epoch/checkpoint/batch pin một snapshot | Ranh giới epoch và replay phải lưu |
| **Temporal join** | Lấy version có hiệu lực tại event time | Cần lịch sử, late-event policy và state |
| **Change-log join** | Cập nhật state dimension từ CDC | Thứ tự CDC, snapshot bootstrap, offset, correction |
| **Snapshot + CDC** | Nạp snapshot rồi áp dụng delta theo thứ tự | Consistent cut giữa snapshot và log thay đổi |

Không thể chỉ nạp snapshot vào phút 10:00 rồi áp dụng CDC bắt đầu từ phút 10:05 mà mặc định không mất cập nhật trong khoảng 5 phút. Cần **consistent cut**: snapshot phải gắn với vị trí/offset log để các thay đổi trước/sau ranh giới được áp dụng đúng, tránh thiếu hoặc áp dụng hai lần.

Với CDC phát lại hoặc đến sai thứ tự, dùng **định danh event, revision/sequence và source offset**. Phép “lấy bản tin đến sau cùng” không luôn bằng “phiên bản nghiệp vụ mới nhất”, nhất là khi sự kiện được phát lại hoặc partition khác nhau.

### 9.4. Watermark và dữ liệu đến muộn

Sự kiện đơn phát sinh lúc 10:00 nhưng tới lúc 10:20 có thể cần reference **hợp lệ ở 10:00**, không phải snapshot lúc 10:20. Nếu lịch sử tham chiếu chưa đồng bộ tới mốc 10:00 tại lúc xử lý, phải xác định:

- Có **chờ** cập nhật dimension không?
- Khi nào có thể coi reference đủ và phát kết quả?
- Nếu sau đó có bản điều chỉnh lịch sử, có phát **correction/retraction** không?
- Cửa sổ được đóng/evict theo **watermark** nào, dựa trên phía fact hay phía reference?
- Khi không còn state, có thể backfill từ snapshot lịch sử không?

Watermark là cơ chế điều tiết/ước lượng tiến triển thời gian theo chính sách, **không chứng minh tuyệt đối** rằng một sự kiện cũ không thể tới nữa. Vì vậy việc đóng cửa sổ hoặc xóa lịch sử phải đi cùng **late-event policy**.

### 9.5. Reference cập nhật có nhất thiết làm sửa kết quả cũ?

Không có câu trả lời chung:

- **Historical as-of report:** một bản cập nhật tham chiếu có valid time từ hôm nay không nên đổi kết quả của đơn tháng trước, trừ khi bản cập nhật **sửa lại lịch sử** có hiệu lực tháng trước.
- **Current-segment report:** khi khách đổi từ REGULAR sang VIP, có thể cần **tính lại lịch sử** theo phân khúc hiện tại để báo cáo mới nhất.
- **Pinned-run report:** kết quả công bố của run cũ vẫn gắn snapshot cũ; nếu muốn công bố số liệu mới, tạo output revision/run khác.
- **Operational lookup:** người dùng có thể muốn thấy giá trị mới ngay, không cần duy trì tính tái lập của bảng được tra trực tiếp.

Điều quan trọng là phân biệt **lỗi dữ liệu**, **điều chỉnh lịch sử** và **thay đổi định nghĩa báo cáo** để downstream hiểu nguyên nhân chênh lệch.

## 10. Xử lý phân tán, bộ nhớ và lỗi

### 10.1. Đồng bộ lựa chọn version giữa các worker

Một coordinator có thể chọn `referenceSnapshotId` rồi truyền dưới dạng cấu hình **bất biến cho toàn run/epoch**. Mỗi worker tải đúng snapshot đã pin hoặc truy vấn kho phiên bản bằng tham số version. Không nên để worker tự hỏi một API `/latest` vào lúc khởi động, bởi các worker có thể khởi động ở những thời điểm khác nhau.

Nếu dùng distributed cache, version cũng phải đi vào cache key:

~~~text
Sai:   cacheKey = customerId
Đúng:  cacheKey = (referenceSnapshotId, customerId)
~~~

Với temporal join, cache key có thể cần thêm time bucket/version identity hoặc một chỉ mục lịch sử có ngữ nghĩa rõ; chỉ cache `customerId` có thể trả bản không có hiệu lực ở event time.

### 10.2. Khối lượng dữ liệu và lựa chọn thuật toán

| Tình huống | Kỹ thuật có thể chọn | Rủi ro cần đo |
| --- | --- | --- |
| Reference nhỏ | Build map theo snapshot rồi streaming lookup fact | Heap và số bản ref trùng |
| Reference lớn, fact lớn | Sort-merge/partitioned hash join | I/O, spill, skew |
| API lookup có hỗ trợ version | Batch/async lookup kèm pinned ID | Timeout, QPS, consistency |
| Reference lịch sử nhiều version | Index theo khóa và khoảng hiệu lực | Overlap, state size, query latency |
| Stream-table join | State store có checkpoint | Offset bootstrap, CDC lag |
| Nhiều worker dùng cùng reference | Broadcast snapshot được xác thực | Khác digest, tải lặp, memory |

Nếu một worker xử lý nhiều đơn của cùng khách, **hot key** có thể làm lệch tải; một bảng reference nhỏ không có nghĩa toàn bộ state join nhỏ nếu cần chờ fact hoặc correction.

Giả sử fact đến 12.000 sự kiện/giây còn downstream chỉ xử lý 9.000, backlog tăng khoảng 3.000/giây nếu không có **backpressure**. Sử dụng queue/buffer giới hạn, nguồn có thể tạm dừng, spill hoặc broker bền vững; **không bỏ sự kiện tài chính hợp lệ** chỉ vì queue đầy.

### 10.3. Replay, checkpoint và sink idempotent

Giả sử run đã làm giàu O100 bằng `seg-v2` và ghi kết quả, nhưng crash trước checkpoint. Sau restart:

- Nếu muốn **replay đúng run**, phải đọc lại **seg-v2**, không tự lấy seg-v3.
- Nếu sink append không có khóa idempotency, O100 có thể bị ghi **hai lần**.
- Nếu output được tính theo temporal join, cần khôi phục cả **bản lịch sử tham chiếu và knowledge cutoff** phù hợp.
- Nếu job được **tính lại theo version mới có chủ đích**, cần tăng output/run revision và công bố quy tắc thay thế/correction.

Có thể dùng upsert theo khóa ổn định, transaction phối hợp hoặc idempotency key gắn `(runId, orderId, outputRevision)` theo hợp đồng. Phải chọn khóa sao cho **bản sửa hợp lệ** không bị loại nhầm như retry. Một engine hỗ trợ exactly-once cho state nội bộ **không bảo đảm** mọi sink/API ngoài nhận đúng một lần nếu không có thiết kế end-to-end.

### 10.4. Snapshot không sẵn sàng giữa chừng

Các tình huống cần kế hoạch xử lý:

- Snapshot ID trong manifest không còn tồn tại: **fail run** hoặc khôi phục từ immutable archive; không thay bằng latest.
- Digest của snapshot khác digest đã công bố: **không tiếp tục như thể cùng version**; điều tra dữ liệu bị sửa.
- Một partition tải snapshot thiếu file: tạm dừng, retry có giới hạn và chỉ tiếp tục sau khi kiểm tra tính đầy đủ.
- Reference có khóa trùng hoặc khoảng thời gian chồng lấn: cách ly bản ref/snapshot hoặc hủy publish theo hợp đồng.
- Lookup service lỗi tạm thời: retry/backoff, không biến thành unmatched; nếu quá SLA, báo trạng thái chưa làm giàu.
- Một worker dùng nhầm version khác: từ chối output hoặc chạy lại phân vùng, không trộn kết quả với run hiện tại.

## 11. Kiểm chứng và quan sát

### 11.1. Những bất biến của lần chạy pin snapshot

**Bất biến 1 — Một version theo hợp đồng run:** mọi dòng của run PINNED_SNAPSHOT được làm giàu bởi **cùng `referenceSnapshotId`**, trừ khi một số dòng được định nghĩa rõ là không cần enrichment. Nếu có nhiều version không được công bố, phải báo drift.

**Bất biến 2 — Dữ liệu tham chiếu bất biến:** cùng `snapshotId`/commit ID và digest phải biểu thị **cùng nội dung** qua các lần đọc/replay.

**Bất biến 3 — Grain được bảo toàn:** nếu bảng khách có **tối đa một match mỗi customerId** trong snapshot, `LEFT JOIN` một dòng mỗi đơn vẫn có số dòng bằng số đơn.

**Bất biến 4 — Tổng fact được bảo toàn:** với tập ba đơn hợp lệ, chưa có filter hay phân bổ, tổng `amountVnd` sau LEFT JOIN vẫn là **175000 VND**; nếu tăng/giảm, phải điều tra cardinality, filter hoặc thay đổi nghiệp vụ.

**Bất biến 5 — Temporal validity:** với policy as-of, mỗi bản ghi match phải thỏa `validFrom <= eventTime < validTo` (nếu có validTo), đồng thời thỏa cutoff của lịch sử được pin.

**Bất biến 6 — Replay tái lập:** cùng input snapshot, reference version, contract/rule version, key mapping và thuật toán xác định phải tạo cùng output **về mặt nội dung**, không phụ thuộc thời điểm chạy. Thứ tự xuất hàng chỉ xác định nếu có quy tắc sort rõ ràng.

**Bất biến 7 — Không tự sửa unmatched bằng reference mới:** bản ghi không khớp trong run cũ phải được xử lý theo **unmatchedPolicy của chính run đó**. Thêm reference version mới cần correction/run mới nếu muốn đổi kết quả.

### 11.2. Ma trận kiểm thử

| Tình huống | Kỳ vọng | Lỗi cần phát hiện |
| --- | --- | --- |
| Pin seg-v1 rồi chạy ba đơn | O100=REGULAR, O101=STANDARD, O102 unmatched | Đọc nhầm latest |
| Pin seg-v2 rồi chạy ba đơn | O100=VIP, O101=STANDARD, O102 unmatched | Lẫn cache seg-v1 |
| Publisher công bố seg-v3 giữa batch | Run đang pin seg-v2 không đổi | Version drift theo worker |
| Restart cùng run với seg-v2 | Nội dung enrichment giống trước | Tự đổi snapshot khi retry |
| A01 trùng hai dòng trong seg-v2 | Báo lỗi uniqueness/cardinality | Join nhân đôi tổng |
| A99 không có trong seg-v2 | Giữ null/count hoặc reject theo hợp đồng | Tự gắn STANDARD |
| Một đơn quá khứ trước ngày A01 lên VIP | Temporal as-of trả REGULAR | Dùng snapshot hiện tại |
| Hai khoảng valid time của A01 chồng nhau | Báo lỗi reference history | Hai match cho một đơn |
| Reference được sửa lịch sử sau báo cáo | Dùng knowledge cutoff đúng run hoặc version mới | Thay đổi báo cáo cũ âm thầm |
| Schema version mới không tương thích | Mapping version rõ ràng hoặc fail | Đọc sai trường/kiểu |
| Fact source đổi giữa run | Chốt snapshot fact/cutoff | Replay ra input khác |
| Cache chỉ theo customerId | Kiểm thử cách ly hai snapshot | Trộn version khi một ID có giá trị khác |
| Crash sau ghi sink | Replay không tạo dòng kép | Thiếu idempotent key |
| Lookup service timeout | Phân biệt transient error với unmatched | Ghi null sai vì lỗi mạng |
| Stream event đến muộn | Theo event time và late policy | Dùng giá trị dimension lúc xử lý |
| Reference chưa tải đủ partition | Job không publish thành công | Công bố snapshot bị thiếu |

### 11.3. Metric và dấu vết vận hành

Một pipeline nên ghi ít nhất:

| Metric / metadata | Mục đích |
| --- | --- |
| `runId`, `referenceSnapshotId`, digest | Truy vết và replay |
| `factSnapshotId`, số bản ghi nguồn | Đóng phạm vi input |
| `referenceSchemaVersion`, `ruleVersion` | Giải thích mapping/contract |
| Số reference key trùng, số khoảng thời gian overlap | Phát hiện hỏng dimension |
| Join match/unmatched count/rate | Độ đầy đủ enrichment |
| Số match tối đa trên mỗi khóa | Phát hiện nhân hàng |
| Tổng tiền trước và sau join | Đối soát không nhân hoặc mất fact |
| Số version khác nhau thấy trong cùng run | Phát hiện drift |
| Lookup timeout/retry/cache hit theo version | Phân biệt lỗi hệ thống với thiếu reference |
| Late events, correction/retraction, state size | Kiểm soát streaming |
| Checkpoint lag/duration, sink commit status | Đảm bảo khôi phục |

Khi ghi log, dùng **run ID, snapshot ID, join key đã được bảo vệ, mã lỗi và nguồn truy vết**. Không sao chép tùy tiện thông tin nhạy cảm của khách vào log hoặc tập kết quả; phải áp dụng allowlist và quyền truy cập phù hợp.

## 12. Một quy trình quyết định phiên bản có thể áp dụng

Khi nhận yêu cầu mới “làm giàu dữ liệu bằng bảng tham chiếu”, hãy đi qua các câu hỏi theo thứ tự:

1. **Ý nghĩa của kết quả là gì?** “Theo trạng thái hiện nay”, “tại lúc sự kiện xảy ra” hay “theo snapshot đã chốt kỳ”?
2. **Một lần xử lý được định nghĩa thế nào?** Một run batch, một partition, một micro-batch/epoch hay một truy vấn trực tuyến?
3. **Nguồn tham chiếu có phiên bản bất biến không?** Nếu chưa, cần cơ chế snapshot/transaction/manifest hoặc bitemporal history.
4. **Khóa join và grain là gì?** Khóa đơn, khóa ghép có tenant, một-nhiều hay nhiều-một, valid time có overlap không?
5. **Chốt thời gian theo cái gì?** Event time, reporting cutoff, snapshot commit, system knowledge cutoff hay processing time?
6. **Làm sao lưu quyết định?** Run manifest, reference snapshot/commit ID, schema/rule version, input snapshot và checksum khi có.
7. **Nếu reference đổi giữa chừng thì sao?** Giữ version cũ tới cuối run, đổi theo epoch, hay dùng latest có chủ đích?
8. **Nếu unmatched hoặc version lỗi thì sao?** Fail, quarantine, giữ null, chờ bổ sung hay correction/backfill?
9. **Nếu replay sau crash thì sao?** Dùng lại manifest nào, khóa idempotent nào, output version nào?
10. **Đối soát thế nào?** Count, total, duplicate key, temporal coverage, version drift, lineage và các chỉ số lỗi.

Một quyết định đủ rõ có thể được ghi ngắn gọn trong tài liệu thiết kế:

> “Báo cáo ngày D được tính từ snapshot đơn hàng đã chốt của kỳ D, ghép `customer_segments` theo snapshot ID lưu trong run manifest; mọi phân vùng của run dùng cùng version. `LEFT JOIN` giữ đơn không khớp với `segment=null`; khóa tham chiếu duy nhất theo customerId trong snapshot. Khi chạy lại để sửa lỗi kỹ thuật, dùng lại fact/reference snapshot cũ; khi cố ý cập nhật phân khúc, tạo output revision mới và đối soát.”

Nếu yêu cầu là “phân khúc tại thời điểm đặt đơn”, câu trên phải thay `snapshot current segments` bằng **lịch sử đã pin + as-of theo `order.occurredAt`**, không chỉ sửa tên của một trường timestamp.

## 13. Bài tập vận dụng

**Bài 1 — Chọn phiên bản.** Một báo cáo tháng 10 đã công bố sử dụng `seg-v1`. Ngày 29/11 chạy lại báo cáo do sửa lỗi định dạng output, `seg-v2` đang là latest. Nên chọn version nào để chỉ sửa lỗi kỹ thuật mà giữ ngữ nghĩa?

**Đáp án:** Dùng lại **seg-v1** cùng snapshot fact và rule version của run cũ, trừ khi quyết định nghiệp vụ cho phép tính lại theo tham chiếu mới. Nếu đổi sang seg-v2, đó là một phiên bản báo cáo mới cần được giải thích và đối soát.

**Bài 2 — As-of và snapshot.** A01 là REGULAR trước ngày 15/11, VIP từ ngày 15/11. Đơn O100 xảy ra ngày 10/11. Báo cáo “phân khúc tại lúc đặt” chọn gì? Báo cáo “theo phân khúc hiện tại” có thể chọn gì?

**Đáp án:** As-of chọn **REGULAR**. Báo cáo theo phân khúc hiện tại có thể chọn **VIP** nếu snapshot hiện hành ghi VIP. Không có câu trả lời chung nếu chưa định nghĩa KPI.

**Bài 3 — Cache.** Hai worker dùng cache theo `customerId`. Một worker đã tải `seg-v1`, worker khác đã tải `seg-v2`. Có thể coi kết quả của một run PINNED_SNAPSHOT là nhất quán không?

**Đáp án:** Không. Cache phải được khóa theo `(snapshotId, customerId)` và mọi worker dùng snapshot ID chốt trong manifest; cần kiểm tra cache/version isolation.

**Bài 4 — Khoảng hiệu lực chồng lấn.** A01 có hai dòng lịch sử VIP và REGULAR cùng bao phủ 10:00 ngày 20/11. Điều gì có thể xảy ra khi temporal join?

**Đáp án:** Một đơn có thể match hai dòng, làm nhân hàng và cho thuộc tính mâu thuẫn. Phải kiểm tra tính không chồng lấn hoặc chính sách ưu tiên phiên bản trước khi công bố.

**Bài 5 — Bitemporal.** Một lỗi phân khúc ngày 10/11 được sửa vào ngày 25/11. Tại sao “báo cáo lịch sử dựa trên kiến thức có ngày 20/11” và “báo cáo lịch sử sau khi sửa” có thể khác nhau?

**Đáp án:** Chúng dùng **knowledge/system cutoff khác nhau**, dù có cùng event time. Muốn tái lập báo cáo cũ cần pin phiên bản lịch sử mà hệ thống biết vào ngày 20/11.

**Bài 6 — CDC bootstrap.** Hệ thống nạp snapshot tham chiếu lúc 10:00, sau đó bắt đầu đọc CDC từ offset tương ứng với 10:05. Rủi ro là gì?

**Đáp án:** Có thể bỏ lỡ thay đổi từ 10:00 đến 10:05. Cần consistent cut giữa snapshot và vị trí log/offset, hoặc cơ chế snapshot+CDC đảm bảo không mất bản cập nhật.

**Bài 7 — Retry.** Một worker làm giàu O100 bằng seg-v2 rồi crash sau ghi sink, trước checkpoint. Khi restart `latest=seg-v3`. Làm thế nào giữ đúng lần chạy?

**Đáp án:** Khôi phục **run manifest seg-v2**, dùng idempotent upsert/transaction để tránh ghi O100 trùng và xác nhận output revision. Không tự chuyển sang seg-v3 trong replay.

**Bài 8 — Dữ liệu lớn.** Dimension có 50 triệu khách, fact có 500 triệu đơn. Có nhất thiết nạp cả dimension vào một `HashMap` trên một JVM không?

**Đáp án:** Không. Có thể dùng lookup có index theo snapshot, sort-merge, partitioned hash join/spill hoặc engine phân tán; phải bảo toàn version/temporal semantics và cardinality trong mỗi chiến lược.

---

**Ghi nhớ:** Một lần xử lý chỉ có thể **đúng và tái lập được** khi biết **dữ liệu nguồn nào, bảng tham chiếu phiên bản nào, quy tắc thời gian nào và hợp đồng join nào** đã được sử dụng. **Pin snapshot** bảo vệ một run khỏi version drift; **as-of join** bảo vệ ý nghĩa lịch sử tại event time; **latest lookup** phù hợp khi nghiệp vụ chủ đích hỏi trạng thái hiện tại. Trong DATA_PROCESSING, hãy lưu run manifest, kiểm tra khóa và thời gian hiệu lực, đối soát count/tổng trước–sau join và thiết kế replay, checkpoint, state và backpressure để kết quả không thay đổi ngoài ý muốn.
