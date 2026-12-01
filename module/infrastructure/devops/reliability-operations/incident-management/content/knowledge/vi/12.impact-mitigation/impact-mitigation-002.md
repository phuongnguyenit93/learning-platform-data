# Lựa chọn hành động dựa trên mức tác động và khả năng đảo ngược

Trong quản lý sự cố dịch vụ (*Incident Management*), lựa chọn hành động ứng cứu là quyết định trong điều kiện thiếu thông tin, chịu áp lực thời gian và có nguy cơ làm tình hình xấu hơn. **Mức tác động** cho biết cần hành động khẩn đến đâu; **khả năng đảo ngược** cho biết nếu giả thuyết sai hoặc biện pháp thất bại, đội ứng trực có thể đưa hệ thống trở lại trạng thái an toàn đến mức nào. Cần xem xét hai yếu tố này cùng nhau, bên cạnh rủi ro dữ liệu, thời gian can thiệp và bằng chứng hiệu quả.

Đây là nội dung của chương **Giảm thiểu tác động** trong module `DEVOPS_INCIDENT_MANAGEMENT`. Nó kết nối việc phát hiện và phân cấp sự cố, tổ chức *Incident Command*, giảm thiểu và xác nhận khôi phục, truyền thông khẩn cấp, cập nhật runbook, postmortem không đổ lỗi và diễn tập ứng phó.

**Sau bài học, bạn có thể:**

1. Ước lượng mức tác động hiện tại, xu hướng xấu đi và thiệt hại dự kiến nếu chưa can thiệp.
2. Đánh giá một phương án có thật sự đảo ngược được hay chỉ có thể hoàn tác phần cấu hình trong khi tác động nghiệp vụ đã xảy ra.
3. Dùng ma trận tác động × khả năng đảo ngược để sắp xếp ưu tiên, cùng những ngoại lệ cần xử lý khẩn cấp.
4. Chuẩn bị điều kiện thực hiện, ngưỡng dừng, kế hoạch hoàn tác và bằng chứng xác minh sau hành động.
5. Ghi nhận, giải thích và bàn giao quyết định cho các vai trò trong Incident Command.

## 1. Bắt đầu từ tác động lên người dùng và nghiệp vụ

Một cảnh báo CPU, một pod restart hoặc biểu đồ lỗi tăng **chưa đủ** để xác định độ nghiêm trọng. Việc phân cấp sự cố phải dựa trên mức ảnh hưởng thực tế hoặc nguy cơ sắp xảy ra, theo thang **SEV/Priority được tổ chức định nghĩa**. Không có một ngưỡng SEV1, SEV2 chung áp dụng cho mọi dịch vụ.

Nên ghi nhận các chiều tác động sau:

| Chiều đánh giá | Câu hỏi | Dấu hiệu có thể quan sát |
|---|---|---|
| **Phạm vi** | Bao nhiêu người dùng, vùng, tenant hoặc dịch vụ bị ảnh hưởng? | Tỉ lệ phiên/giao dịch lỗi, phân bố theo vùng và khách hàng |
| **Chức năng trọng yếu** | Người dùng có thực hiện được thao tác cốt lõi không? | Đăng nhập, đặt hàng, thanh toán, xuất dữ liệu, API chính |
| **Mức độ tổn hại** | Gián đoạn, chậm trễ hay sai lệch dữ liệu/tính tiền/bảo mật? | Giao dịch trùng, dữ liệu thiếu, phân quyền sai, yêu cầu không hoàn tất |
| **Độ kéo dài và xu hướng** | Tình trạng đang ổn định hay lan nhanh? | Error rate, p95/p99, tuổi backlog, tốc độ tiêu hao error budget |
| **Khả năng chịu đựng** | Còn bao lâu trước khi vượt giới hạn an toàn? | Dung lượng hàng đợi, thời hạn giao dịch, dung lượng lưu trữ, khả năng chịu tải dự phòng |
| **Phụ thuộc và lan truyền** | Lỗi có thể gây đổ vỡ dây chuyền? | DB cạn kết nối, retry storm, vùng dự phòng bị đẩy quá tải |

Đừng đồng nhất **mức tác động** với **số lượng người dùng**. Lỗi lộ dữ liệu của một nhóm rất nhỏ có thể nghiêm trọng hơn trễ gợi ý sản phẩm với nhiều người dùng. Cũng cần phân biệt **tác động đang xảy ra** và **rủi ro có thể xảy ra**: dữ liệu chưa mất nhưng một worker đang viết sai vào database là tình huống cần chặn thiệt hại rất sớm.

### Mức tác động thay đổi theo thời gian

