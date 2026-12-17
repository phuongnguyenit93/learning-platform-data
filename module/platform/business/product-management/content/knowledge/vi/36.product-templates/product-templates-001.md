# Viết Product Brief một trang cho vấn đề người chơi không biết mình đã nhận thưởng hay chưa

> **Trọng tâm bài học:** Viết Product Brief một trang để nhóm cùng chọn đúng vấn đề nhận thưởng Q01 và thống nhất phạm vi cần kiểm chứng trước ra mắt M01. **Nguyên tắc cốt lõi:** Tách điều người chơi nhìn thấy khỏi bằng chứng ghi sổ, đồng thời phân biệt dữ kiện, giả thuyết và quyết định còn chờ duyệt.

## Mục tiêu học tập

- Viết phát biểu vấn đề từ PV01/PV02 mà không đánh đồng mất phản hồi với chưa cấp thưởng.
- Phân loại bằng chứng ban đầu, giả thuyết giải pháp và đề xuất đánh đổi phạm vi theo DA01.
- Soạn brief một trang có quyết định, phạm vi, phép đo và điều kiện dừng kiểm chứng được.
- Xử lý trường hợp nhấn lại hoặc mở lại ứng dụng bằng cách phân biệt lần nhấn, quyền nhận và bút toán.
- Rút gọn nội dung mà vẫn giữ mẫu số, mốc 60 giây và ranh giới giữa brief với PRD, kiểm thử và phê duyệt.

## Product Brief giúp chốt điều gì?

Product Brief là bản tóm tắt định hướng sản phẩm để những người cùng làm trả lời được: **đang giải quyết vấn đề nào, cho ai, vì sao đáng làm, phạm vi tối thiểu là gì và dựa vào đâu để quyết định đi tiếp**. Một trang buộc người viết chọn thông tin quyết định thay vì chép toàn bộ nghiên cứu, yêu cầu và kế hoạch triển khai.

Trong quản lý sản phẩm, brief nối bước xác định vấn đề và kiểm chứng giả thuyết với bước ưu tiên, lập lộ trình và chuẩn bị ra mắt. Với giao diện nhận thưởng, mục tiêu không chỉ là làm nút đẹp hơn. Nhóm cần thống nhất cách giúp người chơi nhận biết kết quả đáng tin cậy, kể cả khi kết quả cấp thưởng đã tồn tại nhưng phản hồi không đến được giao diện.

Brief không thay thế các tài liệu sau:

| Tài liệu | Câu hỏi chính | Với nhận thưởng Q01 |
|---|---|---|
| Product Brief | Vì sao làm, làm đến đâu, kiểm chứng thế nào? | Có ưu tiên làm rõ kết quả nhận thưởng trước M01 không? |
| PRD | Sản phẩm phải hành xử ra sao trong từng trường hợp? | Khi mất phản hồi, nhấn lại hay mở lại ứng dụng thì hiển thị và xử lý gì? |
| Thiết kế kỹ thuật | Hệ thống thực hiện yêu cầu bằng cách nào? | Cách tra lại quyền nhận và bảo đảm không ghi sổ hai lần |
| Kế hoạch kiểm thử và ra mắt | Xác minh gì, ai quyết định, khi nào dừng? | Bằng chứng kiểm thử, người có quyền duyệt và điều kiện mở rộng |

Một brief có thể nêu các điều kiện nghiệm thu trọng yếu, nhưng không nên chứa mọi trạng thái màn hình hoặc đặc tả sự kiện chi tiết.

## 1. Đọc đúng tình huống trước khi điền mẫu

Bài thực hành sử dụng nhánh **bằng chứng ban đầu, trước khi ra mắt** của tình huống `quyet-dinh-ra-mat`. Sản phẩm giả định là trò chơi Hành Trình Sao, đang chuẩn bị mùa M01.

Dữ kiện được cung cấp:

- Người chơi hoàn thành trận; máy chủ đã cấp **100 vàng cho Q01**, nhưng phản hồi bị mất.
- Ở giao diện cũ, người chơi có thể bấm lại khi chưa biết kết quả. Bản mới hiển thị trạng thái đang kiểm tra và cho phép lấy lại kết quả.
- Cùng một tài khoản chỉ được nhận thưởng Q01 **một lần trong mùa**.
- PV01 là phỏng vấn giả lập: “Tôi thấy nút vẫn sáng nên tưởng mình chưa nhận được.”
- PV02 là phỏng vấn giả lập: “Tôi muốn xem số vàng đã cộng trước khi thoát màn.”
- GD01 là sổ giao dịch thử: hai yêu cầu của P01 trỏ cùng quyền Q01, nhưng chỉ có một bút toán cộng 100 vàng.
- DA01 là thông báo dự án: đối tác giao muộn **10 ngày làm việc**. Nhóm có thể hoãn hoạt ảnh ăn mừng và bộ lọc lịch sử; kiểm tra quyền nhận, hiển thị trạng thái và đối soát số dư phải có trước khi ra mắt.

Đây là dữ liệu học tập, không phải bằng chứng vận hành thật hay xác nhận đã ra mắt. Hai phỏng vấn không cho biết mức phổ biến của vấn đề. Một sổ giao dịch thử không chứng minh mọi trường hợp đều chống cấp trùng. Đối tác giao muộn 10 ngày làm việc cũng không đồng nghĩa ngày ra mắt đã được dời đúng 10 ngày.

