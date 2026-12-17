# Lập danh sách kiểm tra ra mắt có người xác nhận, bằng chứng sẵn sàng và phương án quay lui

> **Trọng tâm bài học:** Chuyển phạm vi ra mắt thành bảng kiểm có điều kiện đạt, người xác nhận và bằng chứng đúng phiên bản. **Nguyên tắc cốt lõi:** Chỉ cho phép đúng hành động đã được người có thẩm quyền xác nhận khi mọi mục chặn đạt; chỉ số lợi ích tốt không bù được vi phạm an toàn, và quay lui giao diện không đồng nghĩa đảo giao dịch hợp lệ.

## Mục tiêu học tập

- Chuyển phạm vi sản phẩm và rủi ro thành các dòng kiểm tra có điều kiện đạt rõ ràng.
- Tách người thực hiện, người xác nhận và người có quyền quyết định phát hành.
- Gắn từng kết luận sẵn sàng với bằng chứng đúng phiên bản, môi trường và thời điểm.
- Phân biệt điều kiện chặn phát hành với việc có thể hoãn hoặc chấp nhận có điều kiện.
- Viết phương án quay lui bảo vệ người dùng, không làm mất quyền lợi đã phát sinh hợp lệ.
- Đưa ra khuyến nghị ra mắt, giữ phạm vi hoặc dừng mở rộng dựa trên cả lợi ích và chỉ số bảo vệ.

## 1. Bối cảnh và kết quả cần có trước cuộc họp quyết định

Ra mắt sản phẩm là một quyết định chấp nhận rủi ro trong phạm vi cụ thể. Một danh sách có nhiều dấu tích vẫn có thể bỏ sót câu hỏi quan trọng nhất: ai đã kiểm tra điều gì, bằng chứng áp dụng cho phiên bản nào và phải làm gì nếu người dùng bị ảnh hưởng?

Trong quản lý sản phẩm, danh sách kiểm tra ra mắt nối lời hứa trong PRD với khả năng vận hành thực tế. Nó giúp nhóm xác nhận sản phẩm giải quyết đúng vấn đề, giữ các điều kiện an toàn và có thể dừng lại khi dữ liệu đi ngược kỳ vọng. Bài này hướng dẫn tạo biểu mẫu dùng được trong cuộc họp quyết định ra mắt, thay vì chỉ dùng để báo cáo tiến độ.

Một gói quyết định tối thiểu gồm bốn phần: phạm vi phiên bản, bảng kiểm tra sẵn sàng, nhật ký quyết định và kế hoạch giám sát/quay lui. Có thể đặt chúng trong cùng tài liệu để tránh người duyệt phải ghép thông tin từ nhiều nơi.

## 2. Định nghĩa đúng đối tượng đang được phép ra mắt

### 2.1. Không dùng một chữ “ra mắt” cho mọi quy mô

Các quyết định sau khác nhau:

| Quyết định | Câu hỏi cần trả lời | Điều không được suy ra |
|---|---|---|
| Bàn giao bản dựng để kiểm thử | Nhóm nhận có đủ đầu vào để kiểm tra không? | Chưa chứng minh người dùng thật có thể sử dụng an toàn |
| Cho phép thử giới hạn | Có thể giới hạn phơi nhiễm, đo và dừng thử không? | Chưa cho phép mở toàn bộ người dùng |
| Mở rộng thử nghiệm | Dữ liệu hợp lệ và mọi điều kiện bảo vệ đã đạt chưa? | Chỉ số chính tốt chưa đủ để bỏ qua lỗi nghiêm trọng |
| Phát hành rộng | Năng lực, hỗ trợ, đo lường và cơ chế phục hồi đã sẵn sàng cho phạm vi lớn chưa? | Một lần phát hành thành công không thay việc theo dõi sau đó |

Ghi rõ đối tượng quyết định ở đầu biểu mẫu. Ví dụ, “mở rộng giao diện nhận thưởng mới cho mùa M01” khác “bàn giao tài liệu và bản sửa để kiểm tra nội bộ”. Có thể hoàn tất việc bàn giao trong khi quyết định mở rộng vẫn bị chặn.

### 2.2. Khung thông tin đầu trang

```text
Hồ sơ quyết định: [mã và phiên bản tài liệu]
Sản phẩm / vấn đề người dùng: [cần điền]
Phiên bản hoặc cấu hình được xem xét: [cần điền]
Môi trường và phạm vi người dùng: [cần điền]
Loại quyết định: bàn giao / thử giới hạn / mở rộng / phát hành rộng
Trong phạm vi: [cần điền]
Ngoài phạm vi hoặc hoãn: [cần điền]
Chỉ số thành công và cửa sổ đo: [cần điền]
Điều kiện bảo vệ bắt buộc: [cần điền]
Người điều phối hồ sơ: [tên thật cần điền]
Người quyết định phát hành: [tên thật cần điền]
Thời điểm chốt bằng chứng / họp quyết định: [cần thống nhất]
Kết luận hiện tại: chưa quyết định / cho phép / không cho phép
```

Không điền ngày phát hành, người duyệt hoặc trạng thái “đã đồng ý” bằng suy đoán. Khi chưa có dữ liệu, dùng “chưa có” hoặc “cần xác nhận” để người đọc biết chính xác khoảng trống còn lại.

## 3. Một dòng kiểm tra phải đủ để người khác xác minh lại

### 3.1. Cấu trúc biểu mẫu

| Trường | Nội dung cần ghi | Vì sao cần |
|---|---|---|
| Mã mục | Mã ngắn, ổn định trong hồ sơ | Dẫn chiếu khi xử lý chặn hoặc thay đổi phạm vi |
| Điều kiện đạt | Kết quả có thể quan sát hoặc đo được | Tránh “trông ổn”, “đã làm xong” |
| Mức độ | Chặn / cần hoàn tất trước mốc / có thể hoãn | Cho biết ảnh hưởng tới quyết định |
| Người thực hiện | Một cá nhân thu thập hoặc xử lý | Có người chịu trách nhiệm đưa mục tới đích |
| Người xác nhận | Một cá nhân có khả năng kiểm chứng | Dấu tích có người chịu trách nhiệm về kết luận |
| Bằng chứng | Liên kết hoặc mã hồ sơ, phiên bản và phạm vi áp dụng | Có thể truy lại thay vì chỉ nghe báo cáo |
| Trạng thái | Chưa kiểm tra / chờ bằng chứng / chờ xác nhận / đạt / không đạt | Phân biệt tiến độ với kết luận sẵn sàng |
| Hạn và hành động tiếp | Mốc cụ thể, việc phải làm và phụ thuộc | Không để “đang xử lý” kéo dài vô hạn |
| Xác nhận cuối | Tên, thời điểm, phạm vi và kết luận | Giữ dấu vết quyết định khi cấu hình thay đổi |

Một người có thể thực hiện nhiều mục, nhưng mỗi dòng chỉ nên có một đầu mối chính. Cột “người xác nhận” cần tên cá nhân trước cuộc họp cuối, không chỉ tên phòng ban. Trong ví dụ học tập có thể dùng vai trò để phân công dự kiến, nhưng vai trò đó chưa phải chữ ký xác nhận.

Với mục rủi ro cao, nên có người xác nhận khác người thực hiện. Nếu nhóm nhỏ phải dùng cùng một người, ghi rõ sự trùng vai trò và cách kiểm chứng bổ sung, chẳng hạn lưu báo cáo chạy thử cùng người rà soát quyết định. Không tạo thêm một người duyệt trên giấy khi chưa có người thực sự nhận trách nhiệm.

### 3.2. Chuyển yêu cầu mơ hồ thành điều kiện đạt

| Dòng mơ hồ | Dòng có thể kiểm tra |
|---|---|
| “QA xong luồng nhận thưởng” | “Có kết quả cho bốn trường hợp thành công, mất phản hồi, nhấn lại và mở lại ứng dụng; quan sát giao diện và đối soát sổ thưởng được ghi riêng” |
| “Đã có dữ liệu” | “Mẫu số là mọi tài khoản được phân nhóm; báo cáo đối chiếu số tài khoản từ phân nhóm tới hiển thị và chỉ rõ phần thiếu” |
| “Có thể quay lui” | “Xác định cấu hình giao diện ổn định, người có quyền chuyển, cách xác minh sau chuyển và cách giữ nguyên bút toán thưởng hợp lệ” |
| “Được các bên đồng ý” | “Có tên, thời điểm và phạm vi xác nhận của từng người bắt buộc; người quyết định ghi kết luận cho đúng phiên bản” |

