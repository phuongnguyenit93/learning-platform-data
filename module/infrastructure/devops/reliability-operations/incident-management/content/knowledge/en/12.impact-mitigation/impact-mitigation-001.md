# Phân biệt giảm thiểu tạm thời với sửa lỗi lâu dài

Trong quản lý sự cố dịch vụ (Incident Management), mục tiêu trước mắt là **giảm thiểu tác động lên người dùng và khôi phục khả năng cung cấp dịch vụ an toàn**. Việc tìm ra và loại bỏ nguyên nhân sâu xa vẫn cần thiết, nhưng thường không phải điều kiện để bắt đầu giảm thiểu thiệt hại. Phân biệt hai loại công việc này giúp đội ứng trực chọn hành động đúng thời điểm, tránh kéo dài thời gian gián đoạn vì mải tìm lời giải hoàn hảo hoặc tuyên bố sự cố đã xử lý dứt điểm khi chỉ mới che được triệu chứng.

Sau bài học, người học có thể:

- Giải thích được **giảm thiểu tạm thời** (*temporary mitigation/workaround*), **khôi phục dịch vụ** (*recovery*) và **sửa lỗi lâu dài** (*permanent fix*) khác nhau ở mục tiêu, bằng chứng và rủi ro còn lại.
- Chọn một biện pháp giảm thiểu phù hợp với mức độ ảnh hưởng, tính an toàn và khả năng hoàn tác.
- Đặt tiêu chí kiểm chứng dịch vụ đã khôi phục, kể cả tính đúng đắn của dữ liệu và giao dịch.
- Chuyển biện pháp tình thế thành công việc kỹ thuật có người chịu trách nhiệm, điều kiện hoàn tất và thời hạn xem xét.

## 1. Ba khái niệm thường bị nhầm lẫn

### Giảm thiểu tạm thời: hạn chế tổn thất ngay trong sự cố

**Giảm thiểu** là hành động làm giảm phạm vi, cường độ hoặc thời gian ảnh hưởng của sự cố. Biện pháp này có thể xử lý một triệu chứng, cô lập thành phần lỗi hoặc chuyển lưu lượng sang đường hoạt động khác; **không nhất thiết loại bỏ nguyên nhân gốc**.

Ví dụ:

- Tắt tạm một tính năng không thiết yếu bằng *feature flag* để luồng thanh toán chính tiếp tục hoạt động.
- Quay lại phiên bản triển khai ổn định trước đó (*rollback*) khi lỗi xuất hiện ngay sau một đợt phát hành.
- Giới hạn lưu lượng, số công việc chạy đồng thời hoặc áp dụng cơ chế *load shedding* để tránh hệ thống quá tải dây chuyền.
- Chuyển sang vùng phục vụ dự phòng (*failover*) sau khi xác minh dữ liệu và tuyến phụ có thể tiếp nhận yêu cầu.
- Tạm đưa tác vụ không gấp vào hàng đợi có giới hạn, với thông báo rõ ràng rằng quá trình xử lý sẽ chậm.

Các biện pháp này đều có **đổi chác**: tắt tính năng làm giảm trải nghiệm; giới hạn lưu lượng có thể từ chối yêu cầu; failover có nguy cơ sai lệch dữ liệu; thêm tài nguyên có thể chỉ kéo dài thời gian trước khi lỗi tái phát. Vì vậy, giảm thiểu cần kèm người chịu trách nhiệm, cách đo hiệu quả và kế hoạch kết thúc.

### Khôi phục: trạng thái dịch vụ đã được kiểm chứng

**Khôi phục** là kết quả được xác nhận bằng tín hiệu vận hành và trải nghiệm thực tế, không đơn thuần là việc đã chạy thành công một lệnh. Ví dụ, tỉ lệ lỗi API giảm sau rollback là tín hiệu tốt, nhưng vẫn phải kiểm tra giao dịch bị treo, hàng đợi chưa xử lý, dữ liệu ghi trùng và các luồng người dùng quan trọng.

Khôi phục có thể đạt được **nhờ biện pháp tạm thời**. Khi đó, sự cố vận hành có thể được chuyển sang giai đoạn theo dõi hoặc kết thúc theo quy trình của tổ chức, trong khi rủi ro tái phát và công việc sửa lỗi vẫn còn mở.