Tình huống còn có hai đợt thử độc lập A và B phục vụ các quyết định sau thử nghiệm. **Không đưa kết quả của chúng vào brief trước thử nghiệm dưới nhãn “bằng chứng ban đầu”, không cộng gộp chúng và không dùng chúng để giả lập một phê duyệt đã có.** Nếu brief được cập nhật sau thử nghiệm, phải đổi mốc bằng chứng và ghi rõ đó là phiên bản sau thử nghiệm. Một pilot giới hạn phạm vi, hai đợt thử A/B và Project UAT mô phỏng là các nguồn kiểm chứng khác nhau, không thay thế nhau. Nhánh bằng chứng ban đầu này không cung cấp kết quả pilot hay Project UAT; không được viết chúng đã đạt hoặc đã cho phép ra mắt.

### Tách ba lớp thông tin

| Lớp | Có thể viết | Không được suy diễn |
|---|---|---|
| Người chơi quan sát | Nút vẫn sáng; người chơi chưa thấy kết quả và muốn biết số vàng đã cộng | Người chơi đã kiểm tra được sổ giao dịch |
| Bằng chứng hệ thống trong mẫu thử | GD01 có hai yêu cầu, cùng một quyền nhận, một bút toán +100 vàng | Có hai lần nhận thưởng; hoặc hệ thống thật chắc chắn không bao giờ cấp trùng |
| Giả thuyết sản phẩm | Trạng thái đang kiểm tra và khả năng lấy lại kết quả có thể giảm sự không chắc chắn | Giải pháp chắc chắn tăng giữ chân hoặc doanh thu |

Trong tình huống mất phản hồi, ba mốc **hoàn thành Q01**, **ghi sổ thưởng** và **nhìn thấy xác nhận** khác nhau. Brief phải giữ được sự phân biệt đó. Người chơi chưa thấy xác nhận không có nghĩa họ chưa đủ điều kiện hoặc chưa được cộng vàng.

## 2. Biến quan sát thành phát biểu vấn đề

Một phát biểu hữu ích có bốn thành phần:

> Khi **[bối cảnh]**, **[nhóm người dùng]** không thể **[việc họ cần làm/biết]**, vì **[khoảng trống đã có bằng chứng]**. Điều này gây ra **[hệ quả đã quan sát hoặc rủi ro được ghi rõ]**.

Áp dụng cho Q01:

> Sau khi hoàn thành trận và đủ điều kiện nhận thưởng Q01 trong M01, người chơi không biết lần nhận thưởng đã có kết quả hay chưa khi phản hồi bị mất. Giao diện cũ vẫn cho phép bấm lại mà chưa làm rõ trạng thái. PV01 cho thấy người chơi có thể hiểu nhầm mình chưa nhận; PV02 cho thấy nhu cầu xem số vàng đã cộng trước khi rời màn. Chưa có dữ liệu để định lượng mức phổ biến hoặc tác động đến giữ chân.

Câu này nêu đúng vấn đề mà không khóa nhóm vào một giải pháp duy nhất. Sau đó mới đưa ra hướng giải quyết: cho biết đang kiểm tra, lấy lại kết quả và hiển thị xác nhận có căn cứ.

Nguyên tắc biên tập: nêu điều đã biết bằng câu khẳng định; dùng “giả thuyết”, “đề xuất” hoặc “cần xác minh” cho phần chưa biết.

## 3. Khung Product Brief một trang

Một trang tốt có thể dùng bảy khối ngắn. Mỗi khối phải phục vụ một quyết định, không chỉ điền cho đủ ô.

| Khối | Nội dung tối thiểu | Câu hỏi để tự cắt gọn |
|---|---|---|
| Tiêu đề, trạng thái và quyết định | Vấn đề, mốc áp dụng, bản nháp hay đã duyệt, việc cần thống nhất | Người đọc biết cần quyết gì ngay từ đầu chưa? |
| Người dùng và vấn đề | Ai, lúc nào, không biết/không làm được gì | Có đang tả tính năng thay cho vấn đề không? |
| Bằng chứng | Mã nguồn bằng chứng, kết luận và giới hạn | Dữ kiện này có thực sự hỗ trợ vấn đề không? |
| Kết quả và giả thuyết | Thay đổi mong muốn ở người dùng; hướng giải quyết dự kiến | Có phân biệt kết quả với sản phẩm bàn giao không? |
| Phạm vi | Bắt buộc, hoãn và ngoài phạm vi | Nếu thiếu nguồn lực, điều gì vẫn phải giữ? |
| Đo lường và giới hạn an toàn | Chỉ số chính, mẫu số, ngưỡng, điều kiện dừng | Có thể đạt chỉ số chính bằng cách gây hại ở nơi khác không? |
| Rủi ro và bước tiếp theo | Điều chưa biết, nội dung cần xác minh, người duyệt chưa xác nhận | Có đang biến dự kiến thành cam kết không? |

Mẫu trống để sử dụng lại:

```text
PRODUCT BRIEF: [vấn đề và phạm vi]
Trạng thái/mốc bằng chứng: [bản nháp; trước hay sau thử nghiệm]
Quyết định cần thống nhất: [nêu lựa chọn cần thống nhất]

Người dùng và vấn đề: [ai gặp trở ngại gì và khi nào]
Bằng chứng, giới hạn: [mã bằng chứng và điều chưa suy ra được]
Kết quả mong muốn và giả thuyết: [thay đổi cần kiểm chứng]

Phạm vi bắt buộc: [các điều kiện không được cắt bỏ]
Hoãn/ngoài phạm vi: [đề xuất hoãn và ranh giới]
Đo thành công và điều kiện dừng: [chỉ số, mẫu số, mốc đo và ngưỡng]

Rủi ro, điều chưa biết: [cần xác minh điều gì]
Bước tiếp theo/người có quyền duyệt: [đề xuất hoặc chưa xác nhận]
```