Nếu một dòng chứa nhiều kết quả độc lập, tách thành nhiều dòng. “Đo lường, hỗ trợ và quay lui đã sẵn sàng” có ít nhất ba loại bằng chứng và thường ba đầu mối khác nhau.

## 4. Bằng chứng sẵn sàng cần đúng phạm vi và còn hiệu lực

Một bằng chứng tốt trả lời được năm câu hỏi:

1. **Đã kiểm tra gì?** Tiêu chí nào, kịch bản nào, kết quả mong đợi nào?
2. **Kiểm tra trên cái gì?** Phiên bản ứng dụng, cấu hình, môi trường và nhóm người dùng nào?
3. **Khi nào?** Trước hay sau thay đổi có thể ảnh hưởng tới kết quả?
4. **Ai làm và ai xác nhận?** Có thể tìm lại người chịu trách nhiệm không?
5. **Kết quả và giới hạn là gì?** Có lỗi, dữ liệu thiếu, phạm vi chưa bao phủ hay điều kiện kèm theo không?

Một video giao diện chứng minh điều người dùng nhìn thấy ở lần chạy đó. Nó không tự chứng minh hệ thống chỉ ghi sổ một lần. Một bản ghi giao dịch chứng minh một nghiệp vụ ở máy chủ. Nó không tự chứng minh người dùng đã nhìn thấy xác nhận đúng hạn. Cần nối hai loại bằng chứng nhưng không đánh đồng chúng.

### Thang bằng chứng để tránh tự nâng trạng thái

- **Kế hoạch:** kịch bản, tên báo cáo dự kiến hoặc người sẽ kiểm tra. Chưa có kết quả.
- **Kết quả đã thu:** có báo cáo, ảnh chụp, truy vấn hoặc nhật ký của lần kiểm tra cụ thể. Chưa mặc nhiên có người xác nhận đạt.
- **Đã xác nhận:** người có trách nhiệm đã đọc kết quả, đối chiếu tiêu chí và ghi kết luận trong phạm vi xác định.
- **Được phép phát hành:** người có thẩm quyền ra quyết định sau khi xem toàn bộ điều kiện bắt buộc.

Không nhảy từ tầng đầu sang tầng cuối. Đường dẫn tới một thư mục trống hoặc một ô “sẽ chạy lại” vẫn là thiếu bằng chứng.

### Khi nào phải kiểm tra lại?

Khi thay đổi chạm vào phạm vi mà bằng chứng cũ chứng minh, đặt lại các mục liên quan về “chờ bằng chứng”. Ví dụ, thay cơ chế phân nhóm làm kết quả kiểm tra phân nhóm trước đó không còn đủ; thay cách lấy lại kết quả nhận thưởng đòi hỏi kiểm tra lại luồng mất phản hồi và mở lại ứng dụng. Giữ nguyên lịch sử cũ, đánh dấu bằng chứng nào đã bị thay thế. Không sửa kết luận cũ thành “đạt” cho phiên bản mới.

## 5. Quy tắc chặn, chấp nhận rủi ro và quyết định ra mắt

### 5.1. Phân loại trước khi xem kết quả

**Điều kiện chặn** là điều kiện không đạt thì chưa được thực hiện hành động phát hành đang xét. Ví dụ: không bảo đảm quyền nhận thưởng một lần, thiếu cách khôi phục giao diện, hoặc chỉ số an toàn vượt ngưỡng đã thống nhất.

**Điều kiện có thể hoãn** là phần không làm mất lời hứa cốt lõi và được loại rõ khỏi phạm vi hiện tại. Ví dụ: hoãn hoạt ảnh ăn mừng nếu vẫn xác nhận được số vàng đã cộng. Mỗi mục hoãn cần chủ sở hữu và nơi theo dõi, để không bị hiểu là đã hoàn thành.

**Rủi ro được chấp nhận có điều kiện** phải có người có thẩm quyền, lý do, giới hạn phơi nhiễm, biện pháp giảm thiểu và thời hạn xem lại. Không dùng nhãn này để lách một điều kiện chặn bắt buộc. Nếu nhóm muốn đổi chính sách hoặc ngưỡng, đó là một quyết định riêng cần công khai, không phải sửa tiêu chuẩn sau khi thấy kết quả xấu.

### 5.2. Cách điều hành buổi quyết định

1. Xác nhận đúng phiên bản, phạm vi và câu hỏi ra quyết định.
2. Xem trước các mục chặn, đặc biệt mục thiếu bằng chứng hoặc xác nhận.
3. Đọc kết quả sản phẩm cùng chỉ số bảo vệ và chất lượng dữ liệu.
4. Ghi rõ phần có thể bàn giao, phần hoãn và phần không được mở.
5. Kiểm tra người trực giám sát, quyền dừng, phương án quay lui và cách báo cáo kết quả.
6. Người quyết định ghi kết luận, điều kiện kèm theo và thời điểm kiểm tra tiếp theo.

Không dùng bỏ phiếu đa số để biến một điều kiện an toàn không đạt thành đạt. Cũng không ghi “đã phê duyệt” chỉ vì không có ai phản đối trong cuộc trò chuyện.

```text
Bản ghi quyết định
- Đối tượng / phiên bản / phạm vi: [cần điền]
- Kết luận: cho phép / không cho phép / hoãn quyết định
- Căn cứ chính: [các mã mục và bằng chứng]
- Mục chặn còn mở: [cần điền]
- Phần được bàn giao và phần loại khỏi phạm vi: [cần điền]
- Hành động tiếp, người nhận và hạn: [cần điền]
- Người quyết định, thời điểm và cách xác nhận: [chưa có nếu chưa xác nhận]
- Điều kiện phải họp lại hoặc dừng: [cần điền]
```

### 5.3. Sơ đồ từ phạm vi tới quyết định và giám sát

```mermaid
flowchart TD
    A["Chốt hành động, phiên bản và phạm vi"] --> B["Lập mục chặn và người xác nhận"]
    B --> C["Thu bằng chứng đúng phiên bản"]
    C --> D{"Bằng chứng đủ và mọi mục chặn đạt?"}
    D -->|Chưa| E["Chặn hành động và ghi việc còn thiếu"]
    E --> C
    D -->|Đạt| F["Người có thẩm quyền ghi quyết định"]
    F --> G["Thực hiện đúng phạm vi được phép"]
    G --> H["Giám sát lợi ích và điều kiện bảo vệ"]
    H --> I{"Vượt ngưỡng dừng?"}
    I -->|Không| H
    I -->|Có| K["Dừng mở rộng và kích hoạt kế hoạch phục hồi"]
    K --> L["Xác minh giao diện và giữ quyền lợi hợp lệ"]
    L --> M["Điều tra, kiểm tra bản sửa và lập hồ sơ thử lại"]
    M --> B
```

Nhánh “đạt” ở nút bằng chứng chưa tự cấp quyền thực hiện: vẫn phải qua người quyết định. Nhánh phục hồi cũng cần quyền ứng phó đã được giao và bằng chứng xác minh; sơ đồ không phải lệnh thao tác trên hệ thống thật. Luồng này là kiểm soát mở rộng giao diện thử giới hạn, không thay cho nghiệm thu UAT của dự án, cũng không là quy trình hoàn tiền hoặc đảo bút toán cấp thưởng.

## 6. Viết phương án quay lui trước khi mở cho người dùng

Quay lui có thể là trở về giao diện ổn định, tắt một tính năng hoặc dừng mở rộng. Cách quay lui phải tương thích với trạng thái đã phát sinh trong lúc thử. Với tính năng có giao dịch, tắt giao diện mới và đảo giao dịch là hai hành động khác nhau về hậu quả.

### 6.1. Biểu mẫu quay lui có thể giao việc

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Tác nhân kích hoạt | Ngưỡng hay sự cố nào buộc phải dừng? Dữ liệu nào xác nhận? |
| Người giám sát | Ai theo dõi, bằng công cụ nào, trong khoảng thời gian nào? |
| Quyền quyết định khẩn | Ai được dừng mở rộng hoặc chuyển cấu hình mà không chờ họp? |
| Đích quay lui | Phiên bản hoặc cấu hình ổn định cụ thể nào? Đã xác minh còn hoạt động không? |
| Thao tác và phụ thuộc | Ai thực hiện từng bước, cần quyền gì, có ảnh hưởng tới dữ liệu đang xử lý không? |
| Bảo vệ dữ liệu và quyền lợi | Trạng thái nào phải được giữ? Trường hợp đang chờ được xử lý ra sao? |
| Xác minh sau chuyển | Kiểm tra người dùng thực sự nhận giao diện nào, lỗi có giảm không và dữ liệu có nhất quán không? |
| Thông tin và mở lại | Ai cần được báo, bằng nội dung gì, điều kiện nào mới được thử lại? |

