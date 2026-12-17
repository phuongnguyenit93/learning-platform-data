# Sĩ số lớp theo thời điểm và theo trạng thái đăng ký

> **Trọng tâm bài học:** Tính sĩ số từ đúng tập lần đăng ký, trạng thái có hiệu lực và cặp mốc nghiệp vụ, hạn dữ liệu của một lớp học phần. **Nguyên tắc cốt lõi:** Mỗi con số phải giải thích được bằng danh sách thành viên và chính sách áp dụng, không lấy trạng thái hiện tại hoặc số dòng sau phép nối để viết lại báo cáo lịch sử.

## Mục tiêu học tập

Sau bài học, người học cần:
- Phân biệt số hồ sơ đăng ký, số người học và số chỗ đã sử dụng.
- Mô tả rõ báo cáo tại một thời điểm, báo cáo theo hiểu biết lúc đó và báo cáo lịch sử đã hiệu chỉnh.
- Đối soát được số liệu tổng hợp với từng lần đăng ký.
- Nhận diện sai lệch do học lại, chuyển lớp, danh sách chờ, ghi nhận muộn và quan hệ dữ liệu một-nhiều.
- Thiết kế đầu ra có phiên bản, kiểm tra tính nhất quán và xử lý sai lệch trước khi dùng số liệu cho quyết định học vụ.

## 1. Vì sao cùng một lớp lại có nhiều con số sĩ số?

Phòng đào tạo hỏi lớp còn bao nhiêu chỗ để nhận thêm người, giảng viên hỏi danh sách học hiện tại, còn bộ phận thống kê cần sĩ số tại ngày chốt. Ba câu hỏi này không nhất thiết dùng cùng một con số.

Ví dụ, lớp có 40 lần đăng ký được tạo nhưng chỉ 32 lần đã xác nhận, 3 lần đang chờ xử lý, 2 lần trong danh sách chờ và 3 lần đã hủy. Gọi cả 40 là “sĩ số lớp” sẽ làm sai quyết định mở thêm lớp, bố trí phòng và đối soát học phí. Ngược lại, dùng số 32 hiện tại để thay thế số liệu đã chốt ở tuần trước cũng có thể làm sai báo cáo lịch sử.

Bài học này tập trung vào báo cáo đào tạo của **BUSINESS_DOMAIN_EDUCATION**: xác định đúng đối tượng đếm, trạng thái và mốc thời gian trong chuỗi mở lớp, đăng ký học phần, xếp lịch và tổ chức đào tạo. Các kỹ thuật BA cơ bản không được trình bày lại.

## 2. Chốt đơn vị nghiệp vụ trước khi đếm

| Đối tượng | Ý nghĩa trong báo cáo sĩ số |
|---|---|
| Học phần | Đơn vị kiến thức trong chương trình đào tạo, ví dụ CSDL101. Không phải một lớp mở cụ thể. |
| Lớp học phần | Một lần tổ chức dạy học phần cho một kỳ, ví dụ CSDL101-L01 trong HK1-2026. Đây thường là đơn vị bố trí giảng viên, lịch và sức chứa. |
| Kỳ học | Phạm vi thời gian đào tạo có mã nhận diện; không chỉ là nhãn “học kỳ 1” thiếu năm hoặc đợt. |
| Lần đăng ký | Một hồ sơ gắn người học với một lớp học phần. Hủy rồi đăng ký lại có thể tạo một lần đăng ký mới, tùy mô hình của cơ sở. |
| Lần thi | Một lần dự thi hoặc đánh giá trong quá trình học. Một lần đăng ký có thể có nhiều lần thi; số lần thi không phải số người học trong lớp. |
| Chương trình áp dụng | Phiên bản chương trình gắn với khóa/ngành và người học, được dùng khi xét điều kiện đăng ký, học lại hoặc công nhận kết quả. |

Trong bài này, “lớp” được hiểu là **lớp học phần**, không phải lớp hành chính. Một sinh viên thuộc lớp hành chính K24A vẫn có thể học nhiều lớp học phần cùng sinh viên các khóa khác.

Cũng cần phân biệt lớp học phần với nhóm thực hành hoặc nhóm thí nghiệm. Nếu một đăng ký lớp học phần sinh ra hai phân công nhóm, phép nối sang bảng nhóm có thể tạo hai dòng cho cùng một đăng ký. Đếm các dòng đó sẽ làm tăng sĩ số giả.

### 2.1. Ba chỉ tiêu không được dùng thay nhau

Với một lớp học phần cụ thể, tại thời điểm nghiệp vụ `T`:

1. **Số lần đăng ký theo trạng thái:** đếm các mã lần đăng ký tồn tại tại `T`, mỗi mã thuộc đúng một trạng thái ở `T`.
2. **Số người học có đăng ký đang có hiệu lực:** đếm mã người học duy nhất trong tập trạng thái được chính sách quy định là có hiệu lực.
3. **Số chỗ đã sử dụng:** tính theo quy tắc chiếm chỗ của lớp, có thể bao gồm chỗ giữ tạm còn hạn nếu cơ sở có cơ chế giữ chỗ.

Nếu cơ sở không giữ chỗ cho hồ sơ chờ xử lý, số chỗ đã dùng có thể bằng số đăng ký đã xác nhận. Nếu có giữ chỗ, hai chỉ tiêu đó có thể khác nhau. Không suy ra cơ chế giữ chỗ chỉ từ tên trạng thái.

Một sinh viên đăng ký hai lớp của hai học phần tạo ra hai lượt tham gia lớp nhưng vẫn chỉ là một người khi tổng hợp toàn khoa. Vì vậy:
- Cộng sĩ số các lớp cho ra **lượt tham gia lớp**, không mặc nhiên là số người học duy nhất.
- Cộng số hồ sơ ở các trạng thái cho ra tổng hồ sơ khi mỗi hồ sơ chỉ có một trạng thái.
- Cộng số người học duy nhất ở từng trạng thái có thể bị trùng người nếu họ có nhiều lần đăng ký.

## 3. Trạng thái đăng ký phải có ý nghĩa và phiên bản

Các tên trạng thái sau là mô hình minh họa, không phải quy định chung cho mọi cơ sở đào tạo.

| Mã minh họa | Ý nghĩa | Có trong danh sách học chính thức? | Chiếm chỗ trong ví dụ này? |
|---|---|---:|---:|
| PENDING | Đã tiếp nhận yêu cầu, chưa xác nhận | Không | Không |
| CONFIRMED | Đăng ký đã có hiệu lực | Có | Có |
| WAITLISTED | Đang trong danh sách chờ | Không | Không |
| REJECTED | Yêu cầu bị từ chối | Không | Không |
| CANCELLED | Lần đăng ký bị hủy theo quy trình | Không | Không |
| WITHDRAWN | Rút học phần sau khi đã xác nhận theo điều kiện cho phép | Không, kể từ khi việc rút có hiệu lực | Không, kể từ khi việc rút có hiệu lực |