Không có tên người phụ trách hoặc ngày duyệt trong dữ kiện thì ghi “chưa xác nhận”. Không tự gán tên, ngày ra mắt, ngân sách hay chữ ký để tài liệu trông hoàn chỉnh.

## 4. Sản phẩm mẫu: Product Brief để dùng riêng trên một trang

Khối từ tiêu đề đến “Bước tiếp theo” dưới đây là phần brief. Các diễn giải và bảng kiểm trong bài học nằm ngoài trang đó. Khi dàn trang, giữ chữ dễ đọc; nếu tràn trang, bỏ lời giải thích lặp thay vì thu nhỏ chữ hoặc bỏ điều kiện dừng.

---

### PRODUCT BRIEF: Làm rõ kết quả nhận thưởng Q01

**Trạng thái:** Bản nháp trước ra mắt M01, chưa phê duyệt.  
**Quyết định cần thống nhất:** Ưu tiên luồng xác nhận và lấy lại kết quả Q01; đề xuất hoãn hoạt ảnh ăn mừng, bộ lọc lịch sử.

**Vấn đề và người dùng.** Người chơi Hành Trình Sao đã hoàn thành trận và đủ điều kiện Q01 có thể chưa biết kết quả nhận thưởng khi phản hồi mất. Máy chủ đã cấp 100 vàng nhưng giao diện cũ vẫn cho bấm lại. Cần giúp người chơi biết trạng thái có căn cứ trước khi rời màn, không tạo cảm giác phải nhận thêm lần nữa.

**Bằng chứng.** PV01/PV02 là phỏng vấn giả lập: nút sáng gây hiểu nhầm chưa nhận; người chơi muốn thấy số vàng đã cộng. GD01 là sổ thử: hai yêu cầu P01 cùng quyền Q01 chỉ tạo một bút toán +100 vàng. Chưa biết quy mô vấn đề. DA01 báo đối tác muộn 10 ngày làm việc, chưa xác nhận thay đổi ngày ra mắt.

**Giả thuyết và kết quả.** Hiển thị đang kiểm tra và cho phép lấy lại kết quả đã có sẽ giúp người chơi nhìn thấy xác nhận đúng hạn. Không coi trạng thái giao diện là bằng chứng tự thân của việc ghi sổ; không coi giả thuyết này đã được kiểm chứng.

**Phạm vi.** Bắt buộc có kiểm tra quyền nhận, trạng thái rõ ràng và đối soát số dư. Luồng phải bao phủ thành công, mất phản hồi, nhấn lại và mở lại ứng dụng. Một tài khoản chỉ nhận Q01 một lần trong M01; nhấn lại không tạo quyền mới. Đề xuất hoãn hoạt ảnh ăn mừng và bộ lọc lịch sử theo DA01. Chưa mở rộng sang phần thưởng hay mùa khác.

**Đo lường và an toàn.** Theo thiết kế bài tập, chỉ số chính là tỷ lệ tài khoản thấy xác nhận trong 60 giây từ lúc đủ điều kiện, trên mọi tài khoản đã phân nhóm, tối đa một lần mỗi tài khoản. Mức cải thiện tối thiểu có giá trị: 2 điểm phần trăm. Dừng mở rộng nếu tỷ lệ phiên bị văng vượt 1% hoặc phát hiện cấp trùng. Nối lần nhấn, quyền nhận và bằng chứng ghi sổ để kiểm chứng xác nhận. Đây là kế hoạch đo, chưa phải kết quả.

**Điều chưa biết và bước tiếp theo.** Cần xác minh nội dung trạng thái, độ đầy đủ nhật ký và khả năng khôi phục sau mở lại. Đề xuất hoàn thiện PRD, đo lường và kiểm thử bốn trường hợp trước quyết định ra mắt. Người có quyền duyệt, lịch thử và ngày ra mắt chưa xác nhận; brief này không phải lệnh mở rộng.

---

### Vì sao bản mẫu giữ được trọng tâm?

- **Không hứa thay đổi kinh doanh chưa có cơ sở.** Kết quả trước mắt là người chơi thấy xác nhận đúng hạn, không phải doanh thu tăng một tỷ lệ tự đặt.
- **Nêu đánh đổi cụ thể.** Phần có thể hoãn là hoạt ảnh ăn mừng và bộ lọc lịch sử, không phải kiểm tra quyền hay đối soát.
- **Giữ nguyên ranh giới bằng chứng.** GD01 chứng minh điều xảy ra trong mẫu thử, không trở thành lời bảo đảm toàn hệ thống.
- **Không biến tài liệu thành phê duyệt.** Phạm vi hoãn là đề xuất phù hợp DA01; người có thẩm quyền và lịch vẫn để mở.
- **Đặt an toàn cạnh chỉ số chính.** Một giao diện có thể làm tăng xác nhận nhìn thấy nhưng vẫn không đủ điều kiện mở rộng nếu gây văng vượt ngưỡng.

### Nhánh ngoại lệ: chưa lấy lại được kết quả khi mở lại