Chốt thời gian phản ứng mục tiêu theo mức độ ảnh hưởng và năng lực trực của nhóm. Nếu chưa có số này, ghi là một thiếu sót cần giải quyết, không tự tuyên bố nhóm có thể khôi phục trong vài phút.

### 6.2. Nguyên tắc bảo vệ quyền lợi

Trong tình huống thưởng đã được ghi sổ hợp lệ, quay lui giao diện không được trừ lại phần thưởng đó, xóa lịch sử hoặc đặt lại quyền để người dùng nhận thêm lần nữa. Giao diện ổn định vẫn phải có khả năng thể hiện hoặc lấy lại kết quả của giao dịch đã phát sinh. Nếu phương án quay lui không đọc được trạng thái hiện có, đó là một mục chặn cần xử lý trước khi dùng nó như phương án phục hồi.

Giữ nhật ký phục vụ điều tra. Nếu thật sự phát hiện cấp trùng, tách điều tra và xử lý nghiệp vụ theo thẩm quyền khỏi thao tác tắt giao diện; không tự động thu hồi thưởng hợp lệ để làm cho số liệu “đẹp” hơn.

## 7. Sản phẩm mẫu: hồ sơ mở rộng giao diện nhận thưởng Q01

### 7.1. Dữ kiện được cung cấp

Bài thực hành có mã `quyet-dinh-ra-mat`, trong sản phẩm Hành Trình Sao, mùa M01:

- Người chơi đã hoàn thành Q01; máy chủ đã cấp **100 vàng**, nhưng phản hồi bị mất. Mỗi tài khoản chỉ nhận thưởng Q01 **một lần trong mùa**.
- Giao diện cũ còn nút có thể bấm lại khiến người chơi không biết kết quả. Giao diện mới hiển thị đang kiểm tra và cho phép lấy lại kết quả.
- PV01 và PV02 là phỏng vấn giả lập: người chơi nhìn nút còn sáng nên tưởng chưa nhận, đồng thời muốn thấy số vàng đã cộng trước khi thoát màn.
- GD01 là sổ giao dịch thử: hai yêu cầu của P01 trỏ tới cùng quyền Q01 nhưng chỉ có một bút toán cộng 100 vàng.
- DA01 cho biết đối tác giao muộn **10 ngày làm việc**. Có thể hoãn hoạt ảnh ăn mừng và bộ lọc lịch sử. Kiểm tra quyền nhận, hiển thị trạng thái và đối soát số dư phải có trước khi ra mắt.

Hoàn thành nhiệm vụ, ghi sổ và nhìn thấy xác nhận xảy ra ở những thời điểm khác nhau. Mục tiêu đo ở đây là nhìn thấy xác nhận đúng hạn, không phải tăng tỷ lệ hoàn thành nhiệm vụ hay chứng minh tốc độ ghi sổ.

### 7.2. Phạm vi cần chuyển thành bảng kiểm

**Trong phạm vi bắt buộc:** kiểm tra quyền nhận theo tài khoản, mùa và nhiệm vụ; thể hiện trạng thái; lấy lại kết quả khi mất phản hồi; đối soát số dư; đo hành vi và bảo vệ người dùng.

**Có thể hoãn:** hoạt ảnh ăn mừng và bộ lọc lịch sử theo DA01. Chưa có ngày ra mắt mới, nên không lấy “10 ngày làm việc” để tự tính một ngày phát hành chưa được thống nhất.

Bốn trường hợp cần có bằng chứng nghiệm thu:

| Trường hợp | Điều người chơi phải quan sát được | Bằng chứng nghiệp vụ phải kiểm riêng |
|---|---|---|
| Thành công | Kết quả nhận thưởng và số vàng đã cộng được hiển thị rõ | Quyền nhận Q01 ở M01 được xử lý đúng; bút toán và số dư khớp |
| Mất phản hồi sau khi đã cấp | Có trạng thái đang kiểm tra và cách lấy lại kết quả, không kết luận sai rằng chưa cấp | Bút toán 100 vàng đã có vẫn được giữ; lấy lại kết quả không tạo lần cấp mới |
| Nhấn lại | Giao diện xử lý được thao tác lặp và đưa người chơi tới kết quả nhất quán | Các lần nhấn/yêu cầu khác nhau cùng gắn với một quyền nhận; không thêm bút toán cho quyền đã nhận |
| Mở lại ứng dụng | Có thể khôi phục hoặc kiểm tra kết quả và số dư thay vì mất trạng thái vĩnh viễn | Quyền đã nhận và bút toán vẫn nhất quán qua lần mở lại |

Bảng trên là tiêu chí cần kiểm, không phải báo cáo bốn trường hợp đã đạt. PV01/PV02 cho biết nhu cầu và hiểu nhầm; GD01 chỉ là bằng chứng thử của P01. Không dùng chúng để ký nghiệm thu thay cho toàn bộ kết quả còn thiếu.

### 7.3. Nối sự kiện giao diện với quyền nhận

Trong thiết kế đo lường, cần phân biệt:

- **Lần nhấn:** mỗi thao tác có một mã riêng; một tài khoản có thể nhấn nhiều lần.
- **Yêu cầu:** mỗi lần gửi hoặc thử lại có dấu vết riêng và liên kết được với thao tác/luồng liên quan.
- **Quyền nhận:** định danh ổn định theo tài khoản, mùa M01 và Q01; không sinh quyền mới vì người dùng nhấn lại.
- **Bút toán:** dấu vết cấp 100 vàng gắn với quyền nhận, được đối soát ở nguồn nghiệp vụ.
- **Hiển thị xác nhận:** sự kiện giao diện người dùng nhìn thấy kết quả; có thể lặp nhưng chỉ số tài khoản chỉ tính tối đa một lần.

Đây là các trường liên kết đề xuất cho hồ sơ đo lường, chưa phải khẳng định hệ thống đã có đủ nhật ký. Checklist phải yêu cầu kiểm tra được chuỗi từ tài khoản phân nhóm tới phiên đủ điều kiện, sự kiện hiển thị và quyền/bút toán tương ứng. Chỉ thu thập định danh và dữ liệu cần thiết, giới hạn người xem hồ sơ.

Một lần nhấn lại không đồng nghĩa một lần cấp mới. Một sự kiện hiển thị lặp không đồng nghĩa hai tài khoản thành công. Không gộp số lượt nhấn, số quyền nhận và số tài khoản khi lập báo cáo sẵn sàng.

### 7.4. Hai đợt thử độc lập

Thiết kế chia đều theo tài khoản. Mỗi tài khoản có một phiên đủ điều kiện. Chỉ số chính là tỷ lệ tài khoản thấy xác nhận trong **60 giây kể từ lúc đủ điều kiện**, mẫu số gồm **mọi tài khoản đã phân nhóm**, mỗi tài khoản tính tối đa một lần. Mức cải thiện tối thiểu có giá trị là **2 điểm phần trăm**. Dừng mở rộng khi tỷ lệ phiên bị văng **vượt 1%** hoặc phát hiện cấp trùng. Đây là ngưỡng quy ước của bài tập.

| Đợt | Nhóm | Được phân nhóm | Có bản ghi hiển thị | Xác nhận trong 60 giây | Phiên bị văng |
|---|---|---:|---:|---:|---:|
| A | Cũ | 6.000 | 5.900 | 4.200 | 42 |
| A | Mới | 4.000 | 3.900 | 3.200 | 28 |
| B | Cũ | 5.000 | 4.950 | 3.500 | 30 |
| B | Mới | 5.000 | 4.940 | 3.750 | 70 |

Đợt A kết thúc khi phát hiện bất thường. Đợt B dùng tài khoản khác, sau khi sửa cơ chế phân nhóm và xác minh lại nhật ký; đã đủ thời gian theo dõi theo kế hoạch. Cả hai đợt đều **không phát hiện cấp trùng**. Không nhập kết quả từ tình huống hoặc đợt kiểm thử khác vào kết luận này.