Không tự gộp hủy và rút học phần nếu báo cáo cần phân tích nguyên nhân hoặc đối soát học phí. Một cơ sở có thể coi hai trạng thái này khác nhau về thời hạn, nghĩa vụ tài chính, cách thể hiện trên bảng điểm hoặc quyền đăng ký lại.

Tương tự, các sự kiện sau không tự động đồng nghĩa:
- Thanh toán học phí thành công và đăng ký được xác nhận.
- Có tên trong danh sách chờ và đã có suất học.
- Đã dự thi và đang có đăng ký có hiệu lực.
- Đạt học phần sau phúc khảo và có thêm một người học trong lớp.

Muốn chuyển từ sự kiện sang trạng thái, phải có quy tắc học vụ đã được cơ sở phê duyệt.

### 3.1. Từ điển chỉ tiêu cần giữ lại những gì?

Tối thiểu phải nêu:
- Cơ sở đào tạo, đơn vị quản lý và phạm vi kỳ học/lớp học phần.
- Tên chỉ tiêu, khóa định danh dùng để đếm và tập trạng thái được tính.
- Mốc thời gian nghiệp vụ, hạn dữ liệu đã tiếp nhận và múi giờ.
- Phiên bản chính sách đăng ký, quy tắc chiếm chỗ và phiên bản định nghĩa báo cáo.
- Cách xử lý đăng ký lại, chuyển lớp, học lại và học phần được công nhận.
- Cách xử lý dữ liệu thiếu, nhập muộn, điều chỉnh hồi tố và bản báo cáo đã chốt.
- Người chịu trách nhiệm xác nhận số liệu và nguồn chi tiết để đối soát.

Ví dụ, tên chỉ tiêu đủ rõ là: “Số người học có đăng ký CONFIRMED tại lớp CSDL101-L01, HK1-2026, hiệu lực lúc 10:00 ngày 05/09/2026, theo dữ liệu tiếp nhận đến 12:00 cùng ngày, chính sách MH-DKHP-2026.2”.

## 4. Một thời điểm báo cáo có thể cần hai trục thời gian

### 4.1. Thời điểm nghiệp vụ

Đây là lúc việc đăng ký, hủy hoặc rút thực sự có hiệu lực theo quyết định nghiệp vụ.

Nếu một sinh viên rút học phần có hiệu lực lúc 10:15, sinh viên đó:
- Vẫn thuộc tập CONFIRMED ở 10:14:59.
- Thuộc tập WITHDRAWN từ 10:15 trở đi, theo quy ước thời gian của báo cáo.

Có thể biểu diễn mỗi trạng thái bằng khoảng nửa mở:

```text
[effective_from, effective_to)

Trạng thái được chọn khi:
effective_from <= T
và (effective_to chưa có hoặc T < effective_to)
```

Khoảng nửa mở tránh đếm một đăng ký ở cả hai trạng thái tại đúng ranh giới chuyển đổi. Nếu hệ thống nhận hai sự kiện cùng thời điểm, cần có thứ tự nghiệp vụ hoặc số phiên bản đáng tin cậy; không chọn ngẫu nhiên theo thứ tự đọc dữ liệu.

### 4.2. Thời điểm hệ thống biết dữ liệu

Một quyết định có hiệu lực 08:59 nhưng được gửi đến kho báo cáo lúc 11:05 tạo ra hai cách trả lời hợp lệ:

- **Lịch sử theo dữ liệu đã biết:** lúc 10:00, hệ thống đang biết gì về tình trạng của lớp?
- **Lịch sử hiệu chỉnh:** theo các bằng chứng nhận đến 12:00, trạng thái có hiệu lực ở 10:00 thực sự là gì?

Ký hiệu:
- `T`: mốc hiệu lực nghiệp vụ cần xem.
- `D`: hạn dữ liệu được phép dùng, theo thời điểm tiếp nhận của nguồn báo cáo.

Báo cáo không chỉ có “ngày 05/09” mà cần nói rõ đang dùng `T`, `D` nào. Nếu báo cáo theo ngày, cũng phải định nghĩa là đầu ngày, cuối ngày hay một giờ chốt cụ thể. Không tùy tiện dùng 23:59:59 để thay thế một quy ước chưa được phê duyệt.

### 4.3. Bản chốt không phải màn hình hiện tại

Khi báo cáo đã được duyệt, cần lưu nhận diện lần chạy và bộ tham số. Nếu có điều chỉnh muộn:
- Bản cũ vẫn thể hiện đúng những gì đã được chốt khi đó.
- Bản hiệu chỉnh có mã phiên bản và lý do điều chỉnh riêng.
- Chênh lệch chỉ ra các lần đăng ký bị ảnh hưởng, không chỉ đưa ra một tổng mới.

Nếu chạy lại một báo cáo cũ mà nối với trạng thái, sức chứa hoặc chính sách hiện tại, kết quả có thể thay đổi mà người nhận không biết nguyên nhân.

## 5. Sản phẩm mẫu: báo cáo sĩ số lớp CSDL101-L01 đầu-cuối

### 5.1. Phạm vi và giả định

Toàn bộ dữ kiện dưới đây là **tình huống học tập giả định**, không mô tả quy định thật của một trường.

- Cơ sở đào tạo: Học viện Minh Hải, mã MH.
- Kỳ học: HK1-2026.
- Học phần: CSDL101; lớp học phần: CSDL101-L01.
- Sức chứa có hiệu lực trong toàn bộ khoảng xét: 3 chỗ.
- Chính sách áp dụng: MH-DKHP-2026.2.
- Chỉ CONFIRMED chiếm chỗ; PENDING và WAITLISTED không giữ chỗ.
- Một người chỉ được có tối đa một đăng ký CONFIRMED trong lớp này tại một thời điểm.
- Hủy/rút giải phóng chỗ từ lúc có hiệu lực; xác nhận người tiếp theo cần một quyết định chuyển trạng thái riêng.
- Mọi thời điểm trong tình huống thuộc ngày 05/09/2026, múi giờ Asia/Ho_Chi_Minh.
- Không có thay đổi sức chứa, chuyển lớp hoặc sự kiện nào khác ngoài các dòng được nêu.
- Bảng kết quả chính dùng dữ liệu đã tiếp nhận đến `D = 12:00`.

Ràng buộc chương trình của người học được xét trước khi xác nhận. Với sinh viên khóa K2024 phải dùng chương trình được gán cho K2024; không lấy chương trình K2025 làm chuẩn mặc định chỉ vì đó là bản mới hơn. Kết quả xét điều kiện cần truy được về phiên bản chương trình và chính sách đã áp dụng.

### 5.2. Các lần đăng ký và diễn biến

| Lần đăng ký | Người học | Diễn biến hiệu lực nghiệp vụ |
|---|---|---|
| R01 | SV01 | PENDING lúc 08:40; CONFIRMED lúc 09:20; WITHDRAWN lúc 10:15 |
| R02 | SV02 | CONFIRMED lúc 08:50; CANCELLED lúc 09:40 |
| R03 | SV03 | WAITLISTED lúc 09:31; CONFIRMED lúc 09:40 |
| R04 | SV04 | PENDING lúc 08:58; CONFIRMED lúc 09:30 |
| R05 | SV05 | PENDING lúc 08:30; REJECTED có hiệu lực lúc 08:59 |
| R06 | SV06 | WAITLISTED lúc 09:35; CANCELLED lúc 10:05 |
| R07 | SV02 | PENDING lúc 09:55; CONFIRMED lúc 10:20 |