### Sửa lỗi lâu dài: xử lý cơ chế gây sự cố và khả năng tái diễn

**Sửa lỗi lâu dài** giải quyết nguyên nhân kỹ thuật đã được xác minh và/hoặc bổ sung các lớp bảo vệ cần thiết để cùng kiểu sự cố không tiếp tục gây tác động tương tự. Công việc có thể là sửa mã nguồn, điều chỉnh cấu hình, thiết kế lại luồng phụ thuộc, thay đổi vận hành hoặc bổ sung kiểm thử, cảnh báo, giới hạn an toàn.

Một bản vá nhỏ vẫn có thể là sửa lỗi lâu dài nếu nó thực sự giải quyết nguyên nhân và được kiểm chứng. Ngược lại, một thay đổi mã nguồn triển khai rất nhanh vẫn chỉ là *workaround* nếu nó che triệu chứng, phụ thuộc thao tác thủ công hoặc để nguyên cơ chế gây lỗi.

> **Quy tắc phân loại:** Đừng dựa vào công cụ được dùng (rollback, hotfix, tăng tài nguyên hay đổi cấu hình). Hãy hỏi: **hành động này có giải quyết nguyên nhân đã chứng minh, tồn tại an toàn trong vận hành thường ngày và được kiểm chứng để ngăn tái diễn không?**

## 2. So sánh hai loại hành động

| Tiêu chí | Giảm thiểu tạm thời | Sửa lỗi lâu dài |
|---|---|---|
| Câu hỏi trung tâm | “Làm gì an toàn nhất để giảm tác động **ngay bây giờ**?” | “Điều gì gây lỗi và thay đổi nào khiến sự cố khó tái diễn?” |
| Mục tiêu | Giảm lỗi, giảm phạm vi ảnh hưởng, phục hồi chức năng trọng yếu | Loại bỏ hoặc kiểm soát cơ chế lỗi và các yếu tố góp phần |
| Thời điểm | Ưu tiên khi tác động vẫn đang diễn ra | Thường sau khi ổn định; có thể nghiên cứu song song nếu đủ nhân lực |
| Ví dụ | Rollback, tắt feature flag, rate limit, chuyển vùng, xử lý suy giảm có chủ đích | Sửa rò rỉ kết nối, cải tiến timeout/retry, phân tách phụ thuộc, bổ sung giới hạn tải và kiểm thử |
| Tiêu chí thành công | Chỉ số người dùng và dịch vụ phục hồi; không phát sinh tổn hại lớn hơn | Nguyên nhân được giải quyết, vượt kiểm thử liên quan, triển khai an toàn và được theo dõi sau phát hành |
| Rủi ro tồn dư | Nguyên nhân có thể chưa được sửa; workaround có giới hạn và chi phí | Thay đổi mới có rủi ro hồi quy; phải kiểm soát bằng thử nghiệm và triển khai từng bước |
| Theo dõi | Nhật ký sự cố, người trực, thời điểm đánh giá lại, điều kiện hoàn tác | Ticket theo dõi, chủ sở hữu kỹ thuật, tiêu chí nghiệm thu, cập nhật runbook và postmortem |

**Một sự cố có thể cần nhiều biện pháp giảm thiểu nhưng chỉ một số sửa lỗi lâu dài.** Hai loại công việc cũng có thể chồng lấn: rollback một bản phát hành lỗi vừa giảm tác động vừa loại bỏ phiên bản lỗi khỏi môi trường hiện tại, nhưng vẫn cần sửa và kiểm tra bản phát hành trước khi đưa lại vào sử dụng.

## 3. Chọn biện pháp theo ưu tiên quản lý sự cố

Khi dịch vụ đang suy giảm, đội ứng trực cần cân bằng **thời gian giảm tác động** và **rủi ro của chính hành động khắc phục**. Một phương án nhanh nhưng có khả năng mất dữ liệu, tính phí trùng hoặc làm tăng phạm vi ảnh hưởng không phải phương án tốt.

### Quy trình ra quyết định