### 7.5. Cấu phần đầu ra của sản phẩm mẫu

Hồ sơ mẫu tiếp theo nối đầu vào tới khuyến nghị bằng năm thành phần có thể bàn giao:

1. Hồ sơ quyết định cho việc **mở rộng giao diện mới**, chỉ rõ phần có thể bàn giao dù chưa được mở rộng.
2. Bảng kiểm bao phủ phạm vi, bốn luồng, chất lượng dữ liệu, lợi ích, phiên bị văng, người xác nhận và quay lui. Chưa có tên người thật thì ghi vai trò dự kiến và đánh dấu cần phân công.
3. Danh sách bằng chứng còn thiếu, phân biệt dữ kiện đề bài với hồ sơ kỹ thuật và chữ ký chưa được cung cấp.
4. Kiểm tra sai lệch từ phân nhóm tới hiển thị, phép tính chênh lệch và khoảng tin cậy 95% xấp xỉ ở B, tỷ lệ phiên bị văng từng nhóm B.
5. Khuyến nghị dưới dạng bản nháp, kèm điều kiện mở lại thử nghiệm. Không tự ghi phê duyệt, thực hiện quay lui hoặc chạy lại đã xong.

## 8. Hồ sơ đầu ra hoàn chỉnh của sản phẩm mẫu

```text
Mã tình huống: quyet-dinh-ra-mat
Sản phẩm: Hành Trình Sao; mùa M01; nhiệm vụ Q01; phần thưởng 100 vàng
Đối tượng quyết định: mở rộng giao diện nhận thưởng mới, không phải duyệt UAT toàn dự án
Phiên bản/cấu hình thật: chưa được cung cấp; phải bổ sung trước xác nhận thực tế
Phạm vi bắt buộc: quyền nhận một lần, trạng thái, lấy lại kết quả, đối soát và đo lường
Phần có thể hoãn: hoạt ảnh ăn mừng và bộ lọc lịch sử theo DA01
Hồ sơ có thể chuẩn bị bàn giao: vấn đề, phạm vi PRD, tiêu chí bốn luồng, báo cáo thử, mục chặn
Khuyến nghị: dừng mở rộng và quay về giao diện ổn định sau khi xác minh phương án chuyển
Mục chặn đã biết: RL06 không đạt; các xác nhận và hồ sơ còn thiếu xem bảng RL01–RL11
Điều phối: vai trò PM đề xuất, chưa phân công tên thật
Người có quyền quyết định và thời điểm xác nhận: chưa được cung cấp
Ngày phát hành mới: chưa thống nhất; không suy ra từ việc giao muộn 10 ngày làm việc
Trạng thái: bản nháp học tập; chưa gửi, chưa phê duyệt, chưa xác nhận đã quay lui hoặc thử lại
```

### 8.1. Đọc dữ liệu trước khi xác nhận sẵn sàng

**Đợt A:** tỷ lệ phân nhóm là 6.000/10.000 = 60% và 4.000/10.000 = 40%, lệch thiết kế 50/50 ngay từ đầu. Đây là tín hiệu phải điều tra cơ chế phân nhóm và tính đầy đủ của dữ liệu trước khi diễn giải tác động. Không sửa bằng cách chỉ giữ tài khoản có bản ghi hiển thị, và không cộng A vào B.

Kiểm tra chuỗi dữ liệu theo từng nhóm: số được phân nhóm, số đủ điều kiện, số có bản ghi hiển thị, số thấy xác nhận trong cửa sổ 60 giây và số phiên bị văng. Tìm bản ghi thiếu, lặp, sai nhóm, sai mốc bắt đầu và sai liên kết giữa tài khoản/quyền nhận. Bản ghi giao diện cần được đối chiếu với nguồn nghiệp vụ, không thay thế nguồn đó.

**Đợt B:** chia nhóm 5.000/5.000 đúng số lượng thiết kế trong dữ liệu đề bài. Tỷ lệ có bản ghi hiển thị là 4.950/5.000 = 99% ở nhóm cũ và 4.940/5.000 = 98,8% ở nhóm mới. Có lần lượt 50 và 60 tài khoản không có bản ghi hiển thị. Tỷ lệ phân nhóm cân bằng không tự chứng minh mọi khâu ghi nhận đã hoàn hảo; vẫn cần hồ sơ đối chiếu phần thiếu.

Nếu chỉ dùng người có bản ghi hiển thị, tỷ lệ sẽ thành 3.500/4.950 ≈ 70,71% và 3.750/4.940 ≈ 75,91%. Khi khả năng có bản ghi liên quan tới trải nghiệm hoặc phiên bị văng, cách loại tài khoản này có thể tạo sai lệch lựa chọn. Giữ mẫu số đã phân nhóm cho chỉ số chính và điều tra thiếu nhật ký riêng; không tự gán một xác nhận thành công chưa quan sát được.

**Kết quả chỉ số chính ở B:**

```text
p_cũ = 3.500 / 5.000 = 0,70
p_mới = 3.750 / 5.000 = 0,75
Chênh lệch = p_mới - p_cũ = 0,05 = 5 điểm phần trăm

SE ≈ căn(0,75 × 0,25 / 5.000 + 0,70 × 0,30 / 5.000)
   ≈ 0,008916
Khoảng tin cậy 95% xấp xỉ:
0,05 ± 1,96 × 0,008916
≈ [0,0325; 0,0675]
≈ [3,25; 6,75] điểm phần trăm
```

Đây là xấp xỉ cho chênh lệch hai tỷ lệ độc lập theo đơn vị tài khoản, phù hợp với thiết kế trong đề. Mức tăng quan sát và cận dưới xấp xỉ đều cao hơn ngưỡng 2 điểm phần trăm. “5 điểm phần trăm” không phải “tăng 5% tương đối”. Kết quả chỉ phản ánh nhìn thấy xác nhận đúng hạn trong phạm vi thử, không chứng minh người chơi hoàn thành thêm nhiệm vụ hoặc hệ thống cấp thưởng nhanh hơn.

**Điều kiện bảo vệ ở B:**

- Cũ: 30/5.000 = **0,6%** phiên bị văng.
- Mới: 70/5.000 = **1,4%** phiên bị văng, vượt ngưỡng **1%**.

Mẫu số dùng được như trên vì mỗi tài khoản trong đề có đúng một phiên đủ điều kiện. Không dùng số bản ghi hiển thị để tính tỷ lệ phiên bị văng. Dù chỉ số chính tốt và chưa phát hiện cấp trùng, nhóm mới vẫn vi phạm điều kiện bảo vệ; khuyến nghị là **dừng mở rộng và trở về giao diện ổn định trong khi xác minh nguyên nhân**.

### 8.2. Bảng kiểm minh họa đã điền theo mức bằng chứng hiện có

Các đầu mối dưới đây là **vai trò đề xuất**, chưa được phân công bằng tên thật. Cụm “theo đề bài” là dữ kiện học tập, không phải liên kết tới một hồ sơ đã được người phụ trách ký. Không có dòng nào dưới đây tự cấp quyền phát hành.