R07 là lần đăng ký lại của SV02 sau khi R02 đã hủy; không khôi phục hoặc xóa R02.

Riêng quyết định REJECTED của R05 được nguồn báo cáo tiếp nhận muộn lúc 11:05. Các sự kiện còn lại được tiếp nhận ngay tại mốc hiệu lực nêu trong bảng. Vì vậy, R05 vẫn xuất hiện là PENDING trên báo cáo chạy trước 11:05 nếu báo cáo chỉ dùng dữ liệu đã biết lúc chạy.

Ở 09:40, R02 được hủy và R03 được xác nhận theo cùng một lần xử lý chuyển suất. Trước và sau lần xử lý này đều có 3 người CONFIRMED; thành phần danh sách đã thay đổi. R06 rời danh sách chờ lúc 10:05. Sau khi R01 rút lúc 10:15, R07 mới được xác nhận lúc 10:20. Không có thời điểm nào ví dụ này vượt 3 chỗ đã dùng.

### 5.3. Báo cáo lịch sử theo dữ liệu nhận đến 12:00

| Trạng thái | T = 09:00 | T = 10:00 | T = 10:30 |
|---|---:|---:|---:|
| PENDING | 2 | 1 | 0 |
| CONFIRMED | 1 | 3 | 3 |
| WAITLISTED | 0 | 1 | 0 |
| REJECTED | 1 | 1 | 1 |
| CANCELLED | 0 | 1 | 2 |
| WITHDRAWN | 0 | 0 | 1 |
| **Tổng lần đăng ký đã tồn tại** | **4** | **7** | **7** |
| **Người học CONFIRMED duy nhất** | **1** | **3** | **3** |
| **Chỗ đã dùng** | **1** | **3** | **3** |
| **Chỗ còn lại theo sức chứa** | **2** | **0** | **0** |

Giải thích:
- 09:00: R01 và R04 đang PENDING, R02 CONFIRMED, R05 REJECTED. R03, R06, R07 chưa được tạo, nên không được đưa vào mẫu số.
- 10:00: danh sách học có R01, R03, R04. R02 đã hủy, R06 đang chờ, R07 đang xử lý và R05 bị từ chối.
- 10:30: danh sách học có R03, R04, R07; R01 đã rút và R06 đã hủy.

Ở 10:30 có **7 lần đăng ký nhưng chỉ 6 người từng tạo đăng ký**. Trong đó, 3 người có đăng ký CONFIRMED. “Tổng hồ sơ”, “người từng đăng ký” và “sĩ số có hiệu lực” là ba chỉ tiêu khác nhau.

### 5.4. Cùng T nhưng khác hạn dữ liệu D

Xét `T = 10:00`:
- Với `D = 10:00`: R05 được biết là PENDING. Kết quả có PENDING = 2 và REJECTED = 0.
- Với `D = 12:00`: quyết định đến muộn của R05 đã được tiếp nhận. Kết quả có PENDING = 1 và REJECTED = 1.
- CONFIRMED vẫn bằng 3 và tổng lần đăng ký vẫn bằng 7 trong cả hai lần xem.

Báo cáo đầu tiên không nhất thiết là lỗi tính toán; nó trả lời câu hỏi theo dữ liệu đã biết tại thời điểm đó. Lỗi xảy ra nếu hai kết quả được đặt cạnh nhau mà không công bố khác biệt về hạn dữ liệu.

### 5.5. Phiếu báo cáo hoàn chỉnh và bằng chứng đối soát

Đầu vào là đúng bảy lần đăng ký tại mục 5.2; không thêm người hay quyết định. Để minh họa đầu-cuối, giả định chuyên viên nhận yêu cầu xem `T = 10:30`, `D = 12:00`, kiểm tra đủ các nguồn của phạm vi rồi trình bản `BC-MH-L01-01` cho người phụ trách xác nhận. Mã bản và mã bộ nguồn `SNAP-MH-1200` là định danh học tập bổ sung, không phải báo cáo thật đã được phát hành.

**Danh sách chi tiết làm căn cứ cho bản này:**

| Lần đăng ký | Người học | Trạng thái ở T theo D | Mốc bắt đầu trạng thái được chọn | Chiếm chỗ |
|---|---|---|---|---:|
| R01 | SV01 | WITHDRAWN | 10:15 | 0 |
| R02 | SV02 | CANCELLED | 09:40 | 0 |
| R03 | SV03 | CONFIRMED | 09:40 | 1 |
| R04 | SV04 | CONFIRMED | 09:30 | 1 |
| R05 | SV05 | REJECTED | 08:59, nhận lúc 11:05 | 0 |
| R06 | SV06 | CANCELLED | 10:05 | 0 |
| R07 | SV02 | CONFIRMED | 10:20 | 1 |

**Đầu ra bàn giao để kiểm chứng:**

| Thành phần | Giá trị và điều kiện dùng |
|---|---|
| Phạm vi | MH; HK1-2026; CSDL101; CSDL101-L01 |
| Cặp mốc | T = 05/09/2026 10:30; D = 05/09/2026 12:00; Asia/Ho_Chi_Minh |
| Căn cứ | MH-DKHP-2026.2; từ điển trạng thái mục 3; SNAP-MH-1200 và bảy mã đăng ký có trong bảng |
| Phân bố trạng thái | PENDING 0; CONFIRMED 3; WAITLISTED 0; REJECTED 1; CANCELLED 2; WITHDRAWN 1 |
| Đối soát tập nền | 0 + 3 + 0 + 1 + 2 + 1 = 7 lần đăng ký; 6 người từng có đăng ký |
| Danh sách học | R03/SV03, R04/SV04, R07/SV02; 3 người CONFIRMED duy nhất |
| Sức chứa và chỗ | 3 chỗ có hiệu lực; dùng 3; còn 0; không có ngoại lệ tăng sĩ số trong đề |
| Chênh lệch thành viên so T = 10:00, cùng D = 12:00 | SV01 ra, SV02 vào; tổng sĩ số vẫn 3; không gọi là không biến động |
| Kiểm soát bàn giao | Người có quyền xác nhận đúng bản và bộ tham số; lưu danh sách chi tiết, kết quả kiểm tra, thời điểm chạy thực tế và dấu xác nhận; không tự điền thời điểm chạy còn chưa có trong đầu vào |
| Phạm vi kết luận | Dùng đối soát học vụ và lịch sử của lớp, không làm khóa tranh suất hoặc tự thay quyết định đăng ký |

Sau khi đủ kiểm tra và xác nhận, bộ phận thống kê lưu bản đã chốt cùng danh sách chi tiết; giảng viên chỉ nhận phần danh sách phục vụ lớp. Một người xem lại cùng bản phải thấy cùng bảy trạng thái, không nối ngầm sang trạng thái hay sức chứa hiện tại.