Nếu phản hồi đầu đã mất và lần tra sau khi mở lại vẫn chưa xác minh được kết quả, brief không được đổi vấn đề thành “chưa có vàng”. Giữ yêu cầu trạng thái đang kiểm tra và đường lấy lại kết quả; chuyển quy tắc chờ/tra lại chi tiết sang PRD. Không tạo quyền Q01 mới để giải quyết sự chậm trễ và không hiện xác nhận đã nhận dựa riêng vào dữ liệu trên máy. Đây là yêu cầu cần kiểm thử, chưa phải kết quả đã đạt.

## 5. Những chi tiết phải có chỗ nối sang tài liệu khác

Brief ngắn không có nghĩa nhóm được bỏ qua những chi tiết quyết định tính đúng của sản phẩm. Có thể giữ một câu tóm tắt trên trang và chuyển phần triển khai sang PRD hoặc kế hoạch đo lường.

### Bốn trường hợp làm ranh giới phạm vi

Bảng sau là hướng làm rõ yêu cầu, **không phải kết quả kiểm thử đã đạt**:

| Trường hợp | Điều người chơi cần quan sát | Điều hệ thống cần có bằng chứng xác minh |
|---|---|---|
| Thành công | Xác nhận rõ đã nhận 100 vàng cho Q01 trong M01 khi có kết quả xác thực | Quyền nhận và bút toán tương ứng; số dư được đối soát |
| Mất phản hồi | Trạng thái đang kiểm tra, không khẳng định “chưa nhận”; có đường lấy lại kết quả | Tra được kết quả cho cùng quyền Q01 dù phản hồi đầu không đến giao diện |
| Nhấn lại | Tiếp tục kiểm tra hoặc xem lại cùng kết quả, không ngụ ý có phần thưởng mới | Nhiều lần nhấn/yêu cầu không tạo thêm bút toán cho cùng quyền nhận |
| Mở lại ứng dụng | Khôi phục việc kiểm tra rồi hiển thị kết quả đã xác minh, không dựa riêng vào trạng thái cũ lưu trên máy | Truy vấn lại được quyền nhận và kết quả tương ứng qua lần mở ứng dụng khác |

Nếu chưa xác minh được kết quả, giao diện phải diễn đạt sự chưa chắc chắn. Không nên hiện “đã nhận” chỉ vì người chơi bấm nút, cũng không nên hiện “nhận thất bại” chỉ vì hết thời gian chờ phản hồi.

GD01 cho biết có một bút toán +100 vàng, nhưng không cung cấp tổng số dư cuối cùng của P01 hay các giao dịch khác. Vì vậy không điền một số dư tự nghĩ ra vào brief hoặc tiêu chí nghiệm thu.

### Nối bằng chứng mà không đếm nhầm lần nhấn thành quyền nhận

Một mô hình khái niệm đề xuất cho kế hoạch đo lường; các mũi tên biểu thị mối nối dữ liệu, không phải mọi sự kiện đều xảy ra cùng lúc:

```mermaid
flowchart TD
    A["Tài khoản đã phân nhóm"] --> B["Quyền nhận: tài khoản, M01, Q01"]
    B --> C["Lần nhấn hoặc yêu cầu 1"]
    B --> D["Lần nhấn hoặc yêu cầu 2"]
    C --> E["Tra cùng quyền nhận"]
    D --> E
    E --> F["Bằng chứng một bút toán +100 vàng"]
    F --> G["Phản hồi có đến giao diện?"]
    G -->|Có| H["Hiển thị xác nhận đã kiểm chứng"]
    G -->|Không| I["Đang kiểm tra hoặc lấy lại kết quả"]
    I --> E
    A --> J["Mẫu số: mọi tài khoản đã phân nhóm"]
    H --> K["Tính tối đa một xác nhận đúng hạn mỗi tài khoản"]
    J --> K
```

Các tên khóa dưới đây là **đề xuất mô tả**, không phải khẳng định hệ thống đã triển khai:

- `attempt_id`: phân biệt mỗi lần nhấn hoặc yêu cầu; hai lần nhấn có thể khác mã.
- `entitlement_id`: đại diện cùng quyền nhận Q01 của một tài khoản trong M01; không thay đổi chỉ vì nhấn lại hoặc mở lại ứng dụng.
- `ledger_entry_id`: tham chiếu bút toán cấp thưởng, dùng đối chiếu kết quả. Sự kiện giao diện không thay thế bút toán.
- Mốc đủ điều kiện và mốc hiển thị xác nhận: phục vụ tính cửa sổ 60 giây. Cần quy định cách đồng bộ mốc thời gian và phát hiện bản ghi thiếu trước khi dùng số liệu.

Brief chỉ cần nêu yêu cầu nối bằng chứng. Tên sự kiện, trường dữ liệu, thời gian lưu và cách bảo vệ định danh thuộc đặc tả đo lường. Ví dụ bảng phân tích không cần chứa tên thật hay thông tin liên hệ của người chơi.

**Hai quy tắc đếm khác nhau:**

1. Chống cấp trùng xét quyền nhận của tài khoản theo phần thưởng và mùa. Hai yêu cầu cho cùng quyền không được trở thành hai lần cấp.
2. Chỉ số xác nhận xét tối đa một lần cho mỗi tài khoản trong thử nghiệm theo thiết kế đã cho. Hai lần hiển thị không trở thành hai tài khoản thành công.