Giả sử 2% yêu cầu xử lý lỗi, nhưng chúng là yêu cầu thanh toán không thể thử lại an toàn. Dù tỉ lệ lỗi tổng thể thấp, thiệt hại có thể tích lũy nhanh. Ngược lại, dịch vụ gợi ý sản phẩm chậm hơn 200 ms trong thời gian ngắn có thể được theo dõi thêm nếu các hành trình mua hàng không bị ảnh hưởng đáng kể.

Khi dữ liệu chưa đầy đủ, Incident Commander (IC) có thể đánh dấu mức phân cấp là **tạm thời**, nêu giả định và thời điểm đánh giá lại. **Thiếu chắc chắn không có nghĩa là chờ bị động**: có thể ưu tiên thu thập bằng chứng hoặc hành động phòng vệ có nguy cơ thấp trong khi tiếp tục xác minh tác động.

## 2. “Có thể rollback” chưa chắc “có thể đảo ngược”

**Khả năng đảo ngược** (*reversibility*) là mức độ có thể khôi phục trạng thái kỹ thuật **và hậu quả nghiệp vụ** sau một hành động. Nó phụ thuộc vào điều kiện hệ thống thực tế, không nằm sẵn trong tên thao tác.

Đánh giá ít nhất năm khía cạnh:

1. **Cấu hình/mã:** Có đưa lại flag, image, route hoặc cấu hình trước đó không? Phiên bản cũ có tương thích với schema và API hiện tại không?
2. **Dữ liệu và trạng thái:** Thay đổi đã ghi, xóa, nhân đôi, chuyển đổi dữ liệu hay kích hoạt tác vụ ngoài hệ thống chưa? Có thể đối soát và bù trừ được không?
3. **Tải và phụ thuộc:** Sau khi hoàn tác, lưu lượng có dồn trở lại gây lỗi lần nữa không? Hàng đợi, cache hoặc session có trạng thái khó quay lại không?
4. **Thời gian và quyền thực hiện:** Bao lâu để hoàn tác và ai có quyền thao tác? Lệnh quay lui đã được diễn tập trong điều kiện tương tự chưa?
5. **Khả năng xác minh:** Có biết hệ thống thực sự trở về trạng thái an toàn không, hay chỉ biết lệnh rollback trả mã thành công?

Để thực hành, có thể chia **khả năng đảo ngược** thành ba mức định tính:

| Mức | Đặc điểm | Ví dụ có điều kiện |
|---|---|---|
| **Cao** | Đường hoàn tác đã kiểm chứng, thời gian ngắn, ít hoặc không có trạng thái ngoại vi khó thu hồi | Tắt một tính năng chỉ đọc bằng feature flag, đổi cấu hình được lưu phiên bản |
| **Trung bình** | Hoàn tác được phần chính nhưng cần kiểm tra tương thích, xử lý backlog hoặc đồng bộ phụ thuộc | Rollback deployment có schema tương thích, giảm concurrency và chờ hàng đợi tiêu bớt |
| **Thấp** | Có thay đổi trạng thái khó phục hồi hoặc đường hoàn tác chưa kiểm chứng, tốn thời gian, có phụ thuộc bên ngoài | Migration xóa cột, xóa dữ liệu, ghi lại hàng loạt, chuyển tiền, failover có nguy cơ mất bản ghi |

Phân loại **theo tình huống cụ thể**. Rollback thường hữu ích, nhưng sau migration phá hủy schema hoặc sau khi phiên bản mới ghi dữ liệu theo định dạng không tương thích, rollback ứng dụng có thể làm dịch vụ lỗi nặng hơn. Một feature flag nhìn như dễ bật/tắt có thể vẫn khiến hàng nghìn giao dịch đã ghi theo logic mới cần đối soát.

### Phân biệt khả năng đảo ngược với khả năng phục hồi

- **Hoàn tác thao tác:** đưa cấu hình/phiên bản trở về giá trị trước đó.
- **Phục hồi dịch vụ:** xác minh các chức năng trọng yếu trở lại mức chấp nhận được.
- **Khôi phục dữ liệu/hậu quả nghiệp vụ:** đối soát, phục hồi từ bản sao hợp lệ hoặc xử lý bù các thay đổi đã xảy ra.

Ba điều này **không tự động xảy ra cùng lúc**. Chẳng hạn khôi phục bản sao database có thể làm mất các ghi hợp lệ mới phát sinh. Do đó “có backup” không đủ để kết luận một thao tác phá hủy dữ liệu là an toàn.

## 3. Ma trận tác động × khả năng đảo ngược

Ma trận dưới đây là **công cụ hỗ trợ quyết định**, không thay thế quy định phân cấp, an toàn thông tin hay quyền phê duyệt của tổ chức. Để đơn giản hóa, “khả năng đảo ngược thấp” bao gồm các phương án chưa có bằng chứng hoàn tác tin cậy.