```mermaid
flowchart TD
    A["Phát hiện và đánh giá tác động"] --> B{"Dịch vụ đang gây ảnh hưởng đáng kể?"}
    B -->|Có| C["Chọn biện pháp giảm thiểu an toàn, có thể kiểm chứng"]
    B -->|Không| H["Điều tra, ưu tiên theo mức rủi ro"]
    C --> D["Triển khai có người phụ trách và đường hoàn tác"]
    D --> E{"Dịch vụ phục hồi và dữ liệu an toàn?"}
    E -->|Chưa| F["Hoàn tác hoặc đổi phương án"]
    F --> C
    E -->|Có| G["Theo dõi ổn định, cập nhật truyền thông"]
    G --> H
    H --> I["Xác minh nguyên nhân và sửa lỗi lâu dài"]
    I --> J["Kiểm thử, triển khai dần, đo kết quả"]
    J --> K["Gỡ workaround, đóng công việc và cải tiến runbook"]
```

**Bước 1 — Xác định tác động thực tế.** Xác nhận người dùng/khách hàng nào bị ảnh hưởng, chức năng thiết yếu nào hỏng, phạm vi theo vùng hoặc nhóm khách hàng, thời điểm bắt đầu và mức nghiêm trọng theo thang phân cấp của tổ chức. Dùng các tín hiệu như tỉ lệ lỗi, độ trễ, thông lượng, số giao dịch thành công, hàng đợi chờ và phản ánh từ hỗ trợ khách hàng. Không suy từ một cảnh báo đơn lẻ rằng toàn bộ dịch vụ đã ngừng.

**Bước 2 — Liệt kê vài phương án có thể thực hiện.** Với mỗi phương án, hỏi:

1. Mất bao lâu để giảm tác động, và cần quyền/thao tác nào?
2. Có **hoàn tác an toàn** được không? Điều gì kích hoạt hoàn tác?
3. Rủi ro đến tính toàn vẹn dữ liệu, bảo mật, giao dịch hoặc phụ thuộc hạ nguồn là gì?
4. Có làm tăng *blast radius* — phạm vi chịu ảnh hưởng — hay đẩy tải sang thành phần khác không?
5. Đo thành công bằng tín hiệu nào, theo dõi trong bao lâu và ai quyết định tiếp tục?

**Bước 3 — Chọn và phối hợp có kiểm soát.** *Incident Commander* (IC) điều phối ưu tiên, quyết định và mốc cập nhật. Người phụ trách kỹ thuật thực hiện thay đổi, ghi thời điểm, cấu hình/phiên bản trước và sau, kết quả quan sát; người phụ trách truyền thông cập nhật cho các bên liên quan. Tổ chức có thể phân vai khác nhau, nhưng luôn cần chỉ rõ **ai ra quyết định, ai thao tác và ai xác minh**. Hạn chế nhiều người cùng sửa một thành phần không qua phối hợp.

**Bước 4 — Xác minh phục hồi và kiểm tra tác dụng phụ.** So sánh số liệu trước/sau trên cùng phạm vi, xác minh bằng yêu cầu thử nghiệm hoặc luồng người dùng thật, kiểm tra lỗi tồn đọng và quan sát trong một cửa sổ ổn định phù hợp. Nếu không cải thiện hoặc gây lỗi mới, áp dụng phương án hoàn tác đã định.

**Bước 5 — Tách cuộc điều tra chuyên sâu khỏi ứng cứu khẩn cấp.** Sau khi tác động được kiểm soát, bảo toàn log, trace, mốc thời gian và thay đổi liên quan để tìm nguyên nhân. Có thể bắt đầu điều tra ngay trong sự cố nếu đủ người, nhưng không nên trì hoãn một biện pháp an toàn có khả năng phục hồi dịch vụ chỉ vì chưa đủ bằng chứng về nguyên nhân gốc.

### Giới hạn an toàn

Không đánh đổi tính toàn vẹn dữ liệu, xác thực, phân quyền hay các kiểm soát bảo vệ quan trọng lấy một chỉ số “xanh” trên dashboard. Không tắt cảnh báo để biến sự cố thành “đã hết lỗi”. Nếu buộc phải suy giảm một phần dịch vụ, cần công bố phạm vi suy giảm và có kế hoạch khôi phục đầy đủ. Trong hệ thống giao dịch, thanh toán hay dữ liệu nhạy cảm, **xác nhận không mất/nhân đôi dữ liệu** quan trọng ngang với việc giảm lỗi HTTP.