**Ba lựa chọn thiết kế và lý do:**

1. **Đếm riêng hồ sơ, người và chỗ.** R02/R07 chứng minh hai hồ sơ của cùng SV02 có thể tồn tại trong lịch sử, nhưng chỉ R07 đang chiếm chỗ; một tổng duy nhất không trả lời được cả ba câu hỏi.
2. **Giữ T và D cùng bản nguồn.** Quyết định R05 đến muộn thay phân bố PENDING/REJECTED tại T cũ nhưng không đổi tập CONFIRMED; lưu hai trục thời gian giúp giải thích sự khác biệt thay vì quy mọi thay đổi thành lỗi.
3. **Giữ thành viên và phiên bản, không chỉ tổng.** Đối soát SV01/SV02 chỉ ra biến động dù tổng bằng nhau; bản đã chốt cùng danh sách giúp tái lập và giới hạn quyền xem theo nhiệm vụ.

**Nhánh ngoại lệ.** Nếu R03 có hai trạng thái chồng hiệu lực tại cùng cặp T/D, phiếu không được xác nhận là số liệu sạch: ghi mã hồ sơ và chủ nguồn cần xử lý, không chọn một dòng ngẫu nhiên để vẫn đạt tổng 7. Nếu sau khi chốt nhận quyết định hiệu chỉnh khác, giữ BC-MH-L01-01, lập bản mới có căn cứ và chênh lệch được phép; không sửa thầm bản cũ. Quyết định công nhận CSDL101 cho một người không có đăng ký vẫn không tự làm tăng danh sách học.

## 6. Quy tắc tổng hợp để không đếm sai

### 6.1. Lọc đúng phạm vi

Khóa lớp nên được nhận diện đầy đủ bởi hệ thống của cơ sở, không chỉ dựa vào chuỗi “L01”. Khi tổng hợp nhiều cơ sở, phải mang theo mã cơ sở. Khi cùng học phần mở lại ở kỳ khác, phải phân biệt mã lớp học phần và kỳ học.

Nhóm theo ngành, khóa hoặc chương trình phải nói rõ lấy thuộc tính nào:
- Khóa tuyển sinh của người học.
- Khóa mà lớp học phần được mở phục vụ.
- Chương trình áp dụng cho lần xét đăng ký.
- Đơn vị quản lý học phần hay đơn vị quản lý người học.

Các chiều này có thể khác nhau. Một lớp mở phục vụ K2025 vẫn có sinh viên K2024 học lại. Gán toàn bộ sĩ số lớp cho K2025 sẽ làm sai báo cáo theo khóa tuyển sinh.

### 6.2. Chọn trạng thái trước, rồi mới tổng hợp

Một trình tự đáng tin cậy:

```mermaid
flowchart TD
    A["Chọn cơ sở, kỳ, lớp, mốc T và hạn dữ liệu D"] --> B["Lấy lần đăng ký đã tồn tại tại T theo dữ liệu biết tại D"]
    B --> C["Dựng trạng thái có hiệu lực theo từng mã đăng ký"]
    C --> D{"Mỗi mã có đúng một trạng thái và đủ căn cứ?"}
    D -->|Không| E["Ghi lỗi dữ liệu, giao chủ nguồn xử lý"]
    E -->|Có căn cứ sửa| B
    D -->|Có| F["Áp đúng từ điển chỉ tiêu và chính sách"]
    F --> G["Tính riêng hồ sơ, người CONFIRMED và chỗ dùng"]
    G --> H["Đối soát tổng với danh sách và sức chứa tại T"]
    H --> I{"Khớp chi tiết, phạm vi và ngoại lệ?"}
    I -->|Không| E
    I -->|Có| J["Lưu bản nguồn và kết quả để rà soát"]
    J --> K["Xác nhận, chốt đúng phiên bản"]
    K --> L["Bàn giao theo quyền, theo dõi bản hiệu chỉnh"]
```

Không lấy trạng thái mới nhất hiện tại rồi gắn nó cho mọi ngày trong quá khứ. Cũng không đếm mọi dòng lịch sử có trạng thái CONFIRMED: R01 có thể có nhiều bản ghi do sửa thông tin mà vẫn chỉ là một lần đăng ký.

### 6.3. Mô hình lịch sử minh họa

Một bản chiếu phục vụ báo cáo có thể lưu:

| Thuộc tính | Vai trò |
|---|---|
| institution_id, term_id, section_id | Phạm vi cơ sở, kỳ và lớp học phần |
| registration_id, student_id | Khóa lần đăng ký và người học |
| status | Trạng thái trong khoảng hiệu lực |
| effective_from, effective_to | Khoảng hiệu lực nghiệp vụ |
| known_from, known_to | Khoảng mà bản chiếu này được nguồn báo cáo coi là đúng |
| policy_version_id | Chính sách liên quan tới quyết định trạng thái |
| source_event_id, decision_id | Bằng chứng nguồn và quyết định nghiệp vụ |

Đây là một lựa chọn thiết kế, không bắt buộc mọi hệ thống phải dùng đúng bảng này. Nếu dùng nhật ký sự kiện, vẫn phải dựng được trạng thái tại `T` theo dữ liệu biết tại `D`, bao gồm cả hiệu chỉnh và sự kiện bị thay thế.

SQL dưới đây chỉ minh họa việc tổng hợp trên **bản chiếu lịch sử đã được kiểm tra hợp lệ**:

```sql
SELECT status, COUNT(*) AS registration_count
FROM registration_state_history
WHERE institution_id = :institution_id
  AND term_id = :term_id
  AND section_id = :section_id
  AND effective_from <= :T
  AND (effective_to IS NULL OR :T < effective_to)
  AND known_from <= :D
  AND (known_to IS NULL OR :D < known_to)
GROUP BY status;
```

Điều kiện để `COUNT(*)` đúng là mỗi lần đăng ký chỉ còn một dòng tại cặp `(T, D)`. Nếu có hai dòng chồng khoảng, phải báo lỗi chất lượng dữ liệu và điều tra; không dùng `DISTINCT` hoặc chọn một dòng bất kỳ để che lỗi.

Với cùng tập đã chọn, chỉ tiêu người học CONFIRMED dùng `COUNT(DISTINCT student_id)` sau khi lọc `status = 'CONFIRMED'`. Chỉ tiêu chỗ dùng còn cần quy tắc riêng nếu có giữ chỗ, nhóm sức chứa hoặc ngoại lệ được phê duyệt.

### 6.4. Tránh nhân bản khi nối dữ liệu

Các quan hệ dễ làm tăng số dòng:
- Một lần đăng ký có nhiều hóa đơn hoặc nhiều lần thanh toán.
- Một lần đăng ký có nhiều lần thi, đầu điểm và hồ sơ phúc khảo.
- Một lớp học phần có nhiều buổi học hoặc nhiều nhóm thực hành.
- Một người học có nhiều hồ sơ công nhận tín chỉ.