| | **Đảo ngược cao** | **Đảo ngược thấp hoặc chưa rõ** |
|---|---|---|
| **Tác động cao / đang tăng** | **Ưu tiên xem xét triển khai nhanh:** rollback đã xác minh tương thích, tắt feature flag, giới hạn đường lỗi; có owner và ngưỡng dừng. | **Cần quyết định phối hợp rõ ràng:** ưu tiên cô lập và giảm phạm vi trước; cân nhắc biện pháp rủi ro cao khi thiệt hại do không hành động còn lớn hơn. |
| **Tác động thấp / ổn định** | **Can thiệp có kiểm soát hoặc quan sát ngắn:** chọn thay đổi nhỏ, đo trước/sau, tránh làm tăng blast radius. | **Thường hoãn thay đổi rủi ro cao:** thu thập thêm bằng chứng, thử nghiệm trên phạm vi hẹp, lập kế hoạch phục hồi và escalations khi mức tác động thay đổi. |

Đọc ma trận theo **hai câu hỏi liên tiếp**:

1. **Nếu không làm gì trong thời gian cần để chuẩn bị và thực hiện, thiệt hại nào sẽ xảy ra?**
2. **Nếu thực hiện và giả thuyết sai, thiệt hại nào có thể gây ra và mất bao lâu để khắc phục?**

Các nhãn “cao/thấp” phải gắn với dữ liệu, ví dụ phần trăm giao dịch lỗi, số người dùng, mức sai lệch dữ liệu, tốc độ backlog tăng, cùng thời gian và bằng chứng hoàn tác. Không gán ngưỡng phần trăm tùy tiện cho một mức SEV.

### Cách xử lý ngoại lệ quan trọng

Trong sự cố có nguy cơ **ghi sai dữ liệu, tính tiền trùng hoặc làm lộ thông tin**, một hành động gây gián đoạn lớn nhưng chặn ghi hoặc cô lập thành phần có thể là lựa chọn an toàn hơn tiếp tục phục vụ sai. Ví dụ đưa một API ghi vào chế độ từ chối có chủ đích sẽ giảm tính sẵn sàng, nhưng giúp ngăn thiệt hại khó sửa về sau. Quyết định này vẫn cần IC phối hợp với người có hiểu biết nghiệp vụ, dữ liệu và bảo mật, đồng thời truyền thông rõ chức năng tạm dừng.

Ma trận **không có nghĩa “tác động cao thì cứ hành động ngay bằng mọi giá”** hoặc “không bao giờ làm việc khó đảo ngược”. Nó buộc người quyết định so sánh thiệt hại của **hành động** với thiệt hại của **việc chờ**.

## 4. Quy trình ra quyết định khi sự cố đang diễn ra

```mermaid
flowchart TD
    A["Phát hiện sự cố, lập Incident Command"] --> B["Đo tác động hiện tại và tốc độ lan rộng"]
    B --> C["Liệt kê phương án giảm thiểu khả thi"]
    C --> D["Đánh giá khả năng đảo ngược và rủi ro dữ liệu"]
    D --> E{"Có phương án an toàn đủ nhanh?"}
    E -->|Có| F["Chọn owner, mốc đo, tiêu chí dừng và hoàn tác"]
    E -->|Chưa| G["Cô lập phạm vi, thu thêm bằng chứng, escalation"]
    G --> C
    F --> H["Thực thi một thay đổi được điều phối"]
    H --> I{"Tác động giảm và trạng thái an toàn?"}
    I -->|Không| J["Dừng/hoàn tác nếu an toàn, đánh giá lại"]
    J --> C
    I -->|Có| K["Theo dõi ổn định, kiểm tra dữ liệu và backlog"]
    K --> L["Truyền thông, bàn giao rủi ro, điều tra và sửa lâu dài"]
```

### Bước 1 — Nêu rõ mục tiêu tức thời

Diễn đạt thành một kết quả có thể đo, chẳng hạn: “Giảm lỗi checkout trong vùng A và ngăn thanh toán bị gửi hai lần” hoặc “Chặn thao tác ghi có khả năng làm hỏng dữ liệu cho đến khi xác minh logic”. Mục tiêu tốt phản ánh **tác động người dùng và an toàn nghiệp vụ**.

Đồng thời ước lượng **chi phí của việc chờ**: số giao dịch tiếp tục lỗi, dữ liệu có thể mất, hàng đợi tăng, các giới hạn có thể bị vượt. Nếu tình hình đang lan nhanh, thời gian để chờ một biện pháp “đẹp” có thể là rủi ro lớn nhất.

### Bước 2 — So sánh các phương án đủ điều kiện