Không dùng số lần bấm làm mẫu số của tỷ lệ tài khoản thấy xác nhận. Không loại người thiếu bản ghi hiển thị khỏi mẫu số mọi tài khoản đã phân nhóm. Việc thiếu bản ghi cũng có thể liên quan đến lỗi cần phát hiện, không chỉ là dữ liệu “không dùng được”.

### Diễn giải chỉ số đúng mức

Trong bài tập, mỗi tài khoản có một phiên đủ điều kiện. Chỉ số chính được viết đầy đủ là:

```text
Tỷ lệ xác nhận đúng hạn
= Số tài khoản có xác nhận nhận thưởng hiển thị trong 60 giây từ lúc đủ điều kiện
  / Tổng số tài khoản đã được phân nhóm
```

Đây là chỉ số **nhìn thấy xác nhận theo dữ liệu ghi nhận**, không đo trực tiếp người chơi đã hiểu hay tin tưởng kết quả. Có thể đề xuất thêm quan sát thao tác hoặc câu hỏi kiểm tra hiểu biết, nhưng phải ghi là kiểm chứng bổ sung, chưa có kết quả.

“Cải thiện 2 điểm phần trăm” là chênh lệch tuyệt đối. Ví dụ minh họa thuần túy: từ 70% lên 72% là tăng 2 điểm phần trăm, không phải tăng tương đối 2%. Ví dụ này không phải dữ liệu kết quả của brief trước thử nghiệm.

Ngưỡng văng 1% là quy ước của bài tập. Điều kiện “vượt 1% thì dừng” không có nghĩa đạt đúng 1% là tự động được duyệt ra mắt. Nhóm vẫn cần kiểm tra tính hợp lệ của dữ liệu, cấp trùng, yêu cầu chức năng và thẩm quyền quyết định.

## 6. Cách biên tập để thực sự còn một trang

Thực hiện theo thứ tự, không bắt đầu bằng việc căn lề:

1. **Viết câu quyết định trước.** Người đọc cần thống nhất phạm vi, đồng ý kiểm chứng hay chọn phương án? Với bản trước ra mắt này, cần thống nhất ưu tiên luồng xác nhận và phần có thể hoãn, chưa thể tuyên bố thử nghiệm thành công.
2. **Giữ một vấn đề chính.** Không ghép thêm toàn bộ lịch sử giao dịch, kinh tế vàng hoặc tăng tương tác mùa giải nếu không có trong đề.
3. **Gắn mỗi kết luận với đúng bằng chứng.** PV01/PV02 hỗ trợ nhu cầu hiểu trạng thái; GD01 hỗ trợ phân biệt yêu cầu và cấp thưởng; DA01 hỗ trợ đánh đổi phạm vi.
4. **Rút gọn mô tả giao diện thành kết quả cần đạt.** “Có thể lấy lại kết quả đáng tin cậy” phù hợp brief hơn danh sách màu sắc, kích thước và vị trí nút.
5. **Giữ mẫu số và điều kiện dừng.** Đừng rút “mọi tài khoản đã phân nhóm” thành “người dùng có dữ liệu” vì sẽ đổi nghĩa phép đo.
6. **Đưa chi tiết sang tài liệu nối tiếp.** Bảng trạng thái, đặc tả sự kiện và ca kiểm thử đầy đủ đi vào PRD hoặc kế hoạch chuyên biệt. Không tự tạo liên kết tài liệu chưa tồn tại.
7. **Đọc như người chưa tham gia dự án.** Họ phải phân biệt được điều đã quan sát, điều đang đề xuất và điều còn chờ xác minh.

Không bỏ chữ “giả lập”, “sổ thử”, “đề xuất” hoặc “chưa phê duyệt” chỉ để tiết kiệm chỗ. Những từ đó bảo vệ ý nghĩa của tài liệu.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Viết “người chơi không được nhận thưởng” | Lấy trạng thái màn hình thay cho ghi sổ, làm nhóm ưu tiên sai lỗi cấp thưởng | Đổi thành “người chơi chưa biết kết quả”; dẫn GD01 có một bút toán +100 vàng trong sổ thử |
| Đưa “cần thêm hoạt ảnh ăn mừng” thành phát biểu vấn đề | Khóa giải pháp trước khi nêu nhu cầu; hoạt ảnh không xác minh được kết quả | Viết nhu cầu biết vàng đã cộng trước khi rời màn theo PV02, rồi ghi hoạt ảnh là phần đề xuất hoãn |
| Ghi hai lần nhấn của P01 thành 200 vàng | Đếm nỗ lực thao tác như quyền nhận, làm sai cả yêu cầu lẫn phân tích | Nêu hai yêu cầu trỏ cùng quyền Q01/M01, GD01 chỉ có một bút toán +100 vàng |
| Hứa màn mới sẽ tăng doanh thu hoặc khẳng định đa số người chơi gặp lỗi | Suy rộng từ hai phỏng vấn giả lập sang hiệu quả kinh doanh chưa đo | Viết “chưa biết mức phổ biến; giả thuyết làm rõ trạng thái cần kiểm chứng”, không tự thêm tỷ lệ |
| Cắt kiểm tra quyền nhận vì đối tác trễ | Biến áp lực lịch thành đánh đổi trái DA01, tăng rủi ro cấp sai | Giữ kiểm tra quyền, trạng thái và đối soát; chỉ đề xuất hoãn hoạt ảnh và bộ lọc, không tự dời ngày ra mắt |
| Chỉ lấy tài khoản có bản ghi hiển thị làm mẫu số | Loại người có thể đang gặp lỗi, khiến tỷ lệ xác nhận trông tốt hơn | Ghi mẫu số mọi tài khoản đã phân nhóm; thiếu bản ghi cần điều tra, không tự loại; giữ mốc đủ điều kiện |
| Viết “đã duyệt ra mắt” hoặc đưa kết quả A/B vào brief trước thử nghiệm | Trộn phiên bản bằng chứng với quyền quyết định; dễ bị hiểu như lệnh phát hành | Để “bản nháp, chưa phê duyệt”; nếu cập nhật sau thử thì lập phiên bản riêng và phân tích từng đợt, không gộp A/B |