| Mã | Điều kiện sẵn sàng | Mức | Đầu mối → người xác nhận dự kiến | Bằng chứng hiện có / cần có | Trạng thái hiện tại |
|---|---|---|---|---|---|
| RL01 | Phạm vi bắt buộc giữ đủ kiểm tra quyền, trạng thái và đối soát; ghi rõ hai mục hoãn | Chặn | PM → người quyết định sản phẩm | DA01 cho phép hoãn hoạt ảnh và bộ lọc; cần PRD/phạm vi được xác nhận | Có căn cứ, chờ xác nhận phạm vi |
| RL02 | Bốn trường hợp nhận thưởng đạt tiêu chí giao diện và nghiệp vụ | Chặn | QA → người xác nhận nghiệm thu | Có tiêu chí ở trên; GD01 chỉ bao phủ một tình huống thử của P01; cần báo cáo đầy đủ đúng bản dựng | Chờ bằng chứng đầy đủ |
| RL03 | Lần nhấn/yêu cầu nối được với cùng quyền nhận và bút toán, không đồng nhất các đơn vị | Chặn | Kỹ thuật → QA và đầu mối dữ liệu | Cần nhật ký liên kết và đối soát cho các trường hợp | Chờ bằng chứng |
| RL04 | Dữ liệu thử đủ tin cậy; A và B được lưu riêng | Chặn | Phân tích dữ liệu → người xác nhận dữ liệu | A lệch 60/40; B đã sửa phân nhóm, xác minh nhật ký theo đề; cần hồ sơ đối chiếu có phạm vi | Không dùng A làm căn cứ mở rộng; B chờ xác nhận hồ sơ |
| RL05 | Mức cải thiện chính đủ giá trị, tính trên mọi tài khoản phân nhóm | Chặn về giá trị sản phẩm | Phân tích dữ liệu → PM | B: +5 điểm, khoảng xấp xỉ 3,25–6,75 điểm; cần báo cáo tái lập phép tính | Đạt theo dữ kiện bài tập, chưa có xác nhận thực tế |
| RL06 | Tỷ lệ phiên bị văng không vượt 1% | Chặn an toàn | Kỹ thuật → người phụ trách độ ổn định | B: nhóm mới 1,4%, nhóm cũ 0,6% | **Không đạt, chặn mở rộng** |
| RL07 | Không phát hiện cấp trùng, có cách kiểm tra sổ thưởng đúng quyền nhận | Chặn an toàn | Kỹ thuật nghiệp vụ → người xác nhận đối soát | A và B không phát hiện cấp trùng theo đề; cần hồ sơ phạm vi kiểm tra | Có kết quả quan sát, cần xác nhận hồ sơ; tiếp tục giám sát |
| RL08 | Quay về giao diện ổn định mà giữ nguyên 100 vàng đã cấp hợp lệ và khả năng lấy lại kết quả | Chặn phục hồi | Vận hành/kỹ thuật → người quyết định ứng phó | Cần cấu hình đích, người có quyền, kiểm tra tương thích trạng thái và kết quả diễn tập | Chưa có bằng chứng đã thực hiện/diễn tập |
| RL09 | Có người trực, ngưỡng cảnh báo, quyền dừng và cách xử lý người dùng chưa thấy kết quả | Chặn vận hành | Vận hành → người phụ trách ca ra mắt | Cần lịch trực và hướng dẫn hỗ trợ; chưa được cung cấp | Chờ phân công và xác nhận |
| RL10 | Quyết định ghi rõ phạm vi, mục chặn, chữ ký và điều kiện mở lại | Chặn quyết định | PM → người có quyền phát hành | Bản nháp khuyến nghị dưới đây; chưa có phê duyệt | Chưa quyết định chính thức |
| RL11 | Hoạt ảnh và bộ lọc được loại khỏi phạm vi hiện tại, có nơi theo dõi phần hoãn | Có thể hoãn | PM → người xác nhận phạm vi | DA01 là căn cứ; cần người nhận và mốc xem lại | Đề xuất hoãn, không đánh dấu hoàn thành |

Không tính “10/11 dòng đã có nội dung” thành tỷ lệ sẵn sàng. Chỉ một mục chặn không đạt, như RL06, cũng đủ ngăn hành động mở rộng đang được xem xét.

### 8.3. Phương án quay lui đề xuất cho Q01

Đây là kế hoạch cần được giao người thực hiện và kiểm chứng, không phải báo cáo đã quay lui:

1. Dừng tăng phạm vi giao diện mới theo quyền ứng phó đã được thống nhất; giữ lại số liệu và dấu vết của đợt B.
2. Xác nhận đích giao diện ổn định và cách chuyển đúng nhóm người dùng. Nếu cơ chế chuyển chưa sẵn sàng, ghi đây là chặn khôi phục và xử lý theo thẩm quyền, không tuyên bố đã khôi phục.
3. Chuyển về giao diện ổn định sau khi xác minh khả năng xử lý trạng thái hiện có; không thay đổi các quyền nhận hợp lệ, không xóa bút toán, không trừ lại 100 vàng đã cấp.
4. Kiểm tra người dùng nhận đúng giao diện, luồng lấy lại kết quả vẫn hoạt động, số dư khớp sổ và không có cấp trùng. Giám sát tỷ lệ phiên bị văng sau chuyển theo cửa sổ và người trực đã thống nhất.
5. Ghi thời điểm, cấu hình trước/sau, người thực hiện và bằng chứng xác minh. Chỉ cập nhật “đã quay lui và xác minh” khi thật sự có kết quả.
6. Điều tra và kiểm tra bản sửa trước khi xin thử lại. Không lấy kết quả của bản cũ để xác nhận sẵn sàng cho bản sửa mới.

### 8.4. Bản nháp khuyến nghị gửi nhóm dự án

> **Bản nháp, chưa gửi và chưa được phê duyệt**
>
> Chào nhóm,
>
> Đề xuất chưa mở rộng giao diện nhận thưởng Q01 mới. Ở đợt B, tỷ lệ tài khoản thấy xác nhận trong 60 giây tăng từ 70% lên 75%, chênh 5 điểm phần trăm, với khoảng tin cậy 95% xấp xỉ 3,25–6,75 điểm. Tuy nhiên, tỷ lệ phiên bị văng của nhóm mới là 1,4%, vượt ngưỡng 1%; nhóm cũ là 0,6%. Hai đợt chưa phát hiện cấp trùng.
>
> Đề xuất dừng mở rộng và quay về giao diện ổn định trong khi xác minh nguyên nhân. Việc chuyển giao diện phải giữ nguyên phần thưởng 100 vàng đã cấp hợp lệ, quyền nhận một lần ở mùa M01 và khả năng lấy lại kết quả. Chưa có bằng chứng trong hồ sơ này rằng việc quay lui đã được thực hiện hoặc xác minh.
>
> Phần có thể chuẩn bị bàn giao là mô tả vấn đề, phạm vi PRD, tiêu chí bốn trường hợp, báo cáo thử và danh sách mục còn chặn. Việc nghiệm thu bản dựng cần bằng chứng riêng. Có thể hoãn hoạt ảnh ăn mừng và bộ lọc lịch sử theo DA01; vẫn phải giữ kiểm tra quyền, hiển thị trạng thái và đối soát số dư. Đối tác chậm 10 ngày làm việc không làm thay đổi các yêu cầu bắt buộc này.
>
> Chỉ đề xuất mở lại thử sau khi có bản sửa được kiểm tra, luồng nhận lại và mở lại ứng dụng đạt tiêu chí, sổ thưởng được đối soát, cơ chế phân nhóm/nhật ký được xác minh và phương án dừng/quay lui có người chịu trách nhiệm. Khi lập kế hoạch thử lại, cần xác định trước phạm vi, thời gian theo dõi, mẫu số, ngưỡng và người quyết định. Hiện chưa có bằng chứng một lần chạy lại mới đã hoàn tất hoặc đã được duyệt.
>
> Cần người có thẩm quyền xác nhận quyết định, phân công từng mục còn mở và chốt mốc xem lại.

### 8.5. Phân tích thiết kế và nhánh biên

- **Tách hành động khỏi trạng thái tài liệu:** Hồ sơ có thể chuẩn bị bàn giao trong khi mở rộng bị chặn. Cách này giữ được tiến độ làm rõ vấn đề và phạm vi, nhưng không biến bàn giao thành quyền phát hành.
- **Tách bằng chứng giao diện khỏi sổ thưởng:** RL02 và RL03 đòi cả quan sát người chơi lẫn đối soát quyền/bút toán. Nhờ vậy một video xác nhận đẹp không che việc cấp trùng, và một bút toán đúng không bị coi là bằng chứng người chơi đã thấy kết quả.
- **Giữ mục chặn độc lập với lợi ích:** RL05 ghi nhận +5 điểm phần trăm, còn RL06 vẫn không đạt vì 1,4% lớn hơn 1%. Không tính điểm trung bình giữa hai dòng, vì chúng trả lời hai câu hỏi quyết định khác nhau.
- **Không nâng cấp bằng chứng đơn lẻ thành nghiệm thu chung:** GD01 chỉ cho biết trường hợp thử của P01. Bảng giữ trạng thái chờ cho bốn luồng và tên người xác nhận, nên không lẫn thử giao diện với nghiệm thu UAT toàn dự án.

**Nhánh ngoại lệ:** Nếu cấu hình giao diện ổn định không đọc được trạng thái của thưởng đã cấp, RL08 vẫn là chặn phục hồi. Khuyến nghị dừng mở rộng không đồng nghĩa báo cáo đã chuyển thành công; cần người có quyền xử lý phương án tương thích, giữ bút toán 100 vàng và cách lấy lại kết quả, rồi thu bằng chứng xác minh trước khi ghi “đã quay lui”. Không khắc phục bằng cách xóa quyền nhận hoặc thu hồi thưởng hợp lệ.

