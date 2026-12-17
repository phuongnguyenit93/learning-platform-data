# Phát hiện thiên lệch do cách lấy mẫu hoặc chỉ quan sát một phần hành trình

> **Chương:** Chất lượng dữ liệu  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** phân biệt tổng thể cần phân tích với phần dữ liệu quan sát được; nhận diện thiên lệch chọn mẫu và mất dấu trong hành trình khách hàng; đánh giá mức ảnh hưởng và thiết kế phép kiểm tra, khắc phục phù hợp.

## 1. Dữ liệu “đã ghi nhận” chưa chắc đại diện cho điều cần biết

Nhóm sản phẩm đặt câu hỏi: **“Tỷ lệ chuyển đổi của mọi phiên truy cập là bao nhiêu, và vì sao khách rời bỏ trước khi mua?”** Dashboard chỉ hiển thị các phiên gửi được sự kiện từ mã theo dõi trên trình duyệt. Nếu việc ghi nhận phụ thuộc vào thiết bị, lựa chọn đồng ý theo dõi, tốc độ mạng hoặc bước người dùng đi đến, những phiên **không xuất hiện** có thể rất khác các phiên **xuất hiện**.

Khi đó phép tính trên bản ghi đầy đủ về mặt kỹ thuật vẫn có thể trả lời **sai tổng thể**. Hai rủi ro thường xảy ra cùng nhau:

- **Thiên lệch do chọn mẫu (selection/coverage bias):** xác suất một cá thể được quan sát không như nhau và có liên quan đến đặc điểm hoặc kết quả cần phân tích. Mẫu quan sát không đại diện cho tổng thể mục tiêu.
- **Chỉ quan sát một phần hành trình (partial-journey observation):** bản ghi xuất hiện ở một số bước nhưng thiếu các bước trước/sau hoặc chỉ bao gồm người đã đi đến một mốc nào đó. Khi chỉ phân tích nhóm còn lại sau bộ lọc, ta vô tình loại những người bỏ cuộc sớm.

Không phải cứ dữ liệu thiếu là chắc chắn có thiên lệch về một KPI: nếu việc thiếu hoàn toàn ngẫu nhiên đối với KPI và thiết kế lấy mẫu phù hợp, ước lượng có thể vẫn không lệch. Vấn đề là **phải kiểm tra hoặc nêu rõ giả định đó**, thay vì mặc nhiên coi số liệu có sẵn là ngẫu nhiên.

## 2. Chốt tổng thể, đơn vị và điều kiện quan sát

Trước khi tính, ghi ba tập hợp:

1. **Tổng thể mục tiêu:** mọi **phiên truy cập hợp lệ** vào website trong khoảng 01–07/11/2026 theo giờ Việt Nam; mỗi phiên được gán một thiết bị và có tối đa một chỉ báo “có đơn thành công” theo quy ước bài.
2. **Khung dữ liệu nguồn (*sampling frame*):** hệ thống phiên từ nguồn máy chủ được phép dùng để đối soát ở dạng tổng hợp, gồm số phiên và số phiên chuyển đổi theo thiết bị. Trong bài tập minh họa, giả định nguồn này bao phủ đúng tổng thể mục tiêu.
3. **Tập quan sát được (*observed sample*):** những phiên mà hệ thống analytics phía trình duyệt có ghi nhận ít nhất một sự kiện đủ để đưa vào KPI.

Ký hiệu `Y = 1` nếu phiên có đơn thành công; `S = 1` nếu phiên được analytics quan sát. Hai đại lượng khác nhau là:

```text
Tỷ lệ mục tiêu           = P(Y = 1)
Tỷ lệ trên dữ liệu thấy  = P(Y = 1 | S = 1)
```

Chúng chỉ bằng nhau khi có điều kiện bảo đảm tính đại diện phù hợp. **Tỷ lệ quan sát cao không chứng minh mọi khách hàng mua nhiều hơn**, và sự kiện chỉ có ở một số bước không đủ để kết luận toàn bộ hành trình của các phiên không xuất hiện.