Xếp ít nhất hai phương án và một phương án “chưa can thiệp, quan sát có giới hạn” nếu an toàn. Với từng phương án, ghi:

| Câu hỏi | Nội dung cần xác minh |
|---|---|
| Hiệu quả dự kiến | Giảm loại tác động nào? Có giúp người dùng hay chỉ làm metric trông tốt hơn? |
| Thời gian có hiệu lực | Bao lâu để chuẩn bị, thực thi và thấy hiệu quả? |
| Blast radius | Thay đổi toàn hệ thống hay giới hạn theo vùng, nhóm người dùng, instance hoặc tính năng? |
| Khả năng đảo ngược | Đường quay lui đã thử chưa? Có rủi ro dữ liệu hoặc thao tác ngoài hệ thống? |
| Phụ thuộc | Có làm quá tải DB, queue, nhà cung cấp hoặc vùng dự phòng? |
| Bằng chứng kết quả | SLI, log/trace, giao dịch thử nghiệm, đối soát dữ liệu và thời gian theo dõi nào? |
| Điều kiện dừng | Tín hiệu nào buộc dừng, hoàn tác hoặc chuyển sang phương án khác? |

Tổng thời gian để biết một phương án có hiệu quả có thể biểu diễn gần đúng là:

\[
T_{\text{đến bằng chứng}} =
T_{\text{chuẩn bị}} +
T_{\text{thực thi}} +
T_{\text{quan sát}}
\]

Đây chỉ là **khung tư duy**, không phải công thức để tối ưu một con số một cách máy móc. Một thao tác mất hai phút nhưng không quan sát được trạng thái dữ liệu có thể kém an toàn hơn thao tác mất năm phút với bằng chứng khôi phục rõ ràng.

### Bước 3 — Chốt vai trò và ranh giới quyết định

Trong Incident Command, **IC** chịu trách nhiệm điều phối mục tiêu và lựa chọn phương án theo quyền hạn được giao; **technical lead/operations** phân tích tính khả thi, thực thi, đánh giá rollback và kiểm chứng; **communications lead** thông báo ảnh hưởng, biện pháp đang làm và mốc cập nhật. Cần huy động chuyên gia dữ liệu, bảo mật hoặc nghiệp vụ khi quyết định có khả năng gây hậu quả khó thu hồi.

Với thao tác rủi ro cao, thực hiện cơ chế kiểm tra chéo hoặc phê duyệt khẩn cấp **theo quy trình của tổ chức**. Trong sự cố nghiêm trọng, mọi người vẫn phải biết ai có quyền ra quyết định cuối cùng. Không để nhiều người tự ý thực hiện những thay đổi xung đột vì mỗi người nhìn thấy một biểu đồ khác nhau.

### Bước 4 — Chuẩn bị ngưỡng an toàn trước khi thao tác

Trước khi nhấn triển khai hoặc chạy lệnh, cần biết:

- **Trạng thái gốc:** revision, cấu hình, feature flag, tuyến lưu lượng, phiên bản schema, thông số tài nguyên liên quan.
- **Điều kiện đầu vào:** quyền truy cập phù hợp, tính tương thích, năng lực hệ thống dự phòng, độ trễ nhân bản, trạng thái hàng đợi.
- **Ngưỡng dừng:** lỗi/độ trễ tăng, giao dịch sai, tài nguyên downstream quá ngưỡng, tín hiệu dữ liệu không nhất quán.
- **Cách quay lui:** bước thực hiện, thứ tự phụ thuộc, thời gian cần thiết, người vận hành và cách xác minh.
- **Nếu không thể quay lui:** phương án cô lập, ngăn phát sinh tác động tiếp và phục hồi an toàn; không giả vờ có rollback hoàn chỉnh.

Nếu có thể, **giới hạn phạm vi trước**: canary một phần lưu lượng, một tenant được chọn phù hợp, một vùng hoặc một tính năng ít ràng buộc. Phạm vi nhỏ chỉ có ích khi kịch bản thật vẫn được kiểm chứng; trong lỗi phụ thuộc chung, canary nhỏ có thể không phát hiện được nguy cơ khi tải toàn phần.

### Bước 5 — Thực hiện, quan sát, quyết định lại

Ghi mốc giờ, người thực hiện và thay đổi cụ thể. Theo dõi trước/sau trong cùng phạm vi; kiểm tra luồng người dùng quan trọng, mức tăng hàng đợi, tính toàn vẹn dữ liệu và hệ thống hạ nguồn. Nếu dấu hiệu xấu vượt ngưỡng dừng, **không cố giữ phương án để bảo vệ một quyết định ban đầu**. Dừng và hoàn tác khi an toàn, hoặc cô lập thêm nếu đảo ngược trực tiếp nguy hiểm.

