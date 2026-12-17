# Kiểm tra thiếu trang và trùng bản ghi khi lấy dữ liệu từ API

Khi một API trả về dữ liệu theo nhiều trang (*pagination*), lời gọi HTTP thành công không đồng nghĩa tập dữ liệu thu về đã đầy đủ. Có thể một trang bị bỏ sót vì lỗi mạng, một vòng lặp dừng quá sớm, một trang bị tải hai lần, hoặc các bản ghi bị lặp vì dữ liệu nguồn thay đổi giữa những lần gọi. Nếu nạp ngay kết quả này vào hệ thống **Data Analytics**, doanh nghiệp có thể tính sai số đơn hàng, doanh thu, tỷ lệ chuyển đổi, phân khúc khách hàng hoặc mô hình dự báo.

Ví dụ, bộ phận kinh doanh hỏi: **“Doanh thu hôm qua giảm thật hay chỉ vì hệ thống lấy thiếu đơn?”** Trước khi khám phá dữ liệu bằng Python hoặc R, kiểm định giả thuyết hay đưa ra khuyến nghị, nhóm phân tích phải chứng minh quá trình lấy dữ liệu từ API **đã đi hết các trang cần thiết**, **không nhân đôi bản ghi**, và **xử lý đúng các lần cập nhật hợp lệ**.

Bài học thuộc chương **Nguồn dữ liệu** này trình bày cách thiết kế kiểm tra ở cấp trang, cấp bản ghi và cấp kỳ dữ liệu; minh họa bằng một tình huống giả định có thể tái tạo bằng Python.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt *thiếu trang*, *trùng trang*, *trùng bản ghi* và *nhiều phiên bản hợp lệ của cùng thực thể*.
2. Hiểu các rủi ro khác nhau khi dùng phân trang theo **offset/limit**, **page number** và **cursor/token**.
3. Thiết kế nhật ký truy xuất trang và các phép kiểm tra số trang, số bản ghi, khóa duy nhất, phạm vi thời gian và tính nhất quán của snapshot.
4. Viết mã Python phát hiện trang lỗi, bản ghi lặp và chênh lệch với số lượng kỳ vọng mà **không âm thầm coi dữ liệu chưa đầy đủ là thành công**.
5. Đề xuất cơ chế thử lại, lưu checkpoint, nạp idempotent và tiêu chí cho phép xuất bản tập dữ liệu.
6. Giải thích ảnh hưởng của lỗi thu thập lên KPI, phân tích thử nghiệm, phân khúc và dự báo.

## 2. Hiểu đúng những gì một API “có phân trang” bảo đảm

Một API có thể không trả toàn bộ dữ liệu trong một lần gọi mà chia thành các trang. Ví dụ minh họa:

~~~http
GET /v1/orders?limit=100&offset=200
~~~

Nếu hợp đồng API quy định offset bắt đầu từ 0, câu lệnh trên yêu cầu tối đa 100 bản ghi, bắt đầu sau 200 bản ghi đầu theo thứ tự của nguồn tại thời điểm truy vấn. **Hợp đồng cụ thể của từng API là nguồn xác định cách phân trang**, gồm thứ tự sắp xếp, cách xử lý trang cuối, trường tổng số và điều kiện dừng.