## 3. Ví dụ định lượng: mẫu theo dõi khiến tỷ lệ chuyển đổi bị đội lên

**Toàn bộ dữ liệu dưới đây là giả định cho học tập**, không phải số liệu thực của một doanh nghiệp. Một cuộc đối soát nguồn hợp lệ, độc lập với analytics phía trình duyệt, cung cấp bảng sau. Số phiên chuyển đổi trong tập quan sát là **một phần** của số phiên chuyển đổi trong nguồn tương ứng.

| Thiết bị | Phiên trong tổng thể nguồn | Phiên có đơn trong nguồn | Phiên được analytics ghi nhận | Phiên có đơn được ghi nhận |
|:--|--:|--:|--:|--:|
| Mobile | 6.000 | 240 | 2.400 | 144 |
| Desktop | 4.000 | 320 | 3.600 | 288 |
| **Tổng** | **10.000** | **560** | **6.000** | **432** |

### 3.1. Hai tỷ lệ chuyển đổi

**Theo nguồn bao phủ toàn bộ phiên:** `560 / 10.000 = 5,6%`.

**Theo các phiên được analytics ghi nhận:** `432 / 6.000 = 7,2%`.

Sai lệch của tỷ lệ quan sát so với tỷ lệ toàn bộ phiên là **+1,6 điểm phần trăm**, tương đương cao hơn khoảng **28,6% theo tỷ lệ tương đối** (`1,6 / 5,6`). Nếu chỉ công bố 7,2% là tỷ lệ của **mọi phiên**, người đọc sẽ hiểu sai tổng thể mà KPI đang đại diện.

Mặc dù analytics nhận được **60% số phiên** (`6.000/10.000`), nó ghi nhận **77,1% các phiên có đơn** (`432/560`). Điều này gợi ý mẫu quan sát có cơ cấu khác tổng thể.

### 3.2. Kiểm tra độ phủ theo nhóm

| Thiết bị | Độ phủ phiên | Chuyển đổi nguồn | Chuyển đổi trong mẫu |
|:--|--:|--:|--:|
| Mobile | `2.400/6.000 = 40%` | `240/6.000 = 4%` | `144/2.400 = 6%` |
| Desktop | `3.600/4.000 = 90%` | `320/4.000 = 8%` | `288/3.600 = 8%` |

Phần không được analytics ghi nhận ở Mobile có **3.600 phiên, trong đó 96 phiên chuyển đổi**, nên tỷ lệ ở phần không quan sát là `96/3.600 ≈ 2,67%`, thấp hơn **6%** trong tập Mobile được quan sát. Trong ví dụ này, dấu hiệu chênh lệch có thể kiểm tra nhờ **nguồn đối soát độc lập**. Nếu không có nguồn đối soát kết quả chuyển đổi cho phần vắng mặt, ta **không thể suy ra** tỷ lệ 2,67% chỉ từ dữ liệu analytics.

**Lưu ý quan trọng:** tương quan giữa tình trạng được ghi nhận và chuyển đổi không đủ khẳng định nguyên nhân gây thiếu là “khách ít quan tâm”. Có thể do phiên Mobile chất lượng thấp hơn, phiên kết thúc quá sớm khiến sự kiện không gửi đi, cấu hình tracking khác phiên bản, hoặc nhiều cơ chế đồng thời.

### 3.3. Phân biệt thiên lệch về cơ cấu và thiên lệch bên trong nhóm

Trong tổng thể nguồn, Mobile chiếm **60%**, Desktop **40%**. Trong mẫu analytics, Mobile chỉ chiếm **40%**, Desktop **60%**. Ta có thể **chuẩn hóa tỷ lệ trong mẫu theo cơ cấu thiết bị của tổng thể**:

```text
Tỷ lệ chuẩn hóa = 60% × 6% + 40% × 8% = 6,8%
```

Với cách phân rã này:

| Thành phần sai lệch | Cách tính | Mức chênh |
|:--|:--|--:|
| Do cơ cấu thiết bị trong mẫu khác nguồn, giữ tỷ lệ từng thiết bị của mẫu | `7,2% − 6,8%` | **+0,4 điểm %** |
| Phần còn lại do mẫu chưa đại diện trong nhóm thiết bị theo số liệu đối soát | `6,8% − 5,6%` | **+1,2 điểm %** |
| Tổng mức đội lên so với nguồn | `7,2% − 5,6%` | **+1,6 điểm %** |

**Kết luận:** gán lại trọng số theo thiết bị giúp sửa **một phần** khác biệt cơ cấu, nhưng không xóa được sai lệch bên trong Mobile. Trọng số chỉ đủ khi, sau khi điều kiện hóa trên các nhóm đã dùng, xác suất được quan sát **không còn liên quan đến kết quả** và các nhóm có đủ khả năng được quan sát. Nếu điều kiện đó không đáng tin hoặc có nhóm hoàn toàn vắng dữ liệu, việc nhân trọng số không tự khôi phục những hành trình đã mất.

## 4. Những dạng thiên lệch thường gặp và dấu hiệu nhận biết

| Vấn đề | Ví dụ | Dấu hiệu nên kiểm tra |
|:--|:--|:--|
| **Coverage bias** — khung quan sát không bao phủ đủ | SDK chỉ chạy trên bản ứng dụng mới, mất phiên từ trình duyệt cũ. | Độ phủ theo thiết bị, app version, quốc gia, kênh, ngày triển khai. |
| **Selection bias** — được quan sát liên quan đến hành vi/KPI | Phiên ở lại lâu có nhiều cơ hội gửi event hơn phiên thoát sớm. | Tỷ lệ chuyển đổi khác nhau giữa nhóm ghi nhận sớm/muộn hoặc theo chất lượng mạng; so nguồn ngoài analytics. |
| **Survivorship bias** — chỉ khảo sát người còn ở bước sau | Khảo sát “lý do thích sản phẩm” chỉ với khách đã mua. | Không có phản hồi của người bỏ giỏ, rời trang hoặc hủy đơn. |
| **Attrition bias** — mất dấu qua thời gian | Trong nghiên cứu theo dõi 30 ngày, người không quay lại ít phát sinh sự kiện. | Tỷ lệ còn quan sát theo cohort và đặc điểm gốc; mất dấu khác nhau giữa nhóm. |
| **Left/right truncation hoặc censoring** | Không thấy bước đầu trước khi cài tracking; chưa đủ 30 ngày để biết người có mua lại. | Thời điểm bắt đầu/đóng cửa sổ quan sát; cohort mới chưa đủ thời gian theo dõi. |
| **Nonresponse bias** | Khách bực mình không trả lời khảo sát sau mua. | Tỷ lệ phản hồi theo nhóm và hành vi; phản hồi không đại diện mọi khách. |
| **Thiếu sự kiện do hệ thống** | Trình duyệt chặn script, hàng đợi event lỗi, sự kiện đến muộn. | Đối soát log, tỷ lệ event missing, lỗi gửi và data latency theo nền tảng. |

Các hiện tượng có thể cùng tồn tại. **Thiếu dữ liệu** (một hiện tượng) không luôn đồng nghĩa **thiên lệch** (hệ quả đối với ước lượng). Cần xem mối liên hệ giữa cơ chế thiếu, biến kết quả và tổng thể nghiên cứu.

## 5. Chỉ thấy một phần hành trình: sai mẫu số trong phễu

Một hành trình mua có thể đi qua `visit → view_product → add_to_cart → checkout → paid`. Câu hỏi nào cũng cần **mẫu số riêng**:

- **Chuyển đổi toàn phiên:** số phiên `paid` / **mọi phiên hợp lệ**.
- **Hoàn tất thanh toán sau khi bắt đầu checkout:** số phiên `paid` có checkout / **số phiên bắt đầu checkout** trong cùng quy ước quan sát.
- **Bỏ giỏ:** tùy định nghĩa, số phiên thêm giỏ nhưng không mua / **số phiên thêm giỏ** sau khi đủ thời gian theo dõi.