Ví dụ, R03 có hai lần thi không biến R03 thành hai người trong sĩ số. Cần tổng hợp quan hệ con trước, dùng điều kiện tồn tại phù hợp hoặc giữ một tập nền có hạt dữ liệu là lần đăng ký. Không sửa một phép nối sai bằng cách đếm mã người học duy nhất ở mọi nơi, vì như vậy lại có thể che các hồ sơ đăng ký trùng cần xử lý.

## 7. Các ca nghiệp vụ cần thể hiện đúng trên báo cáo

### 7.1. Tranh suất cuối

Hai người cùng gửi yêu cầu khi lớp còn một chỗ không được mặc nhiên cùng tính vào sĩ số. Việc ai được xác nhận thuộc quy trình đăng ký và kiểm soát nhất quán của nguồn nghiệp vụ.

Báo cáo cần:
- Chỉ tính trạng thái đã xác nhận, không tính yêu cầu vừa gửi như đã thành công.
- Truy được quyết định nhận suất và thời điểm có hiệu lực.
- Cảnh báo nếu số chỗ dùng vượt sức chứa có hiệu lực.
- Phân biệt vượt do lỗi với vượt do một ngoại lệ tăng sĩ số đã được phê duyệt.

Báo cáo có độ trễ không phải công cụ khóa suất cuối. Hai tiến trình đọc “còn 1 chỗ” từ báo cáo không tạo ra bảo đảm chống nhận trùng suất.

### 7.2. Danh sách chờ và việc chuyển suất

Một lượt hủy không đồng nghĩa đã có người thay thế. Phải có sự kiện xác nhận người được nhận suất. Trong khoảng từ lúc chỗ trống được giải phóng đến lúc người chờ được xác nhận, chỗ còn lại có thể tăng lên.

Nếu chính sách có thứ tự ưu tiên, cần lưu căn cứ ưu tiên, phiên bản quy tắc và kết quả kiểm tra lại điều kiện khi đến lượt. Vị trí chờ hiện tại không đủ để tái dựng vị trí chờ của tuần trước.

Tại 09:40 trong ví dụ, tổng CONFIRMED không đổi nhưng danh sách đổi từ R02 sang R03. Chỉ so sánh hai tổng sẽ bỏ sót biến động này.

### 7.3. Điều kiện tiên quyết và trùng lịch

Một yêu cầu có thể đang PENDING trong lúc kiểm tra:
- Học phần tiên quyết theo đúng chương trình áp dụng cho khóa/người học.
- Kết quả đã đạt hoặc đã được công nhận có hiệu lực ở mốc kiểm tra.
- Trùng lịch theo các buổi học thực tế, nhóm thực hành và khoảng hiệu lực của lịch.
- Giới hạn tín chỉ hoặc các điều kiện khác của chính sách tại cơ sở.

Báo cáo sĩ số không tự thay thế việc xét điều kiện. Nó cần hiển thị trạng thái và, khi cần phân tích tồn đọng, mã lý do đang chờ hoặc bị từ chối. Không gộp mọi hồ sơ chưa xác nhận thành “lớp đã đủ người”.

Nếu lịch thay đổi sau khi đã xác nhận, chỉ chuyển trạng thái khi quy trình học vụ có quyết định tương ứng. Không âm thầm loại người học khỏi báo cáo chỉ vì phép kiểm tra lịch mới phát hiện xung đột.

### 7.4. Học lại, đăng ký lại và chuyển lớp

- **Học lại ở kỳ sau:** là lượt tham gia đào tạo mới theo chính sách; vẫn cần tính vào lớp học phần đang học, dù mã người học đã xuất hiện ở kỳ trước.
- **Hủy rồi đăng ký lại cùng lớp:** phải giữ dấu vết của các lần đăng ký; R02 và R07 là ví dụ.
- **Chuyển lớp:** cần thời điểm kết thúc hiệu lực ở lớp cũ và bắt đầu hiệu lực ở lớp mới. Kiểm tra khoảng giao nhau hoặc khoảng trống theo quy trình được phê duyệt.
- **Học cải thiện:** không tự loại khỏi sĩ số vì người học từng đạt học phần; quyền học cải thiện và cách ghi nhận kết quả thuộc chính sách riêng.

Khi báo cáo toàn học phần, một người chuyển lớp không được tính thành hai người đang học chỉ vì vẫn giữ hai hồ sơ lịch sử. Tuy nhiên, báo cáo số lượt xử lý chuyển lớp có thể cần cả hai hồ sơ. Đó là chỉ tiêu khác.

### 7.5. Phúc khảo và công nhận tín chỉ

Phúc khảo có thể thay đổi kết quả của một lần thi, từ đó tác động đến điều kiện đăng ký học phần tiếp theo. Công nhận tín chỉ có thể làm người học đủ điều kiện mà không phải tham gia một lớp học phần tại cơ sở.

Vì vậy:
- Không tạo thêm sĩ số lớp chỉ vì có thêm kết quả thi hoặc quyết định công nhận.
- Không coi người đã được miễn/công nhận học phần là đang học lớp, trừ khi họ thực sự có một đăng ký có hiệu lực thuộc phạm vi báo cáo.
- Khi kết quả đến muộn hoặc được sửa hồi tố, chỉ điều chỉnh trạng thái đăng ký nếu có quyết định học vụ tương ứng; lưu căn cứ và thời điểm.
- Không viết lại âm thầm bản sĩ số đã chốt khi kết quả phúc khảo hoặc công nhận làm thay đổi điều kiện xét đăng ký.

Báo cáo cần phân biệt “số người hoàn thành học phần” với “số người học tại lớp”. Hai tập này có thể khác nhau đáng kể.

## 8. Đối soát và tiêu chí chấp nhận nghiệp vụ

### 8.1. Các bất biến cần kiểm tra

Với phạm vi và `(T, D)` cố định:
1. Mỗi lần đăng ký đã tồn tại có đúng một trạng thái thuộc từ điển được báo cáo.
2. Tổng số lần đăng ký theo trạng thái bằng số lần đăng ký trong tập nền.
3. Số người học CONFIRMED không lớn hơn số lần đăng ký CONFIRMED.
4. Trong ví dụ MH, mỗi người chỉ có tối đa một đăng ký CONFIRMED ở cùng lớp.
5. Chỗ dùng không vượt sức chứa có hiệu lực, trừ ngoại lệ được nhận diện rõ.
6. Các lần đăng ký chưa được tạo tại `T` không xuất hiện trong tổng.
7. Lần đăng ký có trạng thái kết thúc không biến mất khỏi báo cáo lịch sử hồ sơ chỉ vì không còn trong danh sách học.
8. Cùng tham số và cùng phiên bản dữ liệu đã chốt phải tái lập được cùng kết quả.

Nếu cơ sở cho phép ngoại lệ, báo cáo phải biểu diễn ngoại lệ thay vì tự áp đặt bất biến không còn đúng. Ví dụ, sức chứa toàn lớp và sức chứa từng nhóm thực hành có thể là hai ràng buộc riêng.