Thời gian theo dõi ổn định tùy cơ chế lỗi: tác vụ mỗi giờ hoặc kết nối rò rỉ chậm cần quan sát lâu hơn một request thử đơn lẻ. Đánh dấu rõ **đã giảm tác động**, **đã khôi phục dịch vụ** và **đã sửa lỗi lâu dài** là các cột mốc khác nhau.

## 5. Đọc đúng rủi ro của các hành động phổ biến

| Hành động | Điểm mạnh | Điều kiện để xem là dễ đảo ngược | Rủi ro dễ bị bỏ sót |
|---|---|---|---|
| **Tắt feature flag** | Cô lập nhanh một chức năng | Flag có thể bật lại an toàn; không tạo trạng thái dữ liệu không tương thích | Dữ liệu ghi trước đó, cache hoặc client vẫn dùng luồng cũ, người dùng mất tính năng |
| **Rollback deployment** | Trở lại mã nguồn từng ổn định | Schema/API tương thích và artefact cũ còn triển khai được | Dữ liệu phiên bản mới, migration, tiến trình đang chạy, worker xử lý cùng queue |
| **Giới hạn lưu lượng / load shedding** | Bảo vệ thành phần quá tải | Có thể khôi phục lưu lượng từng bước, backlog được kiểm soát | Loại bỏ yêu cầu hợp lệ, retry từ client, dồn tải đột biến khi mở lại |
| **Giảm concurrency / tạm dừng consumer** | Hạn chế tác động lan sang DB/hệ thống phụ | Hàng đợi có lưu giữ và giới hạn phù hợp, không làm mất tác vụ | Backlog già hóa, hết TTL, xử lý trùng khi khởi động lại |
| **Failover vùng/nhà cung cấp** | Tránh thành phần đang lỗi | Dữ liệu, định tuyến, capacity và cơ chế failback đã được kiểm chứng | Replication lag, split-brain, session, idempotency, phí và trạng thái giao dịch |
| **Restart tiến trình/pod** | Xóa trạng thái lỗi tạm thời, thao tác quen thuộc | Ứng dụng stateless hoặc có cơ chế checkpoint/khôi phục tin cậy | Mất state trong RAM, reset dấu vết điều tra, tăng tải khởi động, lặp lại lỗi |
| **Tăng replica hoặc connection pool** | Tăng năng lực tức thời ở vài điểm nghẽn | Có thể scale down an toàn, hạ nguồn đủ capacity | Vượt giới hạn kết nối DB, khuếch đại retry, che rò rỉ tài nguyên |
| **Chặn ghi/đưa luồng vào read-only** | Ngăn tăng thiệt hại khi nghi dữ liệu bị sai | Đã xác định luồng ghi liên quan, biết cách khôi phục và đối soát | Gián đoạn nghiệp vụ có chủ đích; tác vụ nền vẫn có thể ghi nếu bỏ sót |
| **Khôi phục backup/đảo migration** | Có thể xử lý dữ liệu hỏng nặng | Đã thử quy trình restore, có điểm khôi phục phù hợp và chiến lược xử lý ghi mới | Mất ghi hợp lệ, đứt tham chiếu, thay đổi khó đảo ngược, ảnh hưởng lớn |

Ví dụ “restart pod là thay đổi nhỏ” chỉ đúng nếu pod đó không giữ trạng thái quý giá, không tạo hiệu ứng tải đột ngột và có đủ bản sao phục vụ. Hãy phân tích **môi trường** trước khi gắn nhãn rủi ro cho **lệnh**.

## 6. Tình huống thực hành 1: Sự cố phát hành mới, có đường rollback an toàn

**Bối cảnh giả định:** Sau lần triển khai lúc 14:00, tỉ lệ 5xx của API checkout tăng từ mức dưới 0,2% lên 12% ở một vùng; khoảng 30% yêu cầu thanh toán của vùng đang thất bại. Không có dấu hiệu ghi dữ liệu sai, nhưng hàng đợi xử lý chậm. Nhóm triển khai xác nhận phiên bản trước tương thích với database hiện tại và đã kiểm thử rollback.

| Phương án | Tác dụng dự kiến | Đảo ngược / rủi ro | Quyết định |
|---|---|---|---|
| Rollback phiên bản mới | Khôi phục luồng checkout bị lỗi | Tương đối cao vì tương thích đã xác nhận; vẫn phải kiểm tra giao dịch và backlog | **Ưu tiên** và theo dõi ngay sau thao tác |
| Tăng instance checkout | Có thể tăng throughput | Có thể scale down, nhưng không xử lý bug logic, tăng áp lực lên DB | Không chọn làm biện pháp chính nếu không có bằng chứng nghẽn CPU |
| Chờ tìm nguyên nhân chính xác | Giúp điều tra sâu | Thiệt hại giao dịch tiếp tục tích lũy | Điều tra song song nếu đủ nguồn lực; không trì hoãn rollback an toàn |