Giả sử **trong 6.000 phiên được analytics quan sát** ở bảng trên có **700 phiên bắt đầu checkout** và **432 phiên đã trả tiền**; bài tập giả định cả 432 phiên paid này đều thuộc nhóm đã bắt đầu checkout. Khi đó:

| KPI trên tập đang quan sát | Phép tính | Kết quả |
|:--|:--|--:|
| Chuyển đổi trong các phiên analytics ghi nhận | `432/6.000` | **7,2%** |
| Hoàn tất trong các phiên **đã bắt đầu checkout** | `432/700` | **61,7%** |
| Chuyển đổi của **mọi phiên nguồn** sau đối soát | `560/10.000` | **5,6%** |

**61,7% không phải tỷ lệ chuyển đổi toàn chuỗi**: mẫu số của nó chỉ gồm những người **đã đi đến checkout** và được quan sát. Nếu cần trả lời “vì sao người dùng không mua?”, tập checkout không chứa người chưa vào giỏ hoặc chưa tới thanh toán. Không thể dùng chỉ 700 phiên để mô tả toàn bộ rào cản ở bước đầu phễu.

Ngoài ra, nếu sự kiện `checkout` bị mất nhưng hệ thống máy chủ vẫn ghi `paid`, một phiên mua hàng có thể xuất hiện như “không đi qua checkout”. Phải phân biệt **không có hành vi** với **không có sự kiện ghi nhận**; không tự gán rời bỏ ở bước thiếu event. Những lượt quay lại qua nhiều thiết bị cũng cần quy tắc định danh và cửa sổ quan sát nhất quán.

### Bộ lọc điều kiện có thể làm méo so sánh

Khi chỉ chọn người “đã kích hoạt tài khoản”, “đã ở lại trên 30 giây” hoặc “đã bắt đầu thanh toán”, bộ lọc có thể phụ thuộc **cả đặc điểm người dùng lẫn trải nghiệm sản phẩm**. So sánh hai nhóm thử nghiệm **chỉ trên những người sống sót qua bộ lọc sau khi phân nhóm** có thể phá vỡ tính so sánh ban đầu, ngay cả khi phép gán nhóm được ngẫu nhiên. Khi đánh giá một thử nghiệm, hãy xác định **tập được phân nhóm ban đầu** và nguyên tắc phân tích (chẳng hạn intention-to-treat) trước khi chọn các phân tích phụ có điều kiện.

## 6. Quy trình phát hiện thiên lệch trong một dự án DATA_ANALYTICS

### Bước 1 — Viết rõ câu hỏi và tổng thể

Ghi: **“Tôi muốn ước lượng điều gì, cho ai, trên đơn vị nào, vào thời điểm nào?”** Ví dụ: tỷ lệ phiên có ít nhất một đơn thành công trong 01–07/11/2026, bao gồm Mobile lẫn Desktop, theo múi giờ `Asia/Ho_Chi_Minh` và dữ liệu đã đủ thời gian hoàn tất.

### Bước 2 — Vẽ bản đồ nguồn và điểm có thể mất quan sát

```mermaid
flowchart TD
    A["Mọi phiên hợp lệ tại nguồn"] --> B{"Phiên có được analytics ghi nhận?"}
    B -->|Có| C["Tập phiên analytics"]
    B -->|Không| D["Phiên vắng trong analytics"]
    C --> E{"Có đủ event từng bước?"}
    E -->|Đủ| F["Hành trình quan sát đầy đủ trong cửa sổ"]
    E -->|Thiếu| G["Hành trình quan sát một phần"]
    D --> H["Đối soát nguồn được phép truy cập"]
    G --> H
```