## 9. Dùng lại biểu mẫu trong công việc hằng ngày

Bắt đầu danh sách kiểm tra khi chốt phạm vi, không chờ sát ngày ra mắt. Với từng yêu cầu cốt lõi trong PRD, hỏi “bằng chứng nào khiến người xác nhận dám ký?” và “nếu thất bại thì chặn hành động nào?”. Dùng câu trả lời để tạo dòng kiểm tra và phân công ngay.

Trước buổi quyết định, người điều phối rà các ô thiếu tên, thiếu bằng chứng, khác phiên bản hoặc chưa ghi kết luận. Sau quyết định, tiếp tục cập nhật các mục giám sát và phục hồi; giữ riêng lịch sử phê duyệt cũ với bằng chứng mới.

Một danh sách kiểm tra ra mắt tốt làm rõ cả điều đã biết lẫn điều chưa biết. Giá trị của nó nằm ở khả năng đưa ra quyết định có trách nhiệm, đặc biệt khi chỉ số tăng trưởng đẹp nhưng sản phẩm chưa đủ an toàn để mở rộng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| “10/11 dòng đã điền, sẵn sàng 91%” | Đếm tiến độ thay kết luận; một mục chặn an toàn không đạt bị che trong tỷ lệ trung bình | Giữ trạng thái từng dòng và tổng hợp theo mục chặn. Sai: mở vì gần đủ. Đúng: RL06 không đạt thì không mở rộng, dù mọi dòng khác đã có nội dung |
| Ghi “bốn luồng đã đạt” từ video một lần nhận và GD01 | Lẫn bằng chứng quan sát giao diện với đối soát nghiệp vụ, đồng thời suy rộng từ P01 sang toàn bộ kịch bản | Lập ma trận bốn luồng, tách hai cột giao diện/nghiệp vụ, ghi đúng bản dựng; để các ô chưa có kết quả ở trạng thái chờ bằng chứng |
| Ghi “QA đồng ý” thay người xác nhận, hoặc coi PM đã giao việc là đã duyệt phát hành | Trách nhiệm cá nhân và quyền quyết định chưa rõ; không biết ai chịu trách nhiệm khi có tranh chấp | Trong bản nháp ghi vai trò và “cần phân công”; trước quyết định thật bổ sung tên, thời điểm và phạm vi xác nhận. Giữ chữ ký quyết định phát hành riêng với chữ ký kiểm tra |
| Chỉ chia số xác nhận cho người có bản ghi hiển thị | Loại người bị thiếu nhật ký sau phân nhóm có thể tạo sai lệch lựa chọn, làm đẹp tỷ lệ | Với B giữ mẫu số 5.000 mỗi nhóm: 70% và 75%; lập mục điều tra riêng cho 50 và 60 tài khoản thiếu bản ghi, không tự tính họ thành công |
| Mở rộng vì cận dưới lợi ích vượt 2 điểm phần trăm | Chỉ xét lợi ích, bỏ điều kiện bảo vệ đã định trước; người dùng tiếp tục gặp phiên bị văng quá ngưỡng | Ghi hai kết luận riêng: lợi ích đạt theo dữ kiện, ổn định không đạt do 1,4% vượt 1%. Khuyến nghị dừng mở rộng, không hạ ngưỡng sau khi xem kết quả |
| “Quay lui” bằng cách xóa quyền nhận hoặc trừ lại 100 vàng | Đồng nhất đổi giao diện với đảo nghiệp vụ, gây mất quyền lợi hợp lệ hoặc mở lại quyền nhận sai | Chỉ đổi phạm vi/cấu hình giao diện theo thẩm quyền; giữ bút toán và quyền đã nhận, kiểm tra lấy lại kết quả và đối soát. Hồ sơ xử lý cấp sai, nếu có, là việc riêng theo thẩm quyền |
| Ghi “đã chạy lại đạt, đã duyệt” khi mới có kế hoạch sửa | Đánh đồng kế hoạch với kết quả rồi tự nâng thành phê duyệt; bản mới chưa được kiểm chứng đã bị mở | Ghi “chờ kiểm tra bản sửa”, chỉ rõ bằng chứng và người xác nhận cần có. Không dùng B của bản trước làm bằng chứng cho lần thử lại chưa xảy ra |

## Bài thực hành

Bốn bài dưới đây dùng dữ kiện học tập của `quyet-dinh-ra-mat`; có thể giải độc lập, không yêu cầu thao tác trên ứng dụng hoặc liên hệ nhóm thật. Các vai trò trong đáp án đều là đề xuất nếu chưa có người được giao.

### Bài 1. Chuyển phạm vi thành điều kiện đạt

**Đầu vào:** DA01 cho biết đối tác giao muộn 10 ngày làm việc; được hoãn hoạt ảnh ăn mừng và bộ lọc lịch sử. Kiểm tra quyền nhận, hiển thị trạng thái và đối soát số dư phải có trước ra mắt. Chưa có ngày phát hành mới hoặc tên người xác nhận.

**Đầu ra:** Viết năm dòng bảng kiểm tương ứng năm hạng mục, mỗi dòng có điều kiện đạt, mức chặn/có thể hoãn, đầu mối, người xác nhận dự kiến, bằng chứng cần thu và trạng thái. Viết thêm một câu xử lý ngày ra mắt; không biến phần hoãn thành phần đã hoàn thành.

### Bài 2. Xử lý bằng chứng mất phản hồi và nhấn lại

**Đầu vào:** P01 đã được cấp 100 vàng cho Q01 ở mùa M01 nhưng mất phản hồi. GD01 chỉ ghi nhận hai yêu cầu cùng quyền Q01 và một bút toán 100 vàng; PV01/PV02 là phỏng vấn giả lập về nút còn sáng và nhu cầu thấy số vàng đã cộng. Mỗi tài khoản chỉ được nhận Q01 một lần trong mùa. Chưa có báo cáo kiểm tra giao diện mất phản hồi hoặc mở lại ứng dụng.

**Đầu ra:** Viết hai dòng chặn cho mất phản hồi và mở lại ứng dụng. Tách quan sát giao diện khỏi kiểm tra nghiệp vụ; ghi bằng chứng còn thiếu, vai trò thu/xác nhận và trạng thái. Đề xuất chuỗi định danh để nối lần nhấn, yêu cầu, quyền nhận và bút toán mà không tạo quyền mới khi nhấn lại; nêu giới hạn của GD01.

### Bài 3. Kiểm tra gói dữ liệu trước quyết định

**Đầu vào:** Thiết kế chia đều theo tài khoản, mỗi tài khoản có một phiên đủ điều kiện. A có 6.000 tài khoản cũ và 4.000 mới, kết thúc khi phát hiện bất thường. B độc lập với A, sau khi sửa phân nhóm và xác minh nhật ký, đã đủ thời gian theo dõi: mỗi nhóm 5.000 tài khoản; cũ có 4.950 bản ghi hiển thị, 3.500 xác nhận trong 60 giây và 30 phiên bị văng; mới tương ứng 4.940, 3.750 và 70. Không phát hiện cấp trùng. Mẫu số chỉ số chính gồm mọi tài khoản phân nhóm, đếm tối đa một lần; ngưỡng giá trị 2 điểm phần trăm, dừng khi phiên bị văng vượt 1% hoặc phát hiện cấp trùng.

**Đầu ra:** Lập ghi chú kiểm tra A và phần thiếu ở B; tính tỷ lệ chính, chênh lệch, khoảng tin cậy 95% xấp xỉ cho chênh lệch hai tỷ lệ độc lập, tỷ lệ phiên bị văng từng nhóm. Giải thích vì sao không gộp A/B hoặc chỉ giữ người có bản ghi hiển thị; kết luận riêng về lợi ích và điều kiện bảo vệ.

### Bài 4. Thiết kế bản ghi quyết định và nhánh phục hồi

**Đầu vào:** Giao diện nhận Q01 mới ở mùa M01 có mức cải thiện B là 5 điểm phần trăm, khoảng tin cậy xấp xỉ 3,25–6,75 điểm; tỷ lệ phiên bị văng mới 1,4%, cũ 0,6%, ngưỡng dừng là vượt 1%. Không phát hiện cấp trùng. Phần thưởng 100 vàng đã cấp hợp lệ phải được giữ. Hồ sơ chưa cung cấp tên người quyết định, cấu hình đích ổn định, diễn tập quay lui, kết quả kiểm tra bản sửa hoặc lần thử lại. Có thể chuẩn bị bàn giao mô tả vấn đề, phạm vi PRD, tiêu chí bốn luồng và báo cáo thử; DA01 cho phép hoãn hoạt ảnh và bộ lọc.