| Kiểu phân trang | Cách lấy trang kế tiếp | Rủi ro chính | Kiểm tra tối thiểu |
| --- | --- | --- | --- |
| **Offset/limit** | Tăng \`offset\` theo \`limit\`, hoặc dùng giá trị \`next_offset\` từ API. | Nếu dữ liệu được chèn/xóa trong lúc lấy, vị trí bản ghi dịch chuyển, gây bỏ sót hoặc lặp. | Theo dõi offset yêu cầu/đã thành công, số dòng trả về, thứ tự ổn định và snapshot. |
| **Page number** | Tăng số trang theo hợp đồng (\`page=1,2,...\` hoặc bắt đầu 0). | Sai quy ước chỉ số trang, dừng sai ở trang cuối, hoặc thay đổi thứ tự giữa các lần gọi. | Đối chiếu trang đầu/cuối, số trang kỳ vọng khi biết total, danh sách trang thành công. |
| **Cursor/token** | Gửi lại \`next_cursor\` do phản hồi trước cung cấp. | Bỏ qua một cursor, tái dùng cursor cũ, token hết hạn, hoặc vòng lặp token. | Ghi nhận chuỗi cursor, kiểm tra mỗi phản hồi, dừng đúng khi API báo hết trang. |
| **Phân vùng theo thời gian** | Lấy từng khoảng \`created_at\`/\`updated_at\` và phân trang trong mỗi khoảng. | Hở ranh giới thời gian, trùng ở biên, dữ liệu cập nhật muộn. | Dùng quy tắc biên rõ ràng, ghi watermark, xử lý trùng giữa các cửa sổ. |

**Không tự suy rằng “trang có ít hơn limit bản ghi” luôn có nghĩa đã hết dữ liệu.** Một số API lọc bản ghi sau khi phân trang, trả trang rỗng tạm thời hoặc chỉ định trạng thái kết thúc bằng \`has_more\`/\`next_cursor\`. Phải dùng đúng quy tắc kết thúc ghi trong hợp đồng API.

### 2.1. Tại sao thứ tự sắp xếp quan trọng?

Giả sử trang 1 lấy các đơn đầu tiên trong danh sách sắp theo thời gian tạo **giảm dần**. Trong lúc client chuẩn bị lấy trang 2, một đơn mới xuất hiện ở đầu danh sách. Nếu tiếp tục dùng offset, một đơn đã thấy ở trang 1 có thể lại nằm ở trang 2; một đơn khác có thể bị đẩy khỏi vị trí đáng lẽ được lấy.

Sắp xếp theo cột không duy nhất, ví dụ chỉ theo \`created_at\`, cũng có rủi ro khi nhiều đơn có cùng thời điểm. Khi API hỗ trợ, nên dùng thứ tự **xác định** như \`created_at ASC, id ASC\`, kết hợp snapshot hoặc cursor nhất quán. **Sắp xếp ổn định một mình không cố định được dữ liệu nguồn đang thay đổi.**

### 2.2. Snapshot và watermark

Để so sánh với số lượng kỳ vọng, cần biết tập dữ liệu thuộc **cùng một trạng thái logic**. Nếu API hỗ trợ \`snapshot_id\`, \`as_of\`, phiên bản xuất dữ liệu hoặc job export bất biến, hãy giữ cùng giá trị cho mọi trang và lưu lại trong nhật ký tải.

Nếu không có snapshot, có thể dùng mốc **watermark** hoặc một cửa sổ thời gian đã chốt, chẳng hạn chỉ lấy bản ghi có \`created_at < T\`; đồng thời phải có chiến lược thu thập cập nhật và dữ liệu đến muộn. Watermark giúp giới hạn phạm vi, nhưng không tự bảo đảm snapshot nhất quán nếu bản ghi trong phạm vi còn bị sửa, xóa hay lọc khác đi.

Đặc biệt, \`total=10.000\` ở trang đầu và \`total=10.050\` ở trang sau cho thấy tập dữ liệu có thể đã thay đổi; **không thể so số dòng tải được với total đầu tiên rồi mặc nhiên chứng nhận đủ**. Cần kiểm tra ngữ nghĩa total, khóa phiên bản hoặc lấy lại theo cơ chế nhất quán mà API cho phép.

## 3. Nhận diện thiếu trang và những tín hiệu bất thường

**Thiếu trang** là một yêu cầu cần thực hiện nhưng không có phản hồi dữ liệu hợp lệ được xác nhận hoàn tất. Nguyên nhân có thể là timeout, HTTP 429/5xx, client nhảy sai offset, vòng lặp bị dừng hoặc quá trình bị khởi động lại mà chưa phục hồi checkpoint.

Trong API dùng \`limit=L\` và nguồn bất biến có \`total=N\`, số trang **dự kiến theo hợp đồng trả tối đa L dòng/trang liên tục** là:

\[
P=\left\lceil\frac{N}{L}\right\rceil.
\]

Với offset bắt đầu từ 0, các offset dự kiến là \`0, L, 2L, ...\` nhỏ hơn \`N\`. Ví dụ \`N=10\` và \`L=3\` cho các offset \`0, 3, 6, 9\`. Nếu nguồn cố định và hợp đồng trả đủ mỗi trang trừ trang cuối, số dòng kỳ vọng là **3, 3, 3, 1**.

Khi kiểm tra, cần phân biệt:

- **Trang đã yêu cầu:** có bản ghi về URL/tham số phân trang và thời điểm gửi.
- **Trang HTTP đã trả:** có mã trạng thái và phản hồi, nhưng chưa chắc là dữ liệu hợp lệ.
- **Trang đã xác thực:** phản hồi đọc được, đúng schema/phạm vi/snapshot, được lưu bền vững và có thể kiểm tra.
- **Trang còn thiếu/chưa chắc chắn:** timeout, lỗi, thiếu dấu xác nhận hoặc metadata không khớp. Một trang đã được gọi **không** tự trở thành trang hoàn tất.

### 3.1. Nhật ký kiểm tra cấp trang

Trong hệ thống thật, mỗi yêu cầu nên có một bản ghi kiểm soát tối thiểu:

| Trường nhật ký | Ví dụ | Vì sao cần |
| --- | --- | --- |
| \`run_id\` và \`scope\` | \`daily_orders_2026-12-01\` | Phân biệt các lần chạy và phạm vi dữ liệu, không trộn nhiều lần chạy. |
| \`snapshot_id\` hoặc watermark | \`S-001\` | Kiểm tra các trang thuộc cùng một lát cắt dữ liệu. |
| \`page_key\` | \`offset=6,limit=3\` hoặc mã băm của cursor | Biết chính xác trang nào được yêu cầu; tránh lộ token nếu cursor nhạy cảm. |
| \`requested_at\`, \`completed_at\`, \`attempt\` | Thời điểm và số lần thử | Phân biệt retry với trang mới; điều tra timeout/rate limit. |
| \`http_status\` và \`error_code\` | \`503\`, \`TIMEOUT\` | Nhận biết trang không hoàn tất hoặc lỗi có thể thử lại. |
| \`row_count\`, \`first_key\`, \`last_key\` | \`3\`, \`T07\`, \`T09\` | Phát hiện trang ngắn bất thường, lệch thứ tự, trùng vùng dữ liệu. |
| \`next_cursor\` hoặc \`has_more\` | Cursor kế tiếp hoặc \`false\` | Kiểm tra đường đi của cursor và điều kiện kết thúc. |
| \`validation_status\` | \`VALID\` / \`FAILED\` | Chỉ chấp nhận trang đã đọc, kiểm tra và lưu thành công. |

Nếu API không hứa số bản ghi cố định trên mỗi trang, không gán trạng thái lỗi chỉ vì trang ngắn. Khi ấy dựa vào **token tiếp nối**, điều kiện kết thúc chính thức, danh sách trang đã đi qua và các bước đối chiếu cuối kỳ.

### 3.2. Những kiểm tra không đủ nếu đứng riêng lẻ

- **HTTP 200 cho tất cả yêu cầu đã gửi:** không chứng minh client đã gửi *đủ* yêu cầu.
- **Tổng dòng bằng \`total\`:** một bản ghi bị lặp có thể “bù” cho một bản ghi bị bỏ sót.
- **Không trùng ID trong dữ liệu nhận:** vẫn có thể thiếu cả một trang.
- **ID lớn nhất khớp kỳ vọng:** vẫn có thể thiếu ID trung gian; và ID nghiệp vụ không nhất thiết liên tục.
- **Các trang có số thứ tự liên tiếp:** không chứng minh dữ liệu bên trong không bị dịch chuyển khi nguồn thay đổi.

Do đó cần **kết hợp kiểm tra cấp trang, cấp khóa và cấp phạm vi**; nếu có khả năng, đối chiếu thêm với nguồn kiểm soát độc lập.

## 4. Phát hiện trùng bản ghi mà không xóa nhầm dữ liệu hợp lệ

“Trùng bản ghi” không có nghĩa mọi dòng cùng \`customer_id\` đều sai: một khách hàng có thể mua nhiều lần. Trước khi phát hiện trùng, phải định nghĩa **hạt dữ liệu (grain)** và **khóa duy nhất**.

| Kiểu dữ liệu | Một dòng đại diện cho | Khóa có thể dùng để kiểm tra |
| --- | --- | --- |
| Đơn hàng trạng thái hiện tại | Một đơn hàng | \`order_id\` |
| Dòng hàng trong đơn | Một mặt hàng của một đơn | \`(order_id, line_item_id)\` |
| Lịch sử phiên bản đơn | Một phiên bản trạng thái của đơn | \`(order_id, version)\` hoặc khóa sự kiện bất biến |
| Sự kiện truy cập | Một sự kiện phát sinh | \`event_id\` nếu API cam kết duy nhất; không dùng \`user_id\` |
| Bản chụp trạng thái theo ngày | Một thực thể tại một ngày/snapshot | \`(snapshot_date, entity_id)\` |

### 4.1. Phân biệt ba trường hợp

1. **Bản sao đúng nghĩa:** cùng khóa, cùng phiên bản và cùng nội dung được trả hai lần do retry hoặc API lặp dữ liệu. Có thể khử trùng theo khóa đúng nghĩa, **sau khi** đã kiểm tra nguồn và lưu dấu vết.
2. **Cùng thực thể, phiên bản khác nhau:** cùng \`order_id\` nhưng \`updated_at\` hoặc \`version\` khác, phản ánh đơn được chỉnh sửa hợp lệ. Nếu tạo bảng trạng thái hiện tại, phải có quy tắc lấy phiên bản mới nhất; nếu tạo bảng lịch sử, cần giữ các phiên bản riêng.
3. **Xung đột dữ liệu:** cùng khóa và phiên bản nhưng các trường nghiệp vụ không khớp. Không tùy tiện \`drop_duplicates(keep="first")\`; cần kiểm tra API, thứ tự cập nhật, quy tắc ghi đè và nguồn có thẩm quyền.

Việc khử trùng có thể giúp **không tính đúp doanh thu**, nhưng **không chữa được mất trang**. Nếu một trang trả bản ghi \`T05\` hai lần thay vì \`T05\` và \`T06\`, xóa bản ghi \`T05\` dư vẫn không tạo ra \`T06\` đã mất.

### 4.2. Các mức kiểm tra khóa

Đối với một lô dữ liệu đã thu:

\[
\text{Số dòng trùng vượt mức}
= N_{\text{dòng thô}}-N_{\text{khóa duy nhất}}
\]

Chỉ áp dụng công thức này khi **mỗi khóa đúng ra có một dòng** trong tập dữ liệu đang xét. Nếu là bảng lịch sử phiên bản hoặc line item, hãy thay bằng **khóa ghép** tương ứng. Ngoài số lượng trùng, cần lưu **khóa nào trùng, xuất hiện ở những trang nào, các giá trị có mâu thuẫn không**.

Nếu nguồn cho phép một khóa xuất hiện nhiều phiên bản trong cùng kỳ trích xuất, hãy quyết định trước sản phẩm phân tích cần **bảng lịch sử** hay **trạng thái mới nhất**. Không ép số dòng của bảng lịch sử bằng số thực thể hiện tại.

## 5. Tình huống thực hành: vừa thiếu trang vừa trùng đơn

**Dữ liệu dưới đây hoàn toàn giả định.** Một API xuất dữ liệu của snapshot \`S-001\` gồm đúng 10 đơn hàng, có ID \`T01\` đến \`T10\`. Mỗi đơn chỉ xuất hiện **một lần** trong snapshot; \`total=10\`, \`limit=3\`, offset bắt đầu từ 0. Trong ví dụ học tập này ta biết cả danh sách ID chuẩn để tự đối chiếu; một API thực tế có thể **không** cung cấp danh sách ấy.

### 5.1. Kết quả một lượt tải bị lỗi

| Offset | Số dòng kỳ vọng | Kết quả thực tế | Số dòng đã nhận | Vấn đề |
| ---: | ---: | --- | ---: | --- |
| 0 | 3 | \`T01, T02, T03\` | 3 | Hợp lệ. |
| 3 | 3 | \`T04, T05, T05\` | 3 | \`T05\` xuất hiện hai lần; \`T06\` không có trong snapshot tải được. |
| 6 | 3 | HTTP 503; hết số lần retry cho phép | 0 | **Thiếu trang** \`offset=6\` (đáng lẽ có \`T07, T08, T09\`). |
| 9 | 1 | \`T10\` | 1 | Hợp lệ ở cấp trang, chưa đủ để kết luận toàn lô đầy đủ. |

Kết quả lô tải hiện tại:

- **Số dòng thô đã nhận:** \(3+3+0+1=7\).
- **Số khóa đơn hàng duy nhất:** \`T01, T02, T03, T04, T05, T10\` = **6**.
- **Số dòng trùng vượt mức:** \(7-6=1\), do \`T05\` lặp.
- **Chênh lệch với nguồn chuẩn:** \(10-6=4\) **đơn duy nhất chưa thu được** (\`T06, T07, T08, T09\`) trong tình huống có danh sách chuẩn này.
- **Trạng thái lô:** **KHÔNG ĐỦ ĐIỀU KIỆN XUẤT BẢN** vì có trang lỗi, có khóa trùng và chưa đối chiếu đầy đủ.

Đáng chú ý, chỉ kiểm tra tổng dòng thiếu **3** so với \`total=10\`, trong khi thực tế thiếu **4 ID duy nhất**: bản ghi \`T05\` bị lặp đã làm số dòng thô trông đầy đủ hơn mức bao phủ thật.

### 5.2. Thử lại một trang chưa đủ để sửa toàn bộ lô

Giả sử sau đó tải lại \`offset=6\` thành công và nhận \`T07, T08, T09\`. Tổng dòng thô tăng từ **7 lên 10**, trông khớp \`total=10\`. Tuy nhiên:

> Dữ liệu gồm \`T01, T02, T03, T04, T05, T05, T07, T08, T09, T10\`: **10 dòng nhưng chỉ 9 ID duy nhất**; \`T06\` vẫn thiếu.

Như vậy **“tổng dòng = total” không phải bằng chứng toàn vẹn**. Cần kiểm tra lại \`offset=3\` trong cùng snapshot, hiểu vì sao trả trùng \`T05\`, và thu đủ \`T06\` theo cơ chế API cho phép. Nếu API không giữ snapshot nhất quán, có thể phải **trích xuất lại toàn bộ kỳ** hoặc chuyển sang phương thức export/cursor ổn định.

Trong tình huống thực, nếu ID là chuỗi không liên tục thì không thể khẳng định “thiếu T06” chỉ bằng cách thấy \`T05\` rồi \`T07\`. Ta chỉ biết chính xác ID bị thiếu khi có **manifest**, danh sách kiểm soát, checksum/phép đối chiếu từ nguồn, hoặc dữ liệu chuẩn độc lập.

## 6. Thực hành Python: kiểm tra cấp trang và cấp khóa

Đoạn mã dưới đây chạy với **thư viện chuẩn Python**, dùng phản hồi giả lập để không cần thông tin xác thực hoặc truy cập API thật. Nó kiểm tra các offset kỳ vọng, số dòng, khóa trùng và số ID duy nhất. Một phản hồi \`None\` mô phỏng trang đã thất bại sau retry; ví dụ **tiếp tục đọc các trang khác để thu thập chẩn đoán**, nhưng **không bao giờ phê duyệt lô tải lỗi**.

~~~python
from collections import Counter

TOTAL = 10
LIMIT = 3
SNAPSHOT = "S-001"  # Mọi trang trong ví dụ đều thuộc một snapshot cố định.

# None mô phỏng lỗi HTTP 503 đã hết lượt retry.
api_pages = {
    0: ["T01", "T02", "T03"],
    3: ["T04", "T05", "T05"],
    6: None,
    9: ["T10"],
}

# Danh sách chuẩn chỉ có trong tình huống minh họa này.
# Không được suy ra danh sách ID từ TOTAL nếu API thật không cung cấp manifest.
source_manifest = {f"T{i:02d}" for i in range(1, 11)}


def audit_pages(pages):
    expected_offsets = list(range(0, TOTAL, LIMIT))
    failed_offsets = []
    wrong_lengths = []
    received_ids = []

    for offset in expected_offsets:
        items = pages.get(offset)
        if items is None:  # Chưa nhận được trang hợp lệ.
            failed_offsets.append(offset)
            continue

        expected_length = min(LIMIT, TOTAL - offset)
        if len(items) != expected_length:
            wrong_lengths.append((offset, len(items), expected_length))

        received_ids.extend(items)

    counts = Counter(received_ids)
    duplicates = {
        order_id: count for order_id, count in counts.items() if count > 1
    }
    unique_ids = set(counts)
    missing_in_manifest = sorted(source_manifest - unique_ids)
    unexpected_ids = sorted(unique_ids - source_manifest)

    # Chỉ phê duyệt khi tất cả kiểm tra cùng đạt.
    ready_to_publish = (
        not failed_offsets
        and not wrong_lengths
        and not duplicates
        and not missing_in_manifest
        and not unexpected_ids
        and len(unique_ids) == TOTAL
    )
    return {
        "requested_offsets": expected_offsets,
        "failed_offsets": failed_offsets,
        "wrong_lengths": wrong_lengths,
        "raw_rows": len(received_ids),
        "unique_rows": len(unique_ids),
        "duplicates": duplicates,
        "missing_in_manifest": missing_in_manifest,
        "ready_to_publish": ready_to_publish,
    }


first_audit = audit_pages(api_pages)
print(first_audit)
assert first_audit["raw_rows"] == 7
assert first_audit["unique_rows"] == 6
assert first_audit["failed_offsets"] == [6]
assert first_audit["duplicates"] == {"T05": 2}
assert first_audit["missing_in_manifest"] == [
    "T06", "T07", "T08", "T09"
]
assert not first_audit["ready_to_publish"]

# Thử lại đúng trang thất bại; lỗi trùng ở trang khác vẫn tồn tại.
recovered_pages = dict(api_pages)
recovered_pages[6] = ["T07", "T08", "T09"]
second_audit = audit_pages(recovered_pages)
assert second_audit["raw_rows"] == 10
assert second_audit["unique_rows"] == 9
assert second_audit["missing_in_manifest"] == ["T06"]
assert not second_audit["ready_to_publish"]

print("Sau retry:", second_audit)
~~~

Nếu quy tắc API cho phép số dòng trên các trang ngắn không cố định, cần thay kiểm tra \`expected_length\` bằng logic hợp đồng phù hợp. Nếu API **không cấp manifest**, bỏ phần kiểm tra danh sách ID chuẩn, thay bằng các phép đối chiếu có sẵn (ví dụ tổng số khóa của snapshot đã khóa, tổng số tiền kiểm soát, kiểm tra dải thời gian và trạng thái hoàn tất toàn bộ cursor); khi thiếu bằng chứng, ghi **“chưa xác nhận đầy đủ”**, không giả tạo kết luận toàn vẹn.

### 6.1. Kiểm tra bổ sung trong kho dữ liệu

Sau khi nạp vào **staging** với grain “một đơn ở một snapshot”, có thể kiểm tra trùng theo khóa ghép, chẳng hạn:

~~~sql
SELECT
    snapshot_id,
    order_id,
    COUNT(*) AS so_lan_xuat_hien
FROM staging_api_orders
GROUP BY snapshot_id, order_id
HAVING COUNT(*) > 1;
~~~

Truy vấn này phát hiện khóa bị nhân đôi **trong cùng snapshot**. Với bảng sự kiện hoặc lịch sử thay đổi, phải đổi khóa kiểm tra theo grain phù hợp; cùng \`order_id\` ở hai phiên bản không nhất thiết là lỗi.

Nếu nguồn có bảng hoặc manifest khóa chuẩn, đối chiếu hai chiều để phát hiện **khóa nguồn không có trong staging** và **khóa staging không thuộc nguồn**. Nếu không có manifest, không thể dùng SQL tự suy ra “ID bị mất” chỉ từ ID lớn nhất/trung bình.

## 7. Thiết kế pipeline chống thiếu trang và trùng dữ liệu

Một quy trình đáng tin gồm năm pha. Điểm chính là **lô tải chưa qua kiểm tra phải được giữ ở staging hoặc trạng thái chờ**, không được âm thầm thay thế dữ liệu đã công bố.

### Pha 1 — Xác định phạm vi trích xuất

Ghi thời gian bắt đầu/kết thúc theo một múi giờ xác định, phiên bản schema, bộ lọc, tài khoản được cấp quyền, kích thước trang, kiểu phân trang và snapshot/watermark. Đặt \`run_id\` để nhóm phân tích biết các trang thuộc cùng lần chạy.

Ví dụ: lấy tất cả đơn thuộc kỳ \`[2026-12-01T00:00:00+07:00, 2026-12-02T00:00:00+07:00)\`; dấu \`[\` bao gồm biên trái và dấu \`)\` loại biên phải. Hai cửa sổ liên tiếp dùng kiểu **bao gồm đầu, loại trừ cuối** giúp tránh trùng đúng tại ranh giới, nếu API hỗ trợ điều kiện tương ứng.

### Pha 2 — Lấy trang và lưu dấu vết

- Với **offset**, giữ danh sách offset đã yêu cầu và đã xác thực; không chỉ lưu “offset lớn nhất” nếu có thể tồn tại lỗ hổng ở giữa.
- Với **cursor**, lưu token kế tiếp theo cơ chế an toàn và kiểm tra vòng lặp: cùng cursor lặp lại không có tiến triển là tín hiệu cần điều tra. Chỉ dừng khi API báo hết theo hợp đồng, không dừng vì một trang rỗng bất ngờ.
- Với **retry**, phân biệt lỗi có thể thử lại (thường gồm timeout, 429, một số 5xx) với lỗi cần sửa truy cập/schema (thường gồm 401/403, một số 4xx). Tôn trọng \`Retry-After\`, giới hạn số lần thử và sử dụng backoff; không lặp vô hạn.
- Ghi \`page_key\`, thời điểm, trạng thái, số dòng và checksum hoặc định danh phản hồi phù hợp. Hạn chế ghi token, thông tin cá nhân hoặc dữ liệu nhạy cảm vào log.

**Quan trọng với cursor:** chỉ lưu checkpoint của trang kế tiếp **sau khi nội dung trang hiện tại đã được kiểm tra và ghi bền vững**. Nếu cập nhật checkpoint trước khi lưu dữ liệu, một lần crash có thể làm bỏ sót trang. Nếu crash sau khi lưu nhưng trước khi checkpoint, trang có thể được lấy lại; tầng lưu trữ phải xử lý việc này bằng **idempotency**.

### Pha 3 — Chuẩn hóa và xử lý bản ghi lặp

Phân tách **bản ghi thô** và **bảng chuẩn dùng phân tích**:

1. Lưu bản ghi thô kèm \`run_id\`, \`snapshot_id\`, \`page_key\` và thời điểm lấy để có thể truy vết.
2. Xác thực schema, kiểu dữ liệu, khóa bắt buộc và giá trị trạng thái; các bản ghi không hợp lệ vào vùng cách ly để kiểm tra.
3. Phát hiện khóa lặp theo grain đã thống nhất; phân biệt bản sao hoàn toàn với thay đổi phiên bản.
4. Nếu cần trạng thái mới nhất, dùng quy tắc ưu tiên xác định (\`version\`, \`updated_at\`, khóa sự kiện) theo hợp đồng nguồn; xử lý trường hợp bằng thời điểm hoặc xung đột bằng quy tắc riêng.
5. Nạp vào bảng đích bằng thao tác **upsert/merge idempotent** theo khóa thật của bảng đích. Việc chạy lại cùng lô không làm tăng số thực thể hoặc tổng tiền chỉ vì lặp tải.

Không dùng \`drop_duplicates()\` trên toàn bộ dòng một cách mù quáng: hai sự kiện hợp lệ có thể giống các cột hiển thị nhưng khác \`event_id\`, trong khi hai phiên bản cùng ID có thể khác nội dung cần giữ để kiểm toán.

### Pha 4 — Đối chiếu, đánh dấu chất lượng và quyết định xuất bản

Tối thiểu kiểm tra:

| Kiểm tra | Điều kiện đạt khi có hợp đồng phù hợp |
| --- | --- |
| **Hoàn tất phân trang** | Không còn trang thất bại hoặc cursor chưa xử lý; có dấu kết thúc hợp lệ. |
| **Snapshot/phạm vi nhất quán** | Tất cả trang thuộc cùng phạm vi, snapshot hoặc chiến lược watermark đã xác định. |
| **Số lượng hợp lý** | Số khóa duy nhất phù hợp tổng kiểm soát của **cùng snapshot** nếu nguồn cam kết total; không dùng số dòng thô thay thế. |
| **Khóa duy nhất** | Không có khóa trùng ngoài các phiên bản hợp lệ theo grain; xung đột được xử lý hoặc cách ly. |
| **Kiểm tra nghiệp vụ** | Ngày, trạng thái, tiền tệ, số tiền, khoản hoàn/hủy khớp quy tắc và các tổng kiểm soát nếu có. |
| **Độ mới dữ liệu** | Đã đủ thời gian đồng bộ/ghi nhận; kỳ đã chốt hoặc gắn trạng thái sơ bộ. |
| **Tái lập** | Có nhật ký run, cấu hình, phiên bản code/schema, ngày lấy và kết quả kiểm tra. |

Chỉ đưa dữ liệu sang vùng **đã công bố** khi các điều kiện bắt buộc đạt. Lô thiếu trang, có xung đột khóa hoặc thay đổi snapshot chưa giải quyết phải ở trạng thái **FAILED/QUARANTINED/INCOMPLETE** và có người phụ trách xử lý. Bảng báo cáo nên hiển thị thời điểm cập nhật thành công cuối cùng; không lẳng lặng thay số bằng lô chưa hoàn tất.

### Pha 5 — Chạy lại và sửa lỗi có kiểm soát

Khi khắc phục, thử lại những trang thất bại **nếu** snapshot/cursor vẫn hợp lệ và nguồn hỗ trợ. Nếu token hết hạn hoặc dữ liệu đã đổi thứ tự khiến offset không còn đáng tin, tải lại phạm vi trong snapshot mới hoặc dùng cách xuất toàn vẹn khác. Sau đó chạy lại **toàn bộ kiểm tra cấp trang, cấp khóa, cấp phạm vi**.

Mọi lần tải lại nên giữ **dấu vết lần chạy trước và kết quả kiểm tra** để phân biệt lỗi dữ liệu nguồn, lỗi mạng và lỗi logic trong client. Không sửa tay total hoặc bỏ điều kiện kiểm tra chỉ để cho lô “PASS”.

## 8. Điểm cần lưu ý theo từng kiểu nguồn

### 8.1. Offset với dữ liệu đang thay đổi

Đây là tình huống có nguy cơ bỏ sót cao. Nếu API có snapshot token hoặc bộ lọc \`as_of\` kèm sort xác định, ưu tiên sử dụng. Nếu không, cân nhắc chiến lược tải **theo khoảng thời gian đã chốt** hoặc API export chuyên dụng. Việc tải lại trang lỗi nhiều lần có thể không sửa được thiếu dữ liệu do các trang khác đã đọc trên một trạng thái khác.

### 8.2. Cursor có tính liên tục

Với cursor, khó tính “thiếu trang số 5” vì trang kế tiếp do token quyết định. Điều cần kiểm là **đã duyệt toàn bộ chuỗi token được API phát ra, không lặp token sai, không bỏ qua phản hồi và kết thúc bằng điều kiện hợp lệ**. Cursor có thể mã hóa trạng thái hoặc thứ tự; không tự cộng, giải mã hay suy ra token mới. Nếu mất token ở giữa và không thể phục hồi checkpoint, phải làm lại từ điểm hợp lệ theo hợp đồng nguồn.

### 8.3. API cập nhật tăng dần (*incremental sync*)

Khi gọi API theo \`updated_at\`, bản ghi có thể được sửa và lại xuất hiện trong nhiều lần chạy. Đây không nhất thiết là “trùng lỗi” nếu mục tiêu là lưu lịch sử thay đổi. Để lưu **trạng thái mới nhất**, hãy upsert theo khóa thực thể và thứ tự phiên bản có căn cứ.

Khi sử dụng overlap giữa hai cửa sổ để tránh bỏ sót bản ghi cập nhật muộn, **trùng giữa các lần tải là điều dự kiến** và cần được khử theo ID/phiên bản. Đổi lại phải đối chiếu mốc watermark và xử lý sự kiện bị sửa/xóa sau cùng, nếu API cho phép.

### 8.4. Rate limit, retry và dữ liệu nhất quán cuối cùng

HTTP 429 có thể kèm \`Retry-After\`; timeout không cho biết server có xử lý yêu cầu hay chưa. Với **GET**, gọi lại thường có thể chấp nhận ở cấp API nhưng dữ liệu có thể khác nếu không khóa snapshot. Đối với endpoint có thao tác ghi, cần hợp đồng idempotency riêng; bài này tập trung vào **lấy dữ liệu**.

Một API có tính **nhất quán cuối cùng** (*eventual consistency*) có thể trả tổng đếm hoặc bản ghi chưa cập nhật đồng thời giữa các trang. Khi ấy cần chính sách độ trễ, mốc chốt, đối soát sau chốt và cơ chế sửa lại thay vì giả định truy xuất ngay lập tức là hoàn chỉnh.

## 9. Tác động đến kết luận phân tích kinh doanh

Vì sao các kiểm tra kỹ thuật này là phần bắt buộc của **kế hoạch Data Analytics**, chứ không phải việc riêng của nhóm tích hợp?

| Lỗi khi lấy API | Kết quả phân tích có thể sai | Câu hỏi phản biện |
| --- | --- | --- |
| Thiếu một số trang đơn hàng | Doanh thu, số đơn, số khách mua thấp giả tạo. | Thiếu trang tập trung vào giờ/kênh/trạng thái nào? |
| Trùng đơn hàng | Tổng doanh thu và số đơn tăng giả tạo; giá trị trung bình có thể bị lệch. | Khóa nghiệp vụ đã đúng grain chưa? |
| Trùng sự kiện truy cập | Mẫu số tỷ lệ chuyển đổi phình lên; tỷ lệ chuyển đổi giảm giả. | Một lượt hay một sự kiện được đếm bao nhiêu lần? |
| Bỏ sót cập nhật trạng thái | Doanh thu thuần và tỷ lệ hủy/hoàn tiền sai. | Đang dùng bảng lịch sử hay trạng thái mới nhất? |
| Thiếu dữ liệu có hệ thống ở nhóm A của thử nghiệm | So sánh A/B sai lệch; kết luận tác động có thể đảo chiều. | Hai nhóm có cùng độ bao phủ và cách ghi nhận không? |
| Lấy thiếu dữ liệu ngày gần nhất | Dự báo học nhầm rằng nhu cầu đang giảm. | Ngày cuối có thực sự được chốt dữ liệu chưa? |

Không chỉ kiểm tra tỷ lệ lỗi **toàn lô**; cần phân rã theo **ngày, kênh, vùng, thiết bị, phân khúc và nhóm thử nghiệm** nếu liên quan. Một lô thiếu 1% bản ghi có thể gây thiên lệch lớn hơn 1% nếu phần thiếu tập trung vào những đơn có giá trị cao hoặc thuộc nhóm treatment.

Kết quả kiểm tra nguồn là một phần của **độ tin cậy của khuyến nghị**. Nếu dữ liệu còn thiếu trang, báo cáo nên nêu rõ phạm vi chưa hoàn chỉnh, hạn chế kết luận và bước cần khắc phục, thay vì tuyên bố “doanh thu giảm 15%” như một sự thật đã xác minh.

## 10. Checklist trước khi chấp nhận dữ liệu API

Đối với mỗi lần tải, tự trả lời:

1. **Hợp đồng:** đã xác định chính xác cách phân trang, thứ tự, điều kiện dừng và ý nghĩa \`total\` chưa?
2. **Phạm vi:** ngày, múi giờ, bộ lọc, version và snapshot/watermark đã chốt chưa?
3. **Trang:** mọi trang/cursor cần thiết đều có dấu xác thực và lưu bền vững chưa?
4. **Lỗi:** retry đã được xử lý có giới hạn, các trang lỗi cuối cùng đã được chặn xuất bản chưa?
5. **Khóa:** đã chọn đúng grain và khóa duy nhất; đã phân biệt bản sao với phiên bản hợp lệ chưa?
6. **Đối chiếu:** đã so tổng số ID duy nhất và những tổng kiểm soát phù hợp với nguồn cùng kỳ chưa?
7. **Bao phủ:** thiếu/trùng có tập trung theo thời gian, phân khúc, trạng thái hoặc nhánh thử nghiệm không?
8. **Khả năng khôi phục:** checkpoint, chạy lại và upsert có tránh bỏ trang hay nhân đôi không?
9. **Xuất bản:** ai duyệt lô, điều kiện nào cho PASS, dashboard sẽ hiển thị trạng thái lỗi ra sao?
10. **Tái lập:** có đủ nhật ký để truy ngược một dòng báo cáo về run, trang và bản ghi nguồn không?

## 11. Bài tập vận dụng

Dùng tình huống giả định ở mục 5; **không cần dữ liệu bên ngoài**. Hãy trả lời trước khi xem phần tự đối chiếu.

1. Với \`total=10\`, \`limit=3\`, offset bắt đầu 0 và snapshot cố định, liệt kê các offset dự kiến và số dòng kỳ vọng mỗi trang.
2. Với bốn kết quả trang đã nêu, tính tổng dòng thô, số khóa duy nhất, số dòng trùng vượt mức và danh sách ID thiếu **dựa trên danh sách ID chuẩn được cho**.
3. Nếu chỉ retry offset 6 và nhận \`T07, T08, T09\`, tại sao lô có **10 dòng** vẫn không thể được công bố?
4. Nếu API thật chỉ trả \`total=10\` nhưng ID không tuần tự và không có manifest, có thể khẳng định chính xác ID nào thiếu không? Hãy nêu những bằng chứng khác có thể dùng để đánh giá độ đầy đủ.
5. Với API cursor, tại sao không nên tự tăng cursor hoặc xem “trang có ít dòng” là bằng chứng đã hết dữ liệu?
6. Nêu cách xử lý khi cùng \`order_id\` xuất hiện với hai \`version\` hợp lệ, và cách xử lý khi cùng \`(order_id, version)\` có hai số tiền khác nhau.
7. Viết một thông báo ngắn cho người phụ trách báo cáo doanh thu, gồm **tình trạng dữ liệu**, **ảnh hưởng có thể có** và **hành động trước khi ra quyết định**.

### Tự đối chiếu

1. Offset \`0, 3, 6, 9\`; mỗi trang dự kiến \`3, 3, 3, 1\` dòng vì snapshot cố định và API được giả định trả đủ theo limit.
2. Dòng thô: **7**. ID duy nhất: **6** (\`T01\`–\`T05\` và \`T10\`). Một dòng dư do \`T05\` lặp; thiếu **4 ID** là \`T06, T07, T08, T09\` theo danh sách chuẩn của bài.
3. Sau retry có **10 dòng, 9 ID duy nhất**: \`T05\` vẫn lặp, \`T06\` vẫn thiếu. Cần sửa/thu lại phần sai của cùng snapshot và kiểm tra toàn lô.
4. **Không thể biết chắc ID nào thiếu** chỉ từ total và ID lớn nhất. Có thể yêu cầu manifest/endpoint xuất dữ liệu chuẩn, đối chiếu tổng khóa của snapshot cố định, tổng kiểm soát theo nhóm/thời gian, log server và sự hoàn tất của toàn bộ cursor. Nếu thiếu bằng chứng, trạng thái vẫn là **chưa xác nhận đầy đủ**.
5. Cursor do server cấp và có thể chứa thông tin trạng thái không thể suy ra. Trang ngắn/rỗng không nhất thiết là cuối; cần theo \`next_cursor\`/\`has_more\` theo hợp đồng và kiểm soát lỗi/vòng lặp.
6. Với bảng lịch sử, giữ từng \`(order_id, version)\`; với bảng trạng thái hiện tại, chọn bản mới nhất theo quy tắc đã định. Hai số tiền khác nhau ở **cùng khóa và phiên bản** là xung đột cần cách ly hoặc đối chiếu nguồn, không chọn ngẫu nhiên.
7. Ví dụ: “Lô đơn hàng từ API chưa đủ điều kiện dùng cho báo cáo do một trang thất bại và ID \`T05\` bị lặp; số đơn/doanh thu có thể sai. Nhóm dữ liệu sẽ đối chiếu cùng snapshot, thu lại dữ liệu thiếu, kiểm tra khóa và chỉ phát hành sau khi tất cả kiểm tra đạt; tạm sử dụng báo cáo đã chốt gần nhất.”

## Ghi nhớ

Để tin vào dữ liệu API, phải kiểm tra **đủ trang**, **đúng bản ghi**, **đúng phiên bản** và **đúng phạm vi thời gian/snapshot**. Đếm số dòng thô không thay thế được kiểm tra khóa duy nhất; khử trùng không thay thế được việc lấy lại trang thiếu; HTTP 200 không chứng minh đủ dữ liệu. Khi quy trình lấy dữ liệu có lỗi hoặc không đủ bằng chứng, hãy **chặn xuất bản**, lưu dấu vết, đối chiếu và xử lý trước khi dùng dữ liệu để kiểm định, phân khúc, dự báo hay khuyến nghị quyết định kinh doanh.