Đánh dấu chỗ nào sự kiện chỉ được tạo sau khi đăng nhập/đồng ý, chỗ nào phụ thuộc JavaScript, lúc người dùng đổi thiết bị, và thời điểm số liệu được chốt. **Không tìm cách vượt lựa chọn quyền riêng tư của người dùng để lấy thêm dữ liệu**; ưu tiên các thống kê tổng hợp và nguồn đối soát được phép sử dụng.

### Bước 3 — So sánh mẫu quan sát với khung nguồn

Lập bảng **số lượng, tỷ trọng và độ phủ**, ít nhất theo ngày, kênh, thiết bị, phiên bản app, cửa hàng/khu vực và cohort khi có ý nghĩa. Không chỉ so tổng 6.000/10.000: sự khác biệt **40% so với 90%** độ phủ giữa thiết bị mới chỉ ra điểm cần kiểm tra. Tách kiểm tra **phiên bị mất hoàn toàn** và **sự kiện thiếu bên trong phiên đã thấy**.

Nếu có log và quyền kiểm tra hợp lệ, ghi nguồn, quy tắc gán phiên, khóa nối, thời điểm chốt, số lượng trùng và trạng thái missing. Một mẫu nguồn khác grain (ví dụ **người dùng** thay cho **phiên**) không thể so trực tiếp với mẫu số phiên nếu chưa thống nhất định nghĩa.

### Bước 4 — Đặt giả thuyết và bằng chứng phản bác

| Giả thuyết điều tra | Dấu hiệu ủng hộ | Dấu hiệu làm yếu đi |
|:--|:--|:--|
| SDK Mobile bỏ sót nhiều phiên | Độ phủ Mobile giảm đột ngột sau lần phát hành hoặc ở vài phiên bản. | Độ phủ ổn định trên tất cả phiên bản và đối soát nguồn khớp sau điều chỉnh lịch nạp. |
| Phiên rời sớm ít được ghi nhận | Phần phiên vắng có thời lượng ngắn hơn theo nguồn được phép dùng. | Sự thiếu không khác nhau giữa nhóm thời lượng sau khi kiểm soát điều kiện đo. |
| Event checkout thiếu do pipeline | Có đơn thành công ở backend nhưng không có checkout event tương ứng, tập trung theo ngày/nền tảng. | Tỷ lệ event khớp backend ổn định và các bản ghi thiếu đã được giải thích hợp lệ. |
| Dữ liệu của cohort gần đây chưa đủ thời gian theo dõi | Cửa sổ 30 ngày chưa khép lại ở cohort mới. | Mọi cohort có cùng cửa sổ đủ 30 ngày và dữ liệu đến muộn đã được xử lý. |

### Bước 5 — Kiểm tra độ nhạy và chọn cách xử lý

| Trường hợp | Cách xử lý phù hợp | Giới hạn phải báo cáo |
|:--|:--|:--|
| Khung nguồn đầy đủ, biết số lượng theo nhóm và giả định tính đại diện **trong mỗi nhóm** đáng tin | Chuẩn hóa hoặc gán trọng số theo nhóm; báo cả tỷ lệ gốc và sau trọng số. | Không khắc phục được lựa chọn có liên quan đến chuyển đổi **bên trong nhóm** chưa đo. |
| Có nguồn đối soát chuyển đổi độc lập đáng tin | Ưu tiên KPI từ nguồn bao phủ tổng thể; dùng analytics để phân tích hành trình trong phạm vi thấy được. | Phải thống nhất grain, thời điểm và định nghĩa đơn thành công. |
| Không biết kết quả của phần vắng mặt | Phân tích kịch bản/biên, nêu giả định và độ nhạy; không gọi con số điều chỉnh là sự thật. | Không thể xác nhận tỷ lệ toàn bộ phiên chỉ từ mẫu bị chọn. |
| Thiếu do lỗi kỹ thuật có thể sửa | Khắc phục pipeline, nạp bù/backfill nếu được phép, đối soát và tái lập báo cáo. | Phải quản lý phiên bản KPI và bản ghi đến muộn. |
| Mất dấu do quyền riêng tư hoặc do quá trình nghiên cứu | Dùng tổng hợp hợp lệ, cải thiện thiết kế đo lường, định nghĩa rõ tập quan sát; phương pháp trọng số/mô hình nếu giả định đủ mạnh. | Không thu thập bổ sung trái lựa chọn của người dùng; thiếu do hành vi có thể không ngẫu nhiên. |