## Bài thực hành

Bốn bài độc lập dưới đây tăng dần từ sửa câu đến tổng hợp brief. Chỉ dùng nhánh trước thử nghiệm; không cần suy diễn kết quả A/B để giải.

### Bài 1. Phân loại và sửa phát biểu

**Đầu vào:** PV01/PV02 là hai ghi nhận phỏng vấn giả lập; GD01 có hai yêu cầu P01 cùng quyền Q01/M01 và một bút toán +100 vàng. Bốn câu trong một bản nháp là: (a) “GD01 có một bút toán +100 vàng”; (b) “trạng thái đang kiểm tra sẽ giúp người chơi biết kết quả”; (c) “nên ưu tiên khả năng lấy lại kết quả trước hoạt ảnh”; (d) “toàn bộ người chơi bấm lại đều được cộng 200 vàng”.

**Đầu ra:** Bảng bốn dòng, mỗi dòng ghi loại thông tin: bằng chứng, giả thuyết, đề xuất quyết định hoặc suy diễn sai. Viết lại câu sai thành câu có căn cứ và nêu một giới hạn của GD01.

### Bài 2. Đánh đổi phạm vi khi phụ thuộc trễ

**Đầu vào:** DA01 báo đối tác muộn 10 ngày làm việc. Danh sách cần phân loại gồm kiểm tra quyền nhận, hiển thị trạng thái, đối soát số dư, hoạt ảnh ăn mừng và bộ lọc lịch sử. Chưa có người duyệt hay lịch ra mắt xác nhận.

**Đầu ra:** Bảng phân loại đủ năm hạng mục thành bắt buộc hoặc đề xuất hoãn, kèm lý do; thêm hai câu dùng trong brief về quyết định cần thống nhất và điều chưa được xác nhận. Không cộng 10 ngày vào ngày ra mắt chưa biết.

### Bài 3. Viết yêu cầu cho trường hợp mở lại

**Đầu vào:** Trong ca mất phản hồi Q01/M01, máy chủ đã cấp 100 vàng; giao diện chưa biết kết quả. Người chơi nhấn lại rồi mở lại ứng dụng. Quy tắc là một tài khoản chỉ nhận Q01 một lần trong mùa; chưa có bằng chứng lần tra sau mở lại đã trả về.

**Đầu ra:** Một đoạn tối đa bốn câu để đưa vào brief, phân biệt trải nghiệm, yêu cầu an toàn và việc cần kiểm chứng; một mô tả nối lần nhấn, quyền nhận và bút toán. Nêu rõ cách diễn đạt khi vẫn chưa xác minh được kết quả, không tự tạo tổng số dư hay tuyên bố kiểm thử đã đạt.

### Bài 4. Tổng hợp Product Brief một trang

Dùng đúng nhánh bằng chứng ban đầu của Hành Trình Sao nêu ở mục 1. Hãy viết một Product Brief một trang cho vấn đề người chơi không biết mình đã nhận thưởng Q01 trong M01 hay chưa.

Sản phẩm nộp là **một brief bản nháp trước ra mắt**, không phải thông điệp gửi ra ngoài và không phải báo cáo kết quả thử nghiệm. Brief cần có:

- Câu quyết định, người chơi gặp vấn đề và bối cảnh mất phản hồi.
- Bằng chứng PV01, PV02, GD01, DA01 và ít nhất một giới hạn bằng chứng.
- Giả thuyết giải pháp; phần bắt buộc và phần đề xuất hoãn khi đối tác muộn 10 ngày làm việc.
- Cách đo xác nhận trong 60 giây trên mọi tài khoản đã phân nhóm, ngưỡng cải thiện tối thiểu 2 điểm phần trăm và điều kiện dừng đã cho.
- Yêu cầu nối lần nhấn với cùng quyền nhận và bút toán, cùng các điểm chưa được xác nhận.

Không tự đặt ngày ra mắt, tổng số dư, tỷ lệ người chơi đang bối rối, số người được phỏng vấn ngoài hai ghi nhận, hoặc người đã phê duyệt. Không dùng bảng kết quả A/B để làm như chúng đã có tại thời điểm brief này được viết.

Ngoài trang brief, viết hai câu giải thích:

1. Vì sao hai lần nhấn của P01 không đồng nghĩa hai lần cấp 100 vàng?
2. Vì sao người chơi chưa thấy xác nhận không đủ để kết luận máy chủ chưa ghi sổ?

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** (a) là bằng chứng trong sổ thử; (b) là giả thuyết vì chưa có kết quả kiểm chứng tác dụng của trạng thái; (c) là đề xuất quyết định vì thứ tự ưu tiên còn cần thống nhất; (d) là suy diễn sai. Sửa (d) thành “Trong GD01, hai yêu cầu P01 trỏ cùng quyền Q01/M01 nhưng chỉ có một bút toán +100 vàng”. Giới hạn: một ca trong sổ thử không chứng minh mọi tài khoản hay mọi trường hợp đều không cấp trùng.