**Điều kiện dừng mẫu:** Nếu rollback làm xuất hiện lỗi dữ liệu mới hoặc tỉ lệ giao dịch thành công tiếp tục giảm, dừng mở rộng, đánh giá lại tình trạng tương thích và cân nhắc cô lập lưu lượng. Khi chỉ số phục hồi, đối soát giao dịch lỗi/chờ, quan sát độ ổn định rồi cập nhật trạng thái sự cố. Mọi số liệu trong ví dụ đều minh họa, không phải ngưỡng chuẩn.

## 7. Tình huống thực hành 2: Nguy cơ ghi sai dữ liệu, tính đảo ngược thấp

**Bối cảnh giả định:** Một thay đổi mới có khả năng gửi cùng yêu cầu thu tiền nhiều lần khi timeout. Chỉ 0,8% giao dịch có dấu hiệu bất thường, nhưng **mỗi giao dịch trùng có thể gây hậu quả nghiêm trọng**. Sửa trực tiếp dữ liệu và hoàn tiền là quy trình phức tạp; chức năng “retry thanh toán” có thể được tắt qua flag, còn hệ thống nhận tiền có hàng đợi và webhook đến từ bên ngoài.

Lúc này không nên kết luận “tác động thấp” chỉ vì 0,8% là con số nhỏ. **Thiệt hại tiềm tàng và khả năng đảo ngược của giao dịch tài chính thấp** làm rủi ro đáng kể.

Thứ tự ứng cứu có thể là:

1. IC huy động người hiểu thanh toán và đối soát; xác nhận nghi vấn bằng transaction ID, idempotency key, trạng thái phía nhà cung cấp.
2. **Chặn nguồn phát sinh yêu cầu trùng** bằng flag hoặc kiểm soát an toàn khác đã xác minh. Nếu chưa thể bảo đảm, cân nhắc tạm dừng luồng tạo thanh toán với thông báo gián đoạn rõ ràng để ngăn thiệt hại tăng.
3. Cô lập xử lý lại đối với các giao dịch có trạng thái chưa rõ; **không retry hàng loạt** trước khi xác minh cơ chế idempotency và trạng thái phía nhà cung cấp.
4. Đối soát bên trong với phía nhà cung cấp, phân loại giao dịch sai, thực hiện bù trừ theo quy trình nghiệp vụ được phê duyệt.
5. Chỉ bật lại luồng ghi sau khi bảo đảm kiểm soát an toàn và có tín hiệu theo dõi lỗi trùng.

Việc tạm dừng thanh toán có thể làm tăng lỗi hoặc giảm số giao dịch thành công trong ngắn hạn, nhưng đó có thể là **biện pháp giảm thiểu thiệt hại đúng đắn** khi tiếp tục vận hành có nguy cơ mất tiền và niềm tin của khách hàng.

## 8. Tình huống thực hành 3: Gián đoạn nhẹ, phương án rủi ro cao

**Bối cảnh giả định:** Một trang báo cáo nội bộ tải chậm gấp hai lần trong 10 phút, không mất dữ liệu, số người bị ảnh hưởng hạn chế. Một đề xuất là chuyển toàn bộ cơ sở dữ liệu sang cluster dự phòng chưa diễn tập failover và chưa đo replication lag.

Đây là ô **tác động thấp × khả năng đảo ngược thấp/chưa rõ**. Thao tác failover có thể làm hệ thống báo cáo và dịch vụ khác ngừng rộng hơn, thậm chí gây rủi ro nhất quán dữ liệu. Lựa chọn hợp lý hơn là thu hẹp điều tra (query chậm, job nền, tài nguyên), giảm tải tác vụ báo cáo nếu an toàn hoặc quan sát có giới hạn với mốc đánh giá lại. Nếu dấu hiệu trở nên nghiêm trọng hoặc có nguy cơ lan sang ghi giao dịch, phải **đánh giá lại mức tác động và ma trận ngay**.

Tình huống này nhắc rằng “hành động mạnh” không đồng nghĩa “xử lý tốt”.

## 9. Mẫu ghi quyết định cho Incident Commander

Dưới đây là **bản ghi minh họa**, không phải cấu hình tự động thực thi. Các ngưỡng và vai trò cần điều chỉnh theo dịch vụ thực tế.