**Khi nào cần dừng kết luận?** Nếu không có khung nguồn đáng tin, sai khác lớn theo nhóm trọng yếu và không thể kiểm tra mối liên hệ giữa việc được quan sát và KPI, nên báo cáo **“tỷ lệ trong mẫu quan sát”** cùng giới hạn. Tránh khẳng định **“tỷ lệ toàn bộ người dùng”** hoặc quy nguyên nhân cho hành vi người dùng.

## 7. Tái lập các phép tính bằng Python

Đoạn mã sau dùng **chính dữ liệu giả định ở mục 3**, chỉ cần thư viện chuẩn Python. Mã kiểm tra các ràng buộc cơ bản, tính độ phủ, hai tỷ lệ, rồi chuẩn hóa theo cơ cấu thiết bị của nguồn. Đây là phép tính mô tả, **không chứng minh điều kiện cần để trọng số loại bỏ hết thiên lệch**.

```python
groups = [
    {"device": "Mobile", "source_sessions": 6000, "source_orders": 240,
     "tracked_sessions": 2400, "tracked_orders": 144},
    {"device": "Desktop", "source_sessions": 4000, "source_orders": 320,
     "tracked_sessions": 3600, "tracked_orders": 288},
]

for g in groups:
    assert 0 <= g["tracked_sessions"] <= g["source_sessions"]
    assert 0 <= g["tracked_orders"] <= g["source_orders"]
    assert g["source_orders"] <= g["source_sessions"]
    assert g["tracked_orders"] <= g["tracked_sessions"]

source_sessions = sum(g["source_sessions"] for g in groups)
source_orders = sum(g["source_orders"] for g in groups)
tracked_sessions = sum(g["tracked_sessions"] for g in groups)
tracked_orders = sum(g["tracked_orders"] for g in groups)

source_rate = source_orders / source_sessions
observed_rate = tracked_orders / tracked_sessions

reweighted_rate = sum(
    (g["source_sessions"] / source_sessions)
    * (g["tracked_orders"] / g["tracked_sessions"])
    for g in groups
)

for g in groups:
    coverage = g["tracked_sessions"] / g["source_sessions"]
    sample_rate = g["tracked_orders"] / g["tracked_sessions"]
    print(g["device"], f"coverage={coverage:.1%}",
          f"rate_in_sample={sample_rate:.1%}")

print(f"Độ phủ chung: {tracked_sessions / source_sessions:.1%}")  # 60.0%
print(f"Tỷ lệ nguồn: {source_rate:.1%}")            # 5.6%
print(f"Tỷ lệ quan sát: {observed_rate:.1%}")       # 7.2%
print(f"Chuẩn hóa theo thiết bị: {reweighted_rate:.1%}")  # 6.8%
print(f"Sai lệch quan sát (điểm %): {(observed_rate-source_rate)*100:+.1f}")
# +1.6 điểm phần trăm
```

Trong dữ liệu thực, Python/pandas hoặc R có thể dùng để lập bảng độ phủ theo nhóm, so sánh phân bố mẫu, kiểm tra thời gian đến của event và đánh giá sự mất dấu theo cohort. Không nên dùng phép chuẩn hóa khi mẫu số bằng 0 ở nhóm cần so sánh; cần nêu vấn đề **thiếu hỗ trợ quan sát (positivity)** và thay đổi phương pháp/giới hạn tổng thể kết luận.

## 8. Bài tập tự kiểm tra

**Tình huống độc lập:** một website có bảng đối soát tổng hợp cho một kỳ như sau (mọi phiên chỉ thuộc một thiết bị):