**Bài 2.**

| Hạng mục | Phân loại | Lý do |
|---|---|---|
| Kiểm tra quyền nhận | Bắt buộc | Giữ ràng buộc nhận đúng một lần theo DA01 |
| Hiển thị trạng thái | Bắt buộc | Giúp người chơi không phải suy đoán khi mất phản hồi |
| Đối soát số dư | Bắt buộc | Cần bằng chứng kết quả, không chỉ nút trên màn hình |
| Hoạt ảnh ăn mừng | Đề xuất hoãn | DA01 cho phép nhóm cân nhắc hoãn, không thay thế phần cốt lõi |
| Bộ lọc lịch sử | Đề xuất hoãn | Không phải điều kiện tối thiểu để biết kết quả Q01 trong ca này |

Hai câu phù hợp: “Đề xuất ưu tiên kiểm tra quyền nhận, trạng thái và đối soát, đồng thời hoãn hoạt ảnh và bộ lọc lịch sử. Người có quyền duyệt, ngày ra mắt và quyết định hoãn chưa được xác nhận.” Cách viết này nêu đánh đổi nhưng không tạo một phê duyệt hay lịch giả.

**Bài 3.** Đoạn gợi ý: “Sau khi nhận Q01/M01, người chơi có thể chưa biết kết quả do mất phản hồi. Nhấn lại hoặc mở lại phải cho phép lấy lại cùng kết quả, không tạo quyền nhận mới. Khi chưa xác minh được, giữ trạng thái đang kiểm tra thay vì khẳng định đã nhận hay thất bại. Cần kiểm chứng việc khôi phục và đối soát trước quyết định ra mắt.” Về dữ liệu, các lần nhấn có mã nỗ lực khác nhau nhưng cùng liên hệ một quyền nhận theo tài khoản/M01/Q01 và bằng chứng bút toán +100 vàng. Việc nối này cho phép phân biệt thao tác lặp với cấp thưởng lặp; chưa có bằng chứng phản hồi lần sau nên không được viết rằng người chơi đã thấy xác nhận.

**Bài 4.** Một brief tham khảo hoàn chỉnh nằm ở mục 4; người học được diễn đạt khác nhưng phải giữ đủ các khối và ranh giới bằng chứng. Tự đối chiếu như sau:

- **Vấn đề đúng:** không biết kết quả nhận thưởng, thay vì khẳng định không được cấp thưởng.
- **Bằng chứng đúng:** hai phỏng vấn được ghi là giả lập; GD01 được ghi là sổ thử, với một bút toán +100 vàng; chưa suy ra mức phổ biến hay hiệu quả kinh doanh.
- **Ưu tiên đúng:** giữ kiểm tra quyền nhận, hiển thị trạng thái và đối soát số dư. Hoạt ảnh ăn mừng và bộ lọc lịch sử là phần có thể đề xuất hoãn, chưa giả lập phê duyệt.
- **Phạm vi đúng:** bao phủ thành công, mất phản hồi, nhấn lại và mở lại ứng dụng. Mỗi tài khoản chỉ nhận Q01 một lần trong mùa, kể cả khi có nhiều lần thao tác.
- **Phép đo đúng:** mẫu số không chỉ gồm người có bản ghi hiển thị; thời gian bắt đầu từ lúc đủ điều kiện, không tự đổi sang lúc bấm nút hay lúc ghi sổ.
- **Giới hạn đúng:** dừng mở rộng khi văng vượt 1% hoặc có cấp trùng; chưa có kết quả và chưa có phê duyệt trong brief trước ra mắt.
- **Cấu trúc đúng:** trang brief tự đọc được; phần giải thích dài, đặc tả sự kiện và ma trận kiểm thử nằm ngoài trang.

Với hai câu giải thích, câu trả lời cần giữ hai ý: **lần nhấn là nỗ lực thao tác, quyền nhận mới là đơn vị được cấp một lần**; và **phản hồi đến giao diện có thể mất dù bút toán đã tồn tại**.

</details>

## Câu hỏi tự kiểm tra