## 4. Ví dụ xuyên suốt: API thanh toán hết kết nối cơ sở dữ liệu

Giả sử một phiên bản mới của dịch vụ *checkout* có lỗi không giải phóng kết nối cơ sở dữ liệu sau một nhánh xử lý thất bại. Khi lưu lượng tăng, connection pool cạn kiệt và nhiều yêu cầu đặt hàng không hoàn tất.

Các số liệu sau **chỉ dùng để minh họa**, không phải ngưỡng vận hành chuẩn cho mọi hệ thống.

| Mốc | Quan sát và quyết định | Ý nghĩa |
|---|---|---|
| 10:02 | Cảnh báo: tỉ lệ HTTP 5xx của checkout khoảng 18%, độ trễ p95 trên 8 giây, kết nối DB đang dùng chạm giới hạn | Xác nhận tác động người dùng và dữ kiện ban đầu; chưa vội khẳng định nguyên nhân |
| 10:07 | IC phân công một người kiểm tra phát hành gần nhất, một người xác minh an toàn dữ liệu và tính khả thi của rollback | Giảm thời gian ra quyết định nhưng vẫn giữ kiểm soát thay đổi |
| 10:10 | Rollback phiên bản checkout vừa phát hành; tạm hạn chế số tác vụ nền tranh chấp kết nối | **Giảm thiểu:** đưa tải về trạng thái phiên bản từng ổn định, giảm áp lực lên DB |
| 10:19 | Tỉ lệ 5xx giảm dưới 0,5%, p95 dưới 800 ms; đối soát các đơn chưa hoàn tất và theo dõi thêm 20 phút | **Xác minh khôi phục:** số liệu API tốt lên và giao dịch được kiểm tra |
| Sau ổn định | Tái hiện lỗi rò rỉ kết nối, sửa nhánh xử lý để luôn trả kết nối về pool; thêm kiểm thử tải và cảnh báo mức sử dụng pool | **Sửa lỗi lâu dài:** xử lý cơ chế lỗi và cải thiện khả năng phát hiện |
| Trước phát hành lại | Kiểm thử tình huống lỗi, tải kéo dài và đối soát giao dịch; canary theo từng nhóm lưu lượng với ngưỡng dừng rõ ràng | Xác minh bản sửa không tái gây cạn pool hoặc lỗi hồi quy |

Nếu chỉ tăng kích thước pool hoặc tăng số instance, lỗi rò rỉ kết nối có thể vẫn xảy ra; còn có nguy cơ làm cạn tổng số kết nối tối đa của database. Vì vậy đây nhiều khả năng chỉ là biện pháp kéo dài thời gian, cần đo tác động lên hạ tầng hạ nguồn. Rollback trong ví dụ cũng chưa đồng nghĩa đã sửa mã lỗi: khi phát hành lại tính năng, điều kiện gây sự cố có thể xuất hiện lần nữa.

### Một biện pháp có thể đổi loại theo bối cảnh

Xem xét hành động “tăng giới hạn connection pool”:

- Nếu chỉ tăng giới hạn để trì hoãn cạn kiệt do rò rỉ kết nối, đó là **giảm thiểu tạm thời**.
- Nếu điều tra xác định giới hạn cũ thấp hơn nhu cầu tải hợp lệ, giới hạn mới đã được kiểm thử theo sức chịu đựng của database, có cảnh báo và dự phòng năng lực phù hợp, thay đổi đó **có thể là một phần sửa lỗi lâu dài**.

Tính “tạm thời” hay “lâu dài” nằm ở **cơ chế lỗi được giải quyết và bằng chứng kiểm chứng**, không nằm ở tên lệnh hoặc độ lớn của thay đổi.

## 5. Chọn phương án trong những tình huống khác