### 8.2. Đối soát biến động

Có thể giải thích thay đổi sĩ số có hiệu lực giữa hai mốc:

```text
Sĩ số cuối kỳ quan sát
= Sĩ số đầu kỳ quan sát
+ số người vào tập có hiệu lực
- số người ra khỏi tập có hiệu lực
```

Công thức này áp dụng cho biến động thành viên của cùng một tập, cùng phạm vi và cùng cách xử lý dữ liệu. Nếu một người vào rồi ra trong khoảng quan sát, phải ghi cả hai chuyển động. Nếu có hiệu chỉnh hồi tố hoặc thay đổi phạm vi lớp, phải tách riêng ảnh hưởng thay vì gộp với đăng ký mới.

Trong ví dụ, từ 10:00 đến 10:30:
- Đầu khoảng có SV01, SV03, SV04.
- SV01 ra khỏi tập lúc 10:15.
- SV02 vào tập lúc 10:20.
- Cuối khoảng vẫn có 3 người, nhưng không phải cùng danh sách.

### 8.3. Các kiểm thử chấp nhận tiêu biểu

| Tình huống | Kết quả mong đợi |
|---|---|
| Xem đúng 09:20 khi R01 được xác nhận | R01 chỉ thuộc CONFIRMED, không còn ở PENDING |
| Xem 09:00 với D = 12:00 | Chỉ có 4 lần đăng ký; không tính R03, R06, R07 |
| Xem 10:00 trước/sau khi nhận quyết định R05 | Thay đổi PENDING/REJECTED, không thay đổi tổng hồ sơ và sĩ số CONFIRMED |
| R02 đã hủy, R07 đã xác nhận ở 10:30 | Hai hồ sơ lịch sử; SV02 chỉ chiếm một chỗ |
| Thêm một lần thi cho R03 | Sĩ số và số lần đăng ký không tăng |
| Nối thêm các buổi học của lớp | Không nhân số đăng ký theo số buổi |
| Một đăng ký có hai trạng thái cùng hiệu lực | Báo lỗi dữ liệu, không chọn ngẫu nhiên |
| Sức chứa được tăng vào ngày sau | Không dùng sức chứa mới để sửa chỗ còn lại của mốc trước |
| Mở bản báo cáo đã chốt sau khi nhận dữ liệu muộn | Bản chốt giữ nguyên; bản hiệu chỉnh có phiên bản và chênh lệch riêng |

## 9. Thiết kế đầu ra để người dùng đọc đúng số liệu

Đầu báo cáo nên hiển thị:
- Cơ sở, kỳ học, học phần và lớp học phần.
- Mốc hiệu lực `T`, hạn dữ liệu `D`, múi giờ và thời điểm chạy.
- Loại báo cáo: hiện tại, lịch sử theo dữ liệu đã biết hay lịch sử hiệu chỉnh.
- Phiên bản định nghĩa chỉ tiêu, chính sách và trạng thái chốt/nháp.

Phần tổng hợp nên tách riêng:
- Sĩ số có hiệu lực.
- Chờ xử lý, danh sách chờ, từ chối, hủy và rút.
- Sức chứa có hiệu lực, chỗ dùng, chỗ còn lại và trường hợp vượt sức chứa.

Từ số tổng phải mở được danh sách các lần đăng ký tương ứng, kèm người học, trạng thái, thời điểm hiệu lực và mã lý do phù hợp. Chi tiết chỉ hiển thị thông tin cần cho vai trò đang sử dụng; một báo cáo sĩ số không có lý do mặc định để lộ điểm thi, toàn bộ hồ sơ thanh toán hoặc giấy tờ cá nhân.

Nếu số liệu đang trễ, cần chỉ rõ hạn dữ liệu đã tiếp nhận thay vì chỉ ghi “cập nhật hôm nay”. Nếu thiếu sự kiện hoặc ánh xạ trạng thái chưa hoàn tất, báo cáo phải nêu giới hạn, không biến trạng thái chưa biết thành CANCELLED hay âm thầm loại khỏi mẫu số.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gọi mọi hồ sơ được tạo là người đang học | PENDING, WAITLISTED và hồ sơ đã hủy làm tăng sĩ số và che chỗ còn lại | Chốt đơn vị và tập trạng thái được tính; xuất riêng tổng hồ sơ, người CONFIRMED và chỗ dùng |
| Dùng trạng thái mới nhất để dựng mọi ngày cũ | Người rút hôm nay bị loại cả khỏi danh sách trước khi rút | Chọn trạng thái trong khoảng hiệu lực chứa T, theo dữ liệu được biết tại D; thử đúng ranh giới chuyển đổi |
| Cộng số người duy nhất của từng trạng thái | Một người có hồ sơ cũ đã hủy và hồ sơ mới có hiệu lực bị tính thành hai người | Tính người duy nhất trên đúng tập cần trả lời; tổng các nhóm chỉ cộng được khi các tập người thực sự rời nhau |
| Coi hủy và nhận người chờ là một sự kiện bắt buộc cùng lúc | Báo cáo tự lấp chỗ trống dù chưa có quyết định xác nhận | Chỉ nhận người chờ vào sĩ số khi có chuyển trạng thái hợp lệ, giữ khoảng trống giữa hai sự kiện nếu có |
| Đếm sau phép nối với lần thi, thanh toán hoặc buổi học | Một đăng ký thành nhiều dòng, tổng tăng dù danh sách nguồn không đổi | Giữ tập nền theo mã đăng ký; tổng hợp quan hệ con hoặc đối chiếu tồn tại trước khi đếm, kiểm cả hồ sơ không có dòng con |
| Che hai trạng thái chồng nhau bằng DISTINCT hoặc chọn dòng đầu | Lỗi nguồn bị biến thành kết quả có vẻ hợp lệ, không giải thích được trạng thái đã chọn | Chặn xác nhận phần số liệu bị lỗi, nêu mã đăng ký và giao chủ nguồn sửa bằng căn cứ; không âm thầm thay mẫu số |
| Ghi đè bản chốt khi nhận dữ liệu muộn hoặc thay sức chứa | Không tái dựng được quyết định học vụ đã dùng bản trước; chỗ còn lại lịch sử bị thay sai | Giữ bản nguồn, T/D và chính sách của bản chốt; lập bản hiệu chỉnh có chênh lệch và quan hệ thay thế theo quy trình |

## Bài thực hành

Bốn bài sau là bốn hồ sơ hoặc bộ kiểm thử độc lập. Chỉ dùng dữ kiện của từng bài; các mã trạng thái theo từ điển mục 3 nhưng phạm vi và chính sách được xác định riêng, không cộng dữ liệu với tình huống Minh Hải.

### Bài 1. Đếm đúng ba đơn vị ở một mốc cố định

Cơ sở An Bình, kỳ HK1-2027, lớp HP-A01, chính sách AB-DK-v1: chỉ CONFIRMED chiếm chỗ, tối đa một CONFIRMED cho một người, sức chứa 3. T = 15/09/2027 09:00, D = 10:00 cùng ngày, giờ cơ sở UTC+07:00. Năm hồ sơ dưới đây đều đã tồn tại, trạng thái đã xác minh đúng ở cặp T/D; không có nguồn thiếu hoặc giữ chỗ.