```yaml
incident_id: INC-EXAMPLE-042
service: checkout
assessed_at: "2026-10-01T14:08:00+07:00"
incident_commander: "IC ca trực"
impact:
  observed: "Khoảng 30% yêu cầu thanh toán ở vùng A thất bại"
  trend: "Tăng sau khi triển khai; backlog đang tăng"
  data_integrity: "Chưa thấy sai lệch; tiếp tục đối soát"
  severity: "Theo thang phân cấp nội bộ, đang xác minh"
chosen_action:
  type: "rollback_deployment"
  scope: "Checkout vùng A"
  rationale: "Phiên bản trước đã kiểm thử và còn tương thích với schema"
  reversibility: "Cao đối với mã; phải xác nhận trạng thái giao dịch"
  owner: "On-call checkout"
  recorded_previous_revision: "Revision trước triển khai"
  expected_result: "Tỉ lệ lỗi giảm, giao dịch thành công phục hồi"
  checkpoint: "Ngay sau rollout và tại mốc quan sát đã thống nhất"
  stop_conditions:
    - "Xuất hiện giao dịch trùng hoặc thiếu"
    - "Tỉ lệ lỗi hoặc độ trễ tăng thêm"
  backout_plan: "Dừng mở rộng, đánh giá trạng thái; thực hiện phương án đã kiểm thử"
alternatives_considered:
  - "Tăng replica: chưa có bằng chứng nghẽn tài nguyên"
  - "Theo dõi thêm: tổn thất giao dịch tiếp tục tăng"
verification:
  - "So sánh 5xx, p95 và tỉ lệ thanh toán thành công"
  - "Đối soát giao dịch tồn và khả năng xử lý hàng đợi"
communications:
  owner: "Communications lead"
  update_at: "Theo mốc do IC thống nhất"
follow_up: "Điều tra bản phát hành, cập nhật runbook và kiểm thử"
```

Giá trị quan trọng của bản ghi là **truy vết được vì sao đã chọn phương án**, các giả định lúc đó, người quyết định, cách giám sát và rủi ro tồn dư. Sau sự cố, đây là đầu vào cho postmortem không đổ lỗi; tránh suy diễn rằng quyết định sai chỉ vì sau này có thêm thông tin.

## 10. Giao tiếp và xác nhận khôi phục sau hành động

Trong thông báo tình trạng, tránh viết “đã sửa lỗi” khi mới chỉ hoàn thành một thao tác. Một thông điệp ngắn nên trả lời:

- **Ảnh hưởng đang xảy ra:** chức năng, đối tượng, vùng, và thời điểm bắt đầu nếu đã biết.
- **Hành động đã chọn:** ví dụ cô lập đường ghi hoặc rollback phiên bản mới, cùng ảnh hưởng tạm thời có chủ đích.
- **Bằng chứng hiện tại:** tỉ lệ thành công, độ trễ, backlog, kết quả đối soát; điều gì còn chưa được xác minh.
- **Thời điểm cập nhật tiếp:** một mốc do IC chỉ định, kể cả khi chưa có thay đổi mới.

Ví dụ thông điệp nội bộ: “Checkout vùng A đang có lỗi tăng sau triển khai. Đội ứng trực đã rollback phiên bản mới; tỉ lệ 5xx có dấu hiệu giảm nhưng đang kiểm tra giao dịch tồn và dữ liệu đối soát. Trạng thái hiện tại: đã thực hiện giảm thiểu, **chưa xác nhận khôi phục hoàn toàn**. Bản cập nhật tiếp theo theo mốc IC đã thông báo.”

Chỉ xác nhận khôi phục khi có bằng chứng từ **trải nghiệm người dùng + chỉ số hệ thống + tính đúng đắn dữ liệu + độ ổn định qua thời gian thích hợp**. Với thao tác giới hạn tải hoặc chặn ghi, cần nói rõ dịch vụ vẫn đang suy giảm chức năng. Các hành động dài hạn như sửa nguyên nhân, cải thiện cảnh báo, chuẩn hóa runbook và diễn tập được bàn giao thành công việc có owner và tiêu chí nghiệm thu.

## 11. Những ngộ nhận dễ dẫn đến quyết định sai