| Tình huống | Giảm thiểu có thể cân nhắc | Sửa lỗi lâu dài cần đánh giá | Rủi ro phải kiểm tra |
|---|---|---|---|
| Phát hành mới làm tăng lỗi 5xx | Rollback hoặc tắt tính năng mới | Sửa lỗi đã tái hiện; bổ sung test và canary có điểm dừng | Tương thích schema, dữ liệu được ghi bởi phiên bản mới |
| Bên cung cấp thanh toán ngoài bị gián đoạn | Chuyển qua nhà cung cấp dự phòng đã kiểm thử hoặc tạm dừng xác nhận đơn với thông báo rõ | Thiết kế dự phòng, timeout, circuit breaker, cơ chế xử lý lại và đối soát | Trừ tiền hai lần, mất trạng thái giao dịch, thông báo sai cho người mua |
| Dịch vụ bị quá tải do lưu lượng tăng bất thường | Rate limit, load shedding, giảm chức năng không thiết yếu | Lập kế hoạch năng lực, tối ưu điểm nghẽn, autoscaling, kiểm thử tải | Lưu lượng dồn sang dịch vụ phụ thuộc, chặn nhầm khách hàng hợp lệ |
| Hàng đợi tác vụ tăng nhanh | Giới hạn tốc độ nhận, ưu tiên tác vụ quan trọng, tạm ngừng xử lý phụ | Sửa xử lý chậm/lỗi retry, bổ sung backpressure, dead-letter queue và quan sát độ trễ | Mất tác vụ, xử lý trùng, vượt thời hạn lưu giữ |
| Một vùng triển khai không khả dụng | Failover sang vùng dự phòng đã xác minh | Loại bỏ điểm lỗi đơn, tập dượt chuyển vùng, cải thiện khả năng chịu lỗi | Độ trễ sao chép, mất dữ liệu, năng lực vùng dự phòng |

Những phương án trên là **ứng viên**, không phải mệnh lệnh áp dụng. Mỗi hệ thống có ràng buộc riêng về độ nhất quán, trách nhiệm pháp lý, mức suy giảm chấp nhận được và khả năng hoàn tác.

## 6. Khi nào được nói “đã giảm tác động” hoặc “đã khắc phục hoàn toàn”?

Phân biệt ba cột mốc trong sổ sự cố:

1. **Mitigated — đã giảm thiểu:** xu hướng tác động giảm rõ rệt nhờ hành động đã ghi nhận, nhưng có thể còn chức năng suy giảm, hàng đợi tồn và rủi ro quay lại.
2. **Recovered/Resolved — dịch vụ đã khôi phục:** các luồng quan trọng hoạt động trong ngưỡng chấp nhận được, hệ thống giữ ổn định qua thời gian quan sát phù hợp và những hậu quả còn tồn đã được xử lý hoặc có kế hoạch được chấp nhận. Cách dùng nhãn `resolved` tùy quy trình tổ chức; phải nói rõ rủi ro còn mở.
3. **Permanent fix verified — sửa lỗi lâu dài đã kiểm chứng:** nguyên nhân/chế độ lỗi được xác minh; bản sửa đã qua kiểm thử liên quan, triển khai có kiểm soát và không còn cần workaround. Các hành động phòng ngừa liên quan được theo dõi đến khi hoàn tất.

Để xác nhận dịch vụ khôi phục, kiểm tra ít nhất bốn nhóm bằng chứng:

- **Độ sẵn sàng và hiệu năng:** tỉ lệ lỗi, độ trễ (ví dụ p95/p99), thông lượng, khả năng hoàn tất luồng người dùng chính; so sánh với SLI/SLO và đường nền phù hợp.
- **Công việc tồn:** kích thước và tuổi hàng đợi, backlog xử lý bù, tác vụ retry, yêu cầu hết hạn.
- **Tính đúng đắn:** kiểm tra đối soát, đơn hàng/giao dịch bị treo hoặc trùng, tính nhất quán dữ liệu, thông tin khách hàng nhìn thấy.
- **Độ ổn định và phụ thuộc:** tài nguyên, mức sử dụng pool, lỗi downstream, ảnh hưởng vùng khác; tiếp tục theo dõi đủ để phát hiện tái phát.

Không nên kết luận “đã xử lý dứt điểm” chỉ vì dashboard trở lại màu xanh, một instance được khởi động lại thành công, hoặc cảnh báo ngừng bắn.

## 7. Ghi lại workaround để không trở thành nợ vận hành vô thời hạn

Mỗi biện pháp giảm thiểu cần một bản ghi ngắn trong incident log hoặc runbook. Nó giúp người tiếp nhận ca trực biết hệ thống đang ở trạng thái khác bình thường, vì sao trạng thái đó tồn tại và phải làm gì khi tác động tái diễn.