| Thiết bị | Phiên nguồn | Phiên chuyển đổi nguồn | Phiên được analytics ghi nhận | Phiên chuyển đổi được ghi nhận |
|:--|--:|--:|--:|--:|
| Mobile | 800 | 32 | 200 | 16 |
| Desktop | 200 | 20 | 200 | 20 |

Hãy tự trả lời trước khi xem đáp án:

1. Tỷ lệ chuyển đổi của **tất cả phiên nguồn** là bao nhiêu?
2. Tỷ lệ trên các phiên **analytics quan sát** là bao nhiêu? Độ phủ phiên Mobile và Desktop có bằng nhau không?
3. Nếu chuẩn hóa tỷ lệ trong mẫu theo tỷ trọng thiết bị nguồn, kết quả là bao nhiêu? Có bằng tỷ lệ toàn nguồn không?
4. Nếu không có cột “phiên chuyển đổi nguồn”, bạn có thể biết chính xác tỷ lệ của các phiên không được theo dõi không? Cần bổ sung bằng chứng nào?

### Đáp án tự đối chiếu

1. Tổng nguồn có `800 + 200 = 1.000` phiên, `32 + 20 = 52` phiên chuyển đổi, nên **52/1.000 = 5,2%**.
2. Mẫu analytics có `200 + 200 = 400` phiên, `16 + 20 = 36` chuyển đổi nên **36/400 = 9,0%**. Độ phủ Mobile là `200/800 = 25%`; Desktop là `200/200 = 100%`.
3. Tỷ trọng thiết bị nguồn là Mobile **80%**, Desktop **20%**; tỷ lệ chuyển đổi trong mẫu từng nhóm là Mobile `16/200 = 8%`, Desktop `20/200 = 10%`. Chuẩn hóa: `0,8 × 8% + 0,2 × 10% = 8,4%`. Nó **vẫn cao hơn** 5,2% của nguồn vì trong Mobile, nhóm được ghi nhận không đại diện cho tất cả Mobile.
4. **Không.** Khi chỉ biết dữ liệu analytics, kết quả của các phiên vắng mặt chưa quan sát được. Cần nguồn đối soát chuyển đổi đáng tin, thiết kế lấy mẫu có xác suất chọn đã biết hoặc một mô hình với giả định được kiểm tra; nếu chưa có, báo phạm vi và đánh giá độ nhạy thay vì tự điền kết quả.

## 9. Checklist trước khi dùng dữ liệu hành trình cho quyết định

- [ ] Tổng thể mục tiêu, thời kỳ, đơn vị (phiên/người dùng/đơn) và KPI đã được định nghĩa rõ.
- [ ] Biết điều kiện khiến phiên **được nhìn thấy** và những nơi hành trình có thể bị mất dấu.
- [ ] Có bảng độ phủ so với nguồn hợp lệ, theo các nhóm có thể gây thiên lệch.
- [ ] Phân biệt sự kiện **không xảy ra** với sự kiện **không được ghi nhận**; kiểm tra log, độ trễ và trùng lặp.
- [ ] Mọi tỷ lệ trong phễu có **mẫu số**, bước bắt đầu, cửa sổ theo dõi và tập người dùng chính xác.
- [ ] Nếu dùng trọng số hoặc mô hình hiệu chỉnh, ghi giả định và kết quả kiểm tra độ nhạy.
- [ ] Kết luận chỉ áp dụng cho tổng thể có bằng chứng đại diện; các phần hành trình không thấy được ghi rõ là **chưa quan sát**.

**Ghi nhớ:** Chất lượng dữ liệu không chỉ là việc các trường đủ giá trị hay phép JOIN chạy đúng. Mấu chốt là **ai được đưa vào tập phân tích, ai bị loại hoặc biến mất giữa hành trình, và việc đó có liên quan đến KPI hay không**. Khi lập kế hoạch DATA_ANALYTICS, kiểm tra cơ chế chọn mẫu và độ phủ trước giúp mọi bước khám phá, kiểm định, phân khúc, thử nghiệm và dự báo dựa trên kết quả có phạm vi và giới hạn minh bạch.