| Hồ sơ | Người học | Trạng thái |
|---|---|---|
| A1 | U1 | CONFIRMED |
| A2 | U2 | CANCELLED |
| A3 | U2 | PENDING |
| A4 | U3 | WAITLISTED |
| A5 | U4 | CONFIRMED |

Lập đầu ra gồm tổng lần đăng ký, phân bố trạng thái, số người từng đăng ký, tập người đang học, chỗ dùng và chỗ còn lại. Giải thích vì sao không được báo “5 người trong lớp”.

### Bài 2. Biên hiệu lực và hồ sơ chưa tồn tại

Bộ độc lập tại cơ sở Bình Minh, lớp HP-B02, kỳ HK1-2027, chính sách BM-v2 chỉ CONFIRMED chiếm chỗ, sức chứa 2. Cùng ngày 16/09/2027, giờ cơ sở UTC+07:00, B1/U11 có PENDING trong [08:00, 09:00), CONFIRMED trong [09:00, 10:00), WITHDRAWN từ 10:00. B2/U12 chỉ được tạo lúc 10:05 và ở PENDING từ đó. Mọi sự kiện được biết ngay khi có hiệu lực; dùng D = 12:00, không có dữ liệu khác.

Lập ba hàng tại T = 08:59, 09:00 và 10:00: tập hồ sơ đã tồn tại, trạng thái, người có hiệu lực, chỗ dùng và chỗ còn lại. Nêu tiêu chí kiểm thử ngăn B1 bị đếm hai lần tại đúng 10:00 và ngăn B2 xuất hiện sớm.

### Bài 3. Bản chốt và bản hiệu chỉnh

Ca độc lập của cơ sở Cửu Long, lớp HP-C03, kỳ HK1-2027: CL-v1 chỉ CONFIRMED chiếm chỗ, sức chứa 3; mọi giờ thuộc 17/09/2027 UTC+07:00. C1/U21 CONFIRMED từ 08:00; quyết định rút có hiệu lực 10:00 nhưng nguồn báo cáo chỉ tiếp nhận lúc 11:00. C2/U22 CONFIRMED từ 09:00 và được nguồn biết ngay. Không có hồ sơ hay sự kiện khác.

Bản BC-C1 đã được xác nhận với T = 10:30, D = 10:30. Lúc 12:00, người phụ trách cho phép lập bản hiệu chỉnh với cùng T và D = 12:00. Tính hai bản, chênh lệch trạng thái, thành viên, chỗ dùng/còn lại; chỉ rõ phần bản cũ cần giữ và phần bản mới phải công bố. Không tự sửa thời điểm rút thành 11:00 để làm hai bản giống nhau.

### Bài 4. Thiết kế đối soát trước bàn giao

Bộ KT-D04 độc lập tại cơ sở Đông Hải, lớp HP-D04, kỳ HK1-2027 dùng DH-v3, chỉ CONFIRMED chiếm chỗ, sức chứa 2. T = 18/09/2027 10:00, D = 12:00 UTC+07:00. Ba hồ sơ đã xác minh: D1/U31 CONFIRMED, D2/U32 WAITLISTED, D3/U33 CANCELLED. D1 có hai dòng lần thi, D2 có ba dòng lần thi, D3 chưa có lần thi. Lớp có hai buổi học; không hồ sơ nào khác.

Một truy vấn nối trong với lần thi rồi nối với buổi học trả ra 10 dòng và làm mất D3. Hãy chỉ ra tập nền và đầu ra đúng; thiết kế tối thiểu bốn tiêu chí Given–When–Then phủ phép nối, trạng thái lỗi chồng khoảng, tái lập bản chốt và quyền xem chi tiết. Không chọn ngẫu nhiên một trạng thái hoặc dùng số dòng lần thi làm sĩ số.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Có 5 lần đăng ký: CONFIRMED 2, CANCELLED 1, PENDING 1, WAITLISTED 1; REJECTED và WITHDRAWN đều 0. Có 4 người từng đăng ký vì U2 có hai hồ sơ, nhưng tập người đang học chỉ {U1, U4}. Chỗ dùng 2, còn 1. Đếm 5 dòng thành 5 người vừa trùng U2 vừa trộn trạng thái không có hiệu lực với danh sách học.
2. **Bài 2:**

   | T | Hồ sơ đã tồn tại và trạng thái | Người có hiệu lực | Chỗ dùng / còn |
   |---|---|---|---|
   | 08:59 | B1 PENDING | Không có | 0 / 2 |
   | 09:00 | B1 CONFIRMED | U11 | 1 / 1 |
   | 10:00 | B1 WITHDRAWN | Không có | 0 / 2 |

   Cả ba hàng chỉ có một hồ sơ B1; B2 chưa tồn tại trước 10:05 nên không thuộc mẫu số. Given hai khoảng CONFIRMED/WITHDRAWN tiếp giáp 10:00, When chọn T = 10:00, Then chỉ WITHDRAWN chứa T theo khoảng nửa mở. Given B2 tạo 10:05, When xem T = 10:00 dù D = 12:00, Then không chọn B2; biết sự kiện về sau không biến hồ sơ thành đã tồn tại sớm.
3. **Bài 3:** BC-C1 theo D = 10:30 có CONFIRMED 2, WITHDRAWN 0, tập {U21, U22}, dùng 2, còn 1. Bản BC-C2 theo D = 12:00 có CONFIRMED 1, WITHDRAWN 1, tập có hiệu lực {U22}, dùng 1, còn 2; các trạng thái khác bằng 0 trong cả hai bản. Tổng hồ sơ luôn 2. Chênh lệch đến từ một quyết định của C1, hiệu lực 10:00, nhận 11:00: giảm một CONFIRMED và tăng một WITHDRAWN, không phải tạo đăng ký mới. Giữ nguyên BC-C1, bộ tham số, nguồn và dấu xác nhận của nó; BC-C2 lưu quyền lập hiệu chỉnh, D mới, nguồn quyết định và quan hệ với BC-C1. Không lấy D mới nhưng giữ nhãn cũ, cũng không sửa ngày hiệu lực để che dữ liệu muộn.
4. **Bài 4:** Tập nền gồm đúng D1, D2, D3; tổng 3 hồ sơ, CONFIRMED 1, WAITLISTED 1, CANCELLED 1, các trạng thái khác 0. Người có hiệu lực là U31; chỗ dùng 1, còn 1. Có 3 người từng đăng ký. Mười dòng của truy vấn là (2 + 3) × 2; chúng vừa nhân quan hệ con vừa loại hồ sơ không có lần thi. Tổng hợp quan hệ con riêng, hoặc dùng phép kiểm tra tồn tại đúng mục đích, rồi đối chiếu lại tập nền trước đếm. Bốn tiêu chí mẫu:
   - **Given** ba hồ sơ đúng và quan hệ con như đề, **When** tăng số lần thi hoặc buổi học nhưng không đổi đăng ký, **Then** tổng hồ sơ vẫn 3, sĩ số vẫn 1, D3 vẫn có trong lịch sử.
   - **Given** D1 có hai trạng thái chồng hiệu lực ở cùng T/D, **When** kiểm tra trước xác nhận, **Then** báo mã lỗi và D1, không xác nhận phần số liệu bị ảnh hưởng bằng một dòng chọn tùy ý.
   - **Given** bản chốt giữ cùng T/D, nguồn và DH-v3, **When** người dùng mở lại, **Then** tái lập đúng ba trạng thái cũ, không nối ngầm trạng thái hoặc sức chứa mới.
   - **Given** giảng viên được xem danh sách lớp nhưng không có nhiệm vụ xử lý điểm/tài chính, **When** mở chi tiết từ số tổng, **Then** chỉ thấy thông tin đăng ký cần thiết đã được cấp quyền, không nhận toàn bộ lần thi, thanh toán hay giấy tờ của người học.