**Đầu ra:** Viết bản ghi quyết định nháp gồm hành động đang xét, khuyến nghị, mục chặn, phần bàn giao/hoãn, người và bằng chứng còn thiếu. Kèm kế hoạch phục hồi có kích hoạt, quyền quyết định, đích cần xác minh, bảo vệ quyền lợi, kiểm tra sau chuyển và điều kiện xin thử lại. Nêu cách ghi trạng thái nếu giao diện đích không đọc được kết quả thưởng đã cấp. Không ghi đã gửi, đã duyệt, đã quay lui hoặc đã thử lại.

## Đáp án gợi ý

<details>
<summary>Đáp án bốn bài thực hành</summary>

### Bài 1

| Hạng mục / điều kiện đạt | Mức | Đầu mối → người xác nhận dự kiến | Bằng chứng cần thu | Trạng thái |
|---|---|---|---|---|
| Kiểm tra đúng quyền theo tài khoản, M01 và Q01; không tạo quyền mới vì nhấn lại | Chặn | Kỹ thuật nghiệp vụ → QA phụ trách nghiệp vụ | Kết quả kiểm tra và đối soát theo quyền, đúng bản dựng | Chờ bằng chứng và phân công tên |
| Người chơi thấy trạng thái đang kiểm tra/kết quả đúng, lấy lại được kết quả khi mất phản hồi | Chặn | Kỹ thuật giao diện → QA phụ trách trải nghiệm | Báo cáo kịch bản, quan sát giao diện, mốc sự kiện | Chờ bằng chứng và phân công tên |
| Số dư và bút toán thưởng 100 vàng khớp | Chặn | Kỹ thuật nghiệp vụ → người xác nhận đối soát | Hồ sơ nối quyền nhận, bút toán và số dư | Chờ bằng chứng và phân công tên |
| Hoạt ảnh ăn mừng được loại rõ khỏi phạm vi hiện tại, có đầu mối/mốc xem lại | Có thể hoãn | PM → người xác nhận phạm vi | DA01 và xác nhận phạm vi; nơi theo dõi phần hoãn | Đề xuất hoãn, chưa hoàn thành |
| Bộ lọc lịch sử được loại rõ khỏi phạm vi hiện tại, có đầu mối/mốc xem lại | Có thể hoãn | PM → người xác nhận phạm vi | DA01 và xác nhận phạm vi; nơi theo dõi phần hoãn | Đề xuất hoãn, chưa hoàn thành |

Ngày phát hành mới **chưa thống nhất**, cần ghi thành việc phải chốt; không tự cộng 10 ngày làm việc vào một ngày gốc chưa có. Ba dòng đầu bảo vệ lời hứa cốt lõi, hai dòng cuối chỉ giảm phạm vi theo căn cứ được phép, nên không được đánh dấu cả năm “đạt”.

### Bài 2

| Dòng chặn | Quan sát giao diện cần đạt | Kiểm tra nghiệp vụ cần đạt | Bằng chứng, người và trạng thái |
|---|---|---|---|
| Mất phản hồi sau cấp | Hiện đang kiểm tra, lấy lại được kết quả và số vàng đã cộng, không báo sai là chưa nhận | Giữ bút toán 100 vàng; yêu cầu lấy lại cùng quyền nhận không thêm lần cấp | Cần kết quả kịch bản có mốc sự kiện nối sổ thưởng; kỹ thuật thu, QA/đầu mối đối soát xác nhận dự kiến; chờ bằng chứng và tên thật |
| Mở lại ứng dụng | Khôi phục hoặc kiểm tra được kết quả thay vì mắc kẹt vĩnh viễn | Quyền đã nhận và số dư vẫn khớp sau mở lại, không sinh quyền mới | Cần báo cáo trước/sau mở lại đúng bản dựng và đối soát; QA thu, người phụ trách nghiệp vụ xác nhận dự kiến; chờ bằng chứng và tên thật |

Chuỗi đề xuất: mã tài khoản hạn chế truy cập + M01 + Q01 → định danh quyền nhận ổn định; mã từng lần nhấn → mã từng yêu cầu/thử lại → cùng định danh quyền nhận → bút toán cấp; sự kiện hiển thị tham chiếu luồng/quyền đó và mốc đủ điều kiện. Ghi nhóm thử và phiên để truy tới mẫu số, nhưng không lấy mã nhấn làm quyền nhận. Chỉ lưu trường cần thiết và giới hạn người truy cập.

GD01 hỗ trợ nhận định hẹp rằng hai yêu cầu thử của P01 chỉ có một bút toán 100 vàng; không chứng minh các trường hợp giao diện đã đạt hoặc toàn hệ thống không bao giờ cấp trùng. PV01/PV02 nêu nhu cầu, không thay báo cáo nghiệm thu. Tách các đơn vị giúp kiểm tra cả tính đúng nghiệp vụ lẫn điều người dùng thực sự thấy.

### Bài 3

- **A:** phân nhóm 60/40 trái thiết kế 50/50; điều tra phân nhóm và chuỗi dữ liệu trước diễn giải tác động. Không gộp A với B vì đây là hai tập tài khoản độc lập, cơ chế đã được sửa giữa hai đợt.
- **B, tính đầy đủ:** có bản ghi hiển thị 99% cũ và 98,8% mới, thiếu tương ứng 50 và 60 tài khoản. Đối chiếu từ phân nhóm → phiên đủ điều kiện → hiển thị → xác nhận đúng hạn, tìm thiếu/lặp/sai nhóm/sai mốc và liên kết quyền/bút toán. Chia đều không tự chứng minh mọi nhật ký đều đúng.
- **Lợi ích:** cũ = 3.500/5.000 = 70%; mới = 3.750/5.000 = 75%; chênh = 5 điểm phần trăm. SE ≈ căn(0,70 × 0,30/5.000 + 0,75 × 0,25/5.000) ≈ 0,008916; khoảng 95% ≈ 0,05 ± 1,96 × 0,008916 = 3,25–6,75 điểm phần trăm. Mức tăng và cận dưới xấp xỉ cao hơn 2 điểm theo quy ước bài.
- **Bảo vệ:** 30/5.000 = 0,6% cũ; 70/5.000 = 1,4% mới, vi phạm ngưỡng vượt 1%. Mẫu số phiên bằng tài khoản ở đây do mỗi tài khoản có đúng một phiên đủ điều kiện. Chưa phát hiện cấp trùng không loại bỏ vi phạm phiên bị văng.

Chỉ giữ người có bản ghi sẽ cho khoảng 70,71% và 75,91%, loại bỏ tài khoản sau phân nhóm và có thể tạo sai lệch nếu việc mất nhật ký gắn với trải nghiệm. Giữ mẫu số 5.000, điều tra phần thiếu riêng. Khuyến nghị **dừng mở rộng và quay về giao diện ổn định theo kế hoạch được xác minh**, không suy lợi ích thành tăng hoàn thành nhiệm vụ hoặc tăng tốc ghi sổ.

### Bài 4

**Bản ghi nháp:** Đang xét mở rộng giao diện Q01 mới, M01. Khuyến nghị chưa mở rộng, trở về giao diện ổn định trong khi xác minh nguyên nhân; căn cứ chặn là 1,4% lớn hơn 1%, dù lợi ích +5 điểm và chưa phát hiện cấp trùng. Có thể chuẩn bị bàn giao tài liệu vấn đề, phạm vi, tiêu chí bốn luồng và báo cáo; hoãn hoạt ảnh/bộ lọc theo DA01, không hoãn quyền nhận, trạng thái và đối soát. Chờ tên người quyết định, xác nhận đúng bản dựng và hồ sơ phục hồi; chưa có quyết định chính thức.

**Kế hoạch phục hồi đề xuất:** kích hoạt theo ngưỡng phiên bị văng đã vi phạm; vận hành/kỹ thuật là đầu mối dự kiến, cần giao tên người có quyền dừng và chuyển cấu hình. Dừng tăng phạm vi, giữ dấu vết B; xác minh cấu hình ổn định, tính tương thích trạng thái và người được chuyển; chuyển theo thẩm quyền, giữ nguyên quyền nhận hợp lệ, bút toán 100 vàng và khả năng lấy lại kết quả. Sau chuyển phải kiểm tra giao diện thực nhận, kết quả và số dư, đối soát không cấp trùng, giám sát phiên bị văng theo cửa sổ có người trực, lưu bằng chứng trước khi ghi hoàn tất.