Ví dụ mẫu **minh họa**, không phải cấu hình để chạy trực tiếp:

```yaml
incident: INC-EXAMPLE-001
service: checkout
kind: temporary_mitigation
action: "Rollback phiên bản checkout lỗi về phiên bản đã kiểm chứng"
decision_owner: "Incident Commander"
executor: "On-call checkout"
started_at: "10:10 (giờ địa phương, ghi kèm ngày thực tế)"
reason: "5xx tăng mạnh, connection pool cạn sau phát hành"
expected_effect: "Khôi phục tỉ lệ thanh toán thành công"
validation:
  - "Theo dõi tỉ lệ lỗi, p95 và kết nối DB"
  - "Đối soát đơn hàng treo/trùng; kiểm tra luồng checkout"
  - "Theo dõi độ ổn định trong cửa sổ đã thống nhất"
rollback_or_stop_condition:
  - "Lỗi tăng hoặc phát hiện sai lệch dữ liệu mới"
residual_risk: "Phiên bản lỗi chưa được sửa để phát hành lại"
review_time: "Tại bàn giao ca trực và khi bản sửa sẵn sàng"
follow_up: "Ticket sửa rò rỉ kết nối + kiểm thử tải"
```

Với trường hợp tắt feature flag, cần ghi **giá trị cũ, giá trị mới, nhóm người dùng chịu tác động và điều kiện bật lại**. Với failover, ghi vùng nguồn/đích, kiểm tra đồng bộ dữ liệu và điều kiện chuyển về. Nếu phát hiện workaround gây chi phí, rủi ro hoặc suy giảm kéo dài, phải chủ động đánh giá lại, không để mặc qua nhiều ca trực.

## 8. Chuyển từ ứng cứu sang sửa lỗi lâu dài

Sau khi dịch vụ ổn định, đội ngũ thực hiện điều tra và *postmortem không đổ lỗi* (*blameless postmortem*). Mục tiêu là hiểu **hệ thống và điều kiện dẫn tới sự cố**, không quy trách nhiệm cá nhân.

Một quy trình gọn:

1. **Dựng dòng thời gian dựa trên bằng chứng:** cảnh báo đầu tiên, thay đổi gần thời điểm lỗi, biểu hiện, quyết định ứng cứu, thời điểm giảm tác động, xác minh khôi phục.
2. **Tách triệu chứng, cơ chế lỗi và yếu tố góp phần:** chẳng hạn triệu chứng là HTTP 5xx; cơ chế lỗi là không trả kết nối về pool; yếu tố góp phần là thiếu kiểm thử đường thất bại và thiếu cảnh báo tài nguyên.
3. **Đặt giả thuyết và kiểm chứng:** dùng log, trace, metric, tái hiện trên môi trường kiểm soát; không biến sự trùng hợp thời gian thành kết luận chắc chắn.
4. **Thiết kế bản sửa và lớp phòng vệ:** sửa điều kiện phát sinh, bổ sung giới hạn/tự bảo vệ khi phụ thuộc lỗi, khả năng quan sát, kiểm thử đường biên và kịch bản rollback.
5. **Phát hành với tiêu chí dừng:** kiểm thử chức năng, hồi quy, tải, khả năng chịu lỗi; triển khai canary/rolling khi phù hợp, theo dõi tín hiệu người dùng và trạng thái dữ liệu.
6. **Đóng vòng lặp:** gỡ workaround khi an toàn, cập nhật runbook, diễn tập lại nếu cần; giao action item cho người phụ trách với tiêu chí nghiệm thu và mốc xem xét.

Một action item như “cải thiện độ ổn định database” quá mơ hồ. Có thể viết cụ thể hơn: “Bổ sung kiểm thử luồng checkout khi DB trả lỗi; xác nhận connection pool trở về mức nền sau 1.000 yêu cầu lỗi giả lập; người phụ trách: nhóm Checkout; nghiệm thu qua CI và quan sát canary.” Giá trị và kịch bản kiểm thử phải dựa trên đặc tính hệ thống thực tế.