</details>

## Câu hỏi tự kiểm tra

Dùng đúng tình huống Học viện Minh Hải, không bổ sung sự kiện:

1. Tại `T = 09:45`, dùng `D = 12:00`, có bao nhiêu lần đăng ký theo từng trạng thái? Bao nhiêu người học có hiệu lực?
2. Nếu cùng `T = 09:45` nhưng chỉ dùng dữ liệu nhận đến `D = 09:45`, chỉ tiêu nào thay đổi?
3. Vì sao không được báo cáo 7 người đang học ở 10:30?
4. Từ 10:00 đến 10:30, sĩ số không đổi có đủ để kết luận không có biến động đăng ký không?
5. Một phép nối thêm hai lần thi của R03 làm CONFIRMED tăng từ 3 lên 4. Cần sửa định nghĩa sĩ số hay sửa cách chọn dữ liệu?
6. Một quyết định công nhận CSDL101 cho SV07 được nhập sau đó nhưng SV07 không có đăng ký lớp này. Có thêm SV07 vào sĩ số không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. 09:45 với dữ liệu đến 12:00: CONFIRMED = 3 (R01, R03, R04), WAITLISTED = 1 (R06), REJECTED = 1 (R05), CANCELLED = 1 (R02); PENDING và WITHDRAWN đều bằng 0. Tổng 6 lần đăng ký, 3 người học có hiệu lực. R07 chưa tồn tại.
2. Với D = 09:45, R05 vẫn là PENDING: PENDING = 1, REJECTED = 0. Các số còn lại không đổi.
3. Có 7 hồ sơ nhưng chỉ 6 người từng đăng ký, trong đó chỉ 3 người thuộc tập CONFIRMED tại 10:30.
4. Không. SV01 rút, SV02 vào lại; danh sách đổi dù tổng vẫn bằng 3.
5. Sửa cách giữ đúng hạt dữ liệu khi nối quan hệ một-nhiều. Lần thi không tạo thêm người hay lần đăng ký.
6. Không. Hoàn thành/công nhận học phần không tự tạo lượt tham gia lớp học phần.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Phạm vi ghi đủ cơ sở, kỳ, học phần và lớp học phần, không nhầm lớp hành chính hoặc nhóm thực hành.
- [ ] Mỗi chỉ tiêu nêu rõ đơn vị đếm, tập trạng thái và quy tắc chiếm chỗ đã được xác nhận.
- [ ] T, D, múi giờ, phiên bản chính sách và bản nguồn đều được ghi lại để tái lập.
- [ ] Hồ sơ tạo sau T không xuất hiện sớm, dù nguồn đã biết nó tại D muộn hơn.
- [ ] Mỗi lần đăng ký có đúng một trạng thái tại cặp T/D; khoảng chuyển tiếp không chồng hoặc mất trạng thái.
- [ ] Tổng theo trạng thái khớp tập nền và truy xuống được đúng danh sách chi tiết.
- [ ] Hủy/đăng ký lại, chuyển lớp và học lại không làm cộng trùng người hoặc xóa lịch sử hồ sơ.
- [ ] Phép nối với lần thi, học phí, buổi học và nhóm thực hành không làm đổi hạt đếm.
- [ ] Danh sách chờ chỉ vào sĩ số sau quyết định xác nhận; báo cáo không bị dùng thay cơ chế khóa suất cuối.
- [ ] Sức chứa và ngoại lệ được lấy đúng hiệu lực tại T; kết quả thiếu căn cứ hoặc vượt chỗ có cảnh báo xử lý.
- [ ] Bản đã chốt giữ nguyên; hiệu chỉnh có phiên bản, lý do và chênh lệch thành viên, không chỉ tổng.
- [ ] Vai trò nhận báo cáo chỉ xem chi tiết cần thiết, không tự được cấp toàn bộ dữ liệu điểm hoặc thanh toán.

## Kết luận

Một con số sĩ số đáng tin cậy luôn gắn với **đơn vị đếm, lớp học phần, trạng thái, thời điểm hiệu lực, hạn dữ liệu và phiên bản quy tắc**. Điều quan trọng không phải chọn một công thức đếm duy nhất cho mọi báo cáo, mà là trả lời đúng câu hỏi học vụ và giải thích được từng người có mặt hoặc không có mặt trong kết quả.

## Tài liệu tham khảo

Những nguồn dưới đây hỗ trợ tra cứu khung đào tạo, mô hình trao đổi danh sách lớp và nguồn gốc dữ liệu; không xác lập các mã trạng thái hoặc cách chiếm chỗ giả định của MH thành quy định chung. Khi triển khai, cần đối chiếu hiệu lực, chuyển tiếp và quy chế của cơ sở cho đúng khóa, chương trình và thời điểm.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra khung tổ chức đào tạo và quy định của cơ sở để xác định căn cứ đăng ký, học lại, công nhận kết quả trước khi định nghĩa chỉ tiêu lớp; không suy ra công thức sĩ số từ tên trạng thái riêng của bài. [Hồ sơ văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **1EdTech, OneRoster 1.2 Rostering Service, mục The Data Model và Enrollment Class.** Tra quan hệ giữa người dùng, lớp, học phần và bản ghi tham gia để xây ánh xạ dữ liệu và giữ đúng đơn vị đếm. Đây là chuẩn trao đổi danh sách chủ yếu cho K–12, không phải bộ trạng thái học vụ hoặc mô hình lịch sử hai trục thời gian bắt buộc cho đại học Việt Nam. [Đặc tả chính thức](https://standards.1edtech.org/oneroster/specifications/standards/v1p2/services/rostering/im).
3. **W3C, PROV-Overview.** Tra mô hình nguồn gốc dữ liệu, hoạt động tạo dữ liệu, tác nhân chịu trách nhiệm, quan hệ phiên bản và dẫn xuất để thiết kế dấu vết của bản báo cáo chốt và bản hiệu chỉnh; không dùng PROV thay quy tắc học vụ. [Tổng quan của W3C](https://www.w3.org/TR/prov-overview/).