Nếu giao diện đích không đọc được thưởng đã cấp, ghi **chặn phục hồi, chưa xác minh chuyển thành công** và giao xử lý tương thích, không xóa bút toán để làm sạch trạng thái. Chỉ xin thử lại sau kiểm tra bản sửa, mất phản hồi/nhấn lại/mở lại, đối soát sổ, phân nhóm/nhật ký và kế hoạch dừng có người phụ trách; xác định trước phạm vi, mẫu số, thời gian, ngưỡng và người quyết định. Không ghi lần thử lại đã chạy hoặc đạt vì chưa có bằng chứng. Cách ghi này giữ riêng khuyến nghị, thực hiện và phê duyệt.

</details>

## Câu hỏi tự kiểm tra

1. Ba vai trò người thực hiện, người xác nhận và người quyết định phát hành khác nhau ở trách nhiệm nào?
2. Vì sao một dấu “đạt” cần cả phiên bản, phạm vi và thời điểm bằng chứng, thay vì chỉ một đường dẫn báo cáo?
3. Điều gì phải xảy ra với các mục liên quan khi cơ chế lấy lại kết quả vừa thay đổi nhưng bằng chứng vẫn của bản cũ?
4. Vì sao một video giao diện không đủ chứng minh chỉ có một bút toán thưởng, còn sổ thưởng đúng chưa đủ chứng minh người chơi thấy xác nhận?
5. Bàn giao tài liệu và tiêu chí nghiệm thu có đồng nghĩa cho phép mở rộng giao diện hoặc nghiệm thu UAT toàn dự án không?
6. Theo quy ước “dừng nếu vượt 1%”, tỷ lệ phiên bị văng đúng 1% có tự làm mục này vi phạm không; có tự cho phép phát hành không?
7. Vì sao phải ghi rõ “chưa gửi”, “chưa phê duyệt”, “chưa chạy lại” thay vì chỉ ghi “đang xử lý”?

<details>
<summary>Đáp án bảy câu hỏi tự kiểm tra</summary>

1. Người thực hiện tạo/thu kết quả; người xác nhận kiểm chứng theo điều kiện đạt; người có thẩm quyền quyết định có cho phép hành động cụ thể hay không sau khi xem toàn bộ mục chặn. Một người có thể kiêm vai trò nếu được giao rõ, nhưng không được ngầm biến giao việc thành phê duyệt.
2. Một báo cáo có thể đúng cho cấu hình, môi trường hoặc thời điểm khác. Ba thuộc tính này giúp xác định bằng chứng còn áp dụng cho quyết định hiện tại, tránh ký nhầm kết quả cũ.
3. Đưa các mục mất phản hồi, lấy lại kết quả và mở lại chịu ảnh hưởng về chờ bằng chứng, kiểm tra bản mới rồi xác nhận lại. Giữ lịch sử cũ thay vì sửa kết quả cũ thành đạt cho bản mới, vì đối tượng được chứng minh đã thay đổi.
4. Video chứng minh quan sát phía người dùng ở lần chạy đó, không đếm đầy đủ bút toán; sổ chứng minh nghiệp vụ nhưng không ghi nhận chắc chắn việc người dùng đã nhìn thấy. Cần liên kết hai nguồn bằng quyền nhận và dấu vết luồng mà vẫn giữ riêng từng kết luận.
5. Không. Đây là các hành động và phạm vi khác nhau; chuẩn bị bàn giao được tài liệu không loại bỏ mục chặn an toàn, không tự tạo quyền mở rộng và không thay chữ ký nghiệm thu UAT toàn dự án.
6. Đúng 1% không phải “vượt 1%”, nên riêng điều kiện đó chưa kích hoạt theo câu chữ của đề. Tuy nhiên vẫn phải xét cấp trùng, dữ liệu, bằng chứng, các mục chặn khác và người có quyền quyết định; chạm ngưỡng không tự cấp phép phát hành.
7. Mỗi cụm phân biệt một việc chưa xảy ra với việc đang lập kế hoạch. “Đang xử lý” có thể khiến người đọc tưởng thư đã gửi hoặc bản sửa đã đạt; trạng thái rõ ngăn hành động tiếp theo dựa trên một phê duyệt/kết quả không có thật.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ hành động được xét: bàn giao, thử giới hạn, mở rộng hay phát hành rộng; kèm bản dựng/cấu hình và phạm vi người dùng, hoặc ghi thiếu như một mục chặn.
- [ ] Liệt kê đủ kiểm tra quyền nhận, trạng thái và đối soát; phần hoãn có căn cứ DA01, người nhận và mốc xem lại, không được đánh dấu hoàn thành thay cho hoãn.
- [ ] Mỗi dòng có điều kiện đạt, mức chặn, đầu mối, người xác nhận và bằng chứng; tên còn thiếu được đánh dấu cần phân công trước xác nhận thật.
- [ ] Ma trận đủ bốn luồng thành công, mất phản hồi, nhấn lại và mở lại; quan sát giao diện và kiểm tra sổ thưởng được ghi riêng, đúng phiên bản.
- [ ] Chuỗi tài khoản/nhóm/phiên tới lần nhấn, yêu cầu, quyền M01–Q01, bút toán và hiển thị kiểm tra được; mỗi đơn vị có định danh phù hợp, dữ liệu thu tối thiểu và quyền xem được giới hạn.
- [ ] A và B lưu riêng; rà chuỗi phân nhóm tới hiển thị, ghi rõ 50/60 tài khoản thiếu bản ghi ở B và kế hoạch đối chiếu, không loại họ khỏi mẫu số chính.
- [ ] Báo cáo B tái lập được tỷ lệ 70%/75%, chênh +5 điểm và khoảng 95% xấp xỉ 3,25–6,75 điểm; không diễn giải thành tăng hoàn thành nhiệm vụ hay tăng tốc cấp thưởng.
- [ ] Đọc riêng điều kiện bảo vệ: mới 1,4% so với ngưỡng vượt 1% và trạng thái không phát hiện cấp trùng; ghi RL06 không đạt, không lấy lợi ích để bù vi phạm.
- [ ] Kế hoạch quay lui nêu người có quyền, cấu hình đích và tương thích trạng thái, giữ thưởng hợp lệ, kiểm tra sau chuyển và người trực; thiếu bằng chứng thì không ghi đã khôi phục.
- [ ] Bản ghi quyết định có người có thẩm quyền, thời điểm và phạm vi xác nhận thật; nếu chưa có thì giữ nháp, chưa gửi/chưa phê duyệt và không tự tính ngày phát hành mới.
- [ ] Điều kiện xin thử lại đòi bằng chứng bản sửa, các luồng nhận lại, đối soát, phân nhóm/nhật ký và kế hoạch dừng; không dùng kết quả B để chứng nhận lần chạy lại chưa thực hiện.

## Tài liệu tham khảo

- [Google SRE Book: Reliable Product Launches at Scale](https://sre.google/sre-book/reliable-product-launches/). Tra cứu vai trò điều phối và cách xây dựng quy trình/checklist ra mắt đáng tin cậy; dùng để thiết kế mục xác nhận và trách nhiệm trong hồ sơ.
- [Google SRE Workbook: Canarying Releases](https://sre.google/workbook/canarying-releases/). Tra cứu phát hành giới hạn, đánh giá bản thay đổi và tích hợp kết quả vào quyết định triển khai; dùng để rà phạm vi thử, giám sát và phục hồi.
- [Microsoft Research: Diagnosing Sample Ratio Mismatch in A/B Testing](https://www.microsoft.com/en-us/research/articles/diagnosing-sample-ratio-mismatch-in-a-b-testing/). Tra cứu lệch tỷ lệ phân nhóm và nguyên nhân mất người dùng qua các giai đoạn thử nghiệm; dùng để thiết kế mục kiểm tra dữ liệu trước đọc lợi ích.

Các mức 60 giây, 2 điểm phần trăm và 1% trong bài thuộc dữ kiện học tập của `quyet-dinh-ra-mat`, không phải ngưỡng phổ quát do các nguồn trên quy định.