1. Product Brief khác PRD ở loại quyết định và độ chi tiết nào?
2. Vì sao một giả thuyết giải pháp chưa được coi là bằng chứng chỉ vì có trích dẫn PV01?
3. “Tỷ lệ thấy xác nhận tăng 2 điểm phần trăm” có cho biết người chơi đã hiểu và tin kết quả không? Vì sao?
4. Nếu tỷ lệ phiên bị văng bằng đúng 1%, brief có cho phép tự động phê duyệt mở rộng không?
5. Khi brief không còn vừa một trang, nên chuyển nội dung nào sang tài liệu khác và giữ thông tin nào trên trang?
6. Hai đợt thử độc lập, pilot và Project UAT mô phỏng có thể dùng chung một kết luận “đã đủ điều kiện ra mắt” không? Vì sao?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Brief chốt vấn đề, kết quả, đánh đổi và hướng kiểm chứng; PRD mô tả hành vi cần đạt trong từng trường hợp. Vì vậy brief giữ bốn trường hợp phạm vi nhưng chuyển trạng thái và tiêu chí chi tiết sang PRD, không thay thế đặc tả.
2. PV01 hỗ trợ quan sát rằng nút sáng có thể gây hiểu nhầm trong ghi nhận giả lập. Nó chưa chứng minh trạng thái mới giải quyết được vấn đề, nên tác dụng của giải pháp vẫn cần kiểm chứng riêng.
3. Không. Chỉ số ghi nhận hiển thị đúng hạn trên mỗi tài khoản, không trực tiếp đo hiểu biết hay niềm tin; muốn kết luận về hai điều đó cần thiết kế kiểm chứng bổ sung. Điểm phần trăm cũng là chênh lệch tuyệt đối, không phải tỷ lệ tăng tương đối.
4. Không. Quy ước dừng do văng áp dụng khi vượt 1%; đúng 1% chỉ chưa kích hoạt điều kiện đó. Còn phải xét cấp trùng, độ tin cậy dữ liệu, hành vi chức năng và người có quyền quyết định; chưa có quyền tự duyệt.
5. Chuyển bảng trạng thái chi tiết, đặc tả sự kiện và ma trận kiểm thử sang PRD/kế hoạch đo hoặc kiểm thử. Giữ vấn đề, bằng chứng có giới hạn, quyết định, phạm vi tối thiểu, mẫu số, mốc đo và điều kiện dừng vì bỏ chúng làm đổi ý nghĩa quyết định.
6. Không. A và B là hai đợt độc lập nên phải giữ kết quả riêng; pilot kiểm chứng trong phạm vi giới hạn, còn Project UAT mô phỏng kiểm tra yêu cầu bằng kịch bản chấp nhận. Các loại bằng chứng không thay thế nhau và không tự tạo thẩm quyền ra mắt; trong brief trước thử nghiệm này cũng chưa có kết quả của chúng.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ “bản nháp trước ra mắt M01, chưa phê duyệt” và câu quyết định cần thống nhất.
- [ ] Phát biểu vấn đề là người chơi chưa biết kết quả, không viết máy chủ chưa cấp thưởng khi ca đã cấp 100 vàng.
- [ ] Gắn PV01/PV02 với phỏng vấn giả lập, GD01 với sổ thử và DA01 với thông báo phụ thuộc trễ.
- [ ] Ghi ít nhất một giới hạn bằng chứng; không suy ra mức phổ biến, doanh thu hay bảo đảm toàn hệ thống.
- [ ] Tách nhãn dữ kiện, giả thuyết và đề xuất; không đưa kết quả A/B hay kết quả pilot/UAT chưa có vào bằng chứng ban đầu.
- [ ] Giữ kiểm tra quyền nhận, hiển thị trạng thái và đối soát; đánh dấu hoạt ảnh/bộ lọc là đề xuất hoãn.
- [ ] Bao phủ thành công, mất phản hồi, nhấn lại và mở lại; nêu nhánh chưa xác minh được phải tiếp tục kiểm tra.
- [ ] Nêu một quyền Q01 mỗi tài khoản trong M01, nối lần nhấn với quyền nhận và bút toán, không suy ra tổng số dư.
- [ ] Viết đủ mẫu số mọi tài khoản đã phân nhóm, tối đa một xác nhận mỗi tài khoản và cửa sổ 60 giây từ lúc đủ điều kiện.
- [ ] Giữ mức cải thiện tối thiểu 2 điểm phần trăm; dừng mở rộng nếu văng vượt 1% hoặc phát hiện cấp trùng.
- [ ] Để người duyệt/lịch chưa xác nhận ở trạng thái chờ; chỉ đưa yêu cầu kiểm thử, không tự ghi chúng đã đạt.
- [ ] Giữ riêng khối brief trên một trang với chữ dễ đọc; đưa phần giải thích và đặc tả chi tiết ra ngoài, không bỏ ràng buộc để ép trang.

## Kết luận

Product Brief một trang có giá trị khi giúp nhóm cùng nhìn đúng vấn đề và quyết định đánh đổi phạm vi trên bằng chứng có giới hạn. Với Q01, điều quan trọng là phân biệt việc đã cấp thưởng với việc người chơi biết đã cấp thưởng, giữ an toàn cấp một lần, và viết rõ điều gì đang được đề xuất thay vì đã được phê duyệt. Trang brief tốt tạo điểm tựa cho PRD, kiểm thử và quyết định ra mắt, không thay thế chúng.

## Tài liệu tham khảo

Các nguồn dưới đây giúp tra cứu phương pháp viết; khung bảy khối trong bài là cách tổng hợp phục vụ tình huống học tập, không phải một chuẩn biểu mẫu bắt buộc. Dữ kiện Q01/M01 và các ngưỡng đo lấy từ tình huống đã cho, không phải từ các nguồn này.

1. [Atlassian Team Playbook — Project Poster](https://www.atlassian.com/team-playbook/plays/project-poster?tab=instructions): Tra cách tóm tắt vấn đề, phương án, kết quả mong muốn và giả định cần kiểm chứng trước khi triển khai; hữu ích khi chọn thông tin giữ trong brief.
2. [GOV.UK Service Manual — Learning about users and their needs](https://www.gov.uk/service-manual/user-research/start-by-learning-user-needs): Tra cách viết nhu cầu dựa trên nghiên cứu, dùng ngôn ngữ của người dùng và tập trung vào vấn đề thay vì khóa sẵn giải pháp.
3. [Atlassian Confluence — Product requirements document template](https://www.atlassian.com/software/confluence/templates/product-requirements/): Tra phần mục tiêu, thước đo thành công, giả định, câu hỏi mở và ngoài phạm vi để xác định nội dung cần nối từ brief sang PRD.