**Giải pháp lâu dài không đồng nghĩa chỉ có một thay đổi mã nguồn.** Có thể cần nhiều biện pháp phối hợp: sửa lỗi, thêm *circuit breaker*, điều chỉnh timeout/retry có giới hạn, chuẩn hóa idempotency, phát hiện suy giảm sớm và luyện tập tình huống. Các hành động này giảm xác suất sự cố, giảm phạm vi ảnh hưởng hoặc rút ngắn thời gian khôi phục; không nên hứa “không bao giờ tái diễn”.

## 9. Sai lầm thường gặp và cách nhận ra

| Nhận định sai | Vì sao nguy hiểm | Cách làm phù hợp |
|---|---|---|
| “Rollback xong, lỗi đã được sửa tận gốc.” | Phiên bản lỗi có thể quay lại ở lần phát hành kế tiếp. | Tạo công việc sửa bản phát hành và kiểm chứng trước khi phát hành lại. |
| “Phải tìm đúng root cause rồi mới khôi phục.” | Người dùng chịu ảnh hưởng lâu hơn trong khi có phương án giảm thiểu an toàn. | Ưu tiên phương án có thể hoàn tác, đo được kết quả; điều tra sâu khi đã ổn định. |
| “Tăng tài nguyên là giải pháp bền vững.” | Có thể che lỗi rò rỉ, tăng chi phí hoặc làm quá tải database. | Xác minh điểm nghẽn và năng lực hạ nguồn trước khi coi tăng tài nguyên là bản sửa. |
| “Hết cảnh báo nghĩa là dữ liệu không còn vấn đề.” | Hàng đợi, đối soát và giao dịch trùng có thể chưa được xử lý. | Xác nhận luồng người dùng và tính đúng đắn nghiệp vụ bên cạnh metric hạ tầng. |
| “Workaround chạy được thì cứ để nguyên.” | Đội trực sau không biết giới hạn, chủ sở hữu hay khi nào gỡ. | Ghi sổ thay đổi, chỉ định owner, rủi ro, điều kiện gỡ và mốc đánh giá lại. |

## 10. Tự kiểm tra cách phân loại

**Tình huống A:** Một endpoint bị lỗi khi tính năng gợi ý sản phẩm mới được bật. Đội trực tắt feature flag, doanh thu qua luồng đặt hàng trở lại bình thường; lỗi mã nguồn chưa được sửa. **Phân loại:** giảm thiểu tạm thời và có thể đã khôi phục chức năng cốt lõi, **chưa** có sửa lỗi lâu dài. Cần theo dõi phạm vi tính năng bị tắt và tạo công việc sửa/kiểm thử trước khi bật lại.

**Tình huống B:** Sau postmortem, nhóm xác nhận retry không có giới hạn làm quá tải phụ thuộc khi nó chậm. Nhóm bổ sung exponential backoff có jitter, số lần thử tối đa, timeout và kiểm thử tình huống phụ thuộc suy giảm; triển khai canary thành công và gỡ giới hạn lưu lượng tình thế. **Phân loại:** một phần sửa lỗi lâu dài đã được kiểm chứng, với điều kiện các ràng buộc dữ liệu và ngưỡng tải thực tế đều đạt.

**Tình huống C:** Dịch vụ báo lỗi ít hơn vì đội trực tắt toàn bộ alert checkout, nhưng khách hàng vẫn không đặt hàng được. **Phân loại:** không phải giảm thiểu thành công; chỉ thay đổi khả năng quan sát. Cần khôi phục giám sát và đo lại tác động thực tế.

## Ghi nhớ

- **Giảm thiểu tạm thời** trả lời: *Giảm thiệt hại cho người dùng một cách an toàn ngay lúc này bằng cách nào?*
- **Khôi phục** trả lời: *Bằng chứng nào cho thấy dịch vụ và dữ liệu đã trở lại trạng thái chấp nhận được?*
- **Sửa lỗi lâu dài** trả lời: *Nguyên nhân/cơ chế lỗi nào đã được xử lý và điều gì chứng minh thay đổi đó bền vững?*

Trong thực hành Incident Command, hãy **ổn định dịch vụ, xác minh phục hồi, truyền thông rõ ràng, rồi đóng vòng lặp điều tra và cải tiến**. Một workaround được ghi chép, giám sát và gỡ đúng lúc là công cụ ứng cứu hữu ích; một workaround bị quên có thể trở thành nguồn của sự cố tiếp theo.