| Ngộ nhận | Hệ quả | Cách kiểm tra |
|---|---|---|
| “SEV cao thì phải thực hiện thay đổi lớn nhất.” | Thao tác khó đảo ngược có thể mở rộng sự cố. | So sánh thiệt hại nếu chờ với rủi ro từng hành động; ưu tiên cô lập an toàn khi phù hợp. |
| “Rollback một lệnh là chắc chắn an toàn.” | Dữ liệu, schema và hợp đồng API có thể đã đổi. | Xác nhận tính tương thích, đường quay lui và tác động nghiệp vụ. |
| “Chỉ 1% khách hàng gặp lỗi nên không nghiêm trọng.” | 1% có thể là sai lệch tài chính hoặc lộ dữ liệu. | Đánh giá mức nghiêm trọng của hậu quả, không chỉ tỉ lệ. |
| “Canary 5% thành công thì 100% sẽ an toàn.” | Lỗi chỉ xuất hiện khi tải toàn phần hoặc khi chung tài nguyên. | Đo ngưỡng tải, phụ thuộc, theo dõi khi tăng dần và có tiêu chí dừng. |
| “Không thay đổi gì là không rủi ro.” | Thiệt hại có thể tích lũy và lỗi lan rộng. | Tính chi phí trì hoãn; chỉ quan sát có giới hạn và mốc xem xét lại. |
| “Tắt cảnh báo là đã giảm tác động.” | Chỉ làm mất khả năng quan sát. | Đo trực tiếp kết quả người dùng và độ chính xác nghiệp vụ. |
| “Hành động được chấp thuận nên không cần ghi nhật ký.” | Mất thông tin bàn giao và khó học từ sự cố. | Ghi giả định, người quyết định, trạng thái và kết quả đo được. |

## 12. Bài tập áp dụng

**Bài tập A — Chọn phương án ít rủi ro.** Sau một triển khai, API tìm kiếm lỗi 20% yêu cầu. Có một feature flag đã kiểm thử để tắt bộ lọc nâng cao; tác dụng phụ là khách hàng mất bộ lọc đó, kết quả tìm kiếm cơ bản vẫn dùng được. Đề xuất khác là rollback toàn bộ cụm ứng dụng, trong khi schema vừa được thay đổi và chưa có bằng chứng tương thích.

**Gợi ý:** Tác động lên tìm kiếm cần giảm sớm. Phương án feature flag có phạm vi thay đổi nhỏ hơn và đường quay lui đã được kiểm chứng; ưu tiên nó nếu bảo đảm không tác động tới tính đúng đắn của dữ liệu. Rollback toàn cụm có mức đảo ngược chưa rõ, cần xác minh tương thích trước.

**Bài tập B — Đừng để chỉ số đánh lừa.** Một dịch vụ tính phí có tỉ lệ 5xx thấp nhưng có dấu hiệu tạo hóa đơn trùng. Đội có thể tạm dừng tạo hóa đơn trong 15 phút để kiểm tra, hoặc tiếp tục phục vụ bình thường vì dashboard đang xanh.

**Gợi ý:** Hậu quả nghiệp vụ có thể khó đảo ngược. Cần xác minh nhanh và cân nhắc chặn đường ghi gây sai lệch; chấp nhận suy giảm chức năng có chủ đích nếu phù hợp. Xác nhận ảnh hưởng với nhóm nghiệp vụ, đối soát trước khi bật lại. “Dashboard xanh” không đủ làm bằng chứng an toàn.

**Bài tập C — Khi nào mở lại lưu lượng?** Đội đã rate limit để bảo vệ DB, lỗi giảm nhưng backlog tăng và hệ thống hạ nguồn gần giới hạn kết nối.

**Gợi ý:** Không mở ngay 100% chỉ vì tỉ lệ lỗi giảm. Đặt ngưỡng an toàn DB và backlog, tăng dần lưu lượng, giám sát retry và thời gian tiêu backlog, giữ đường hoàn tác. Nếu không thể xả backlog an toàn, cần kế hoạch xử lý bổ sung và thông báo trạng thái dịch vụ suy giảm.

## Ghi nhớ

- **Mức tác động** quyết định tính khẩn cấp, dựa trên người dùng, chức năng, dữ liệu và nguy cơ lan rộng.
- **Khả năng đảo ngược** phải xét cả cấu hình, trạng thái dữ liệu, phụ thuộc, thời gian phục hồi và bằng chứng kiểm chứng.
- **Tác động cao + dễ đảo ngược:** thường ưu tiên can thiệp nhanh có guardrail. **Tác động thấp + khó đảo ngược:** thường thu thêm bằng chứng và thu hẹp phạm vi trước.
- **Ngoại lệ an toàn:** chặn một chức năng gây hại có thể làm giảm tính sẵn sàng nhưng ngăn thiệt hại dữ liệu hoặc tài chính lớn hơn.
- **Mỗi quyết định ứng cứu:** ghi mục tiêu, lý do, owner, ngưỡng dừng, phương án xử lý thất bại và cách xác minh.

Năng lực quan trọng của Incident Command không phải là chọn biện pháp “mạnh nhất”, mà là **giảm thiệt hại thực tế sớm nhất có thể trong ranh giới an toàn được hiểu và theo dõi rõ ràng**. Sau khi ổn định, cần xác minh khôi phục, truyền thông về rủi ro còn lại và đưa bài học vào postmortem, runbook và diễn tập.
