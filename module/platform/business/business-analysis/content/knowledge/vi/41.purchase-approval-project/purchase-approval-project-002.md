# Dựng BPMN As-Is và xác nhận các vòng trả hồ sơ để bổ sung chứng từ

## Mục tiêu bài học

Trong dự án phê duyệt mua hàng, BA cần mô tả đúng cách công việc **đang diễn ra** trước khi đề xuất cách làm tốt hơn. Bài này giúp bạn:

- Xác định điểm bắt đầu, điểm kết thúc và trách nhiệm của từng bên trong quy trình hiện tại.
- Dựng BPMN As-Is thể hiện việc chọn cấp duyệt thủ công, kiểm tra chứng từ tại người duyệt và vòng trả hồ sơ rồi gửi lại.
- Xác nhận đường đi của từng nhánh bằng dữ kiện, đồng thời chỉ rõ phần nào mới là giả thuyết.
- Giữ nguyên dấu vết của phiếu qua nhiều lần gửi để việc đo thời gian chờ sau này không bỏ sót thời gian bổ sung.

Đầu ra là một mô hình hiện trạng có thể được các bên cùng kiểm tra. Đây chưa phải thiết kế To-Be, bảng DMN hay biên bản nghiệm thu hệ thống.

## 1. Tình huống và dữ liệu thực hành

### 1.1. Bối cảnh đã được cung cấp

Đây là tình huống giả lập của bộ phận mua hàng. Mục tiêu thay đổi là giảm ít nhất 30% thời gian chờ trung bình và không chuyển sai cấp duyệt trong mẫu nghiệm thu.

Quy trình hiện tại được mô tả như sau:

1. Nhân viên gửi phiếu đề nghị mua hàng.
2. Bộ phận mua hàng chọn cấp duyệt thủ công.
3. Người duyệt được chọn mới kiểm tra chứng từ.
4. Nếu thiếu chứng từ, phiếu được trả về người đề nghị để bổ sung, rồi đi lại từ đầu.
5. Phiếu đủ chứng từ được người duyệt xử lý đến quyết định cuối cùng.

Quy trình mục tiêu sẽ kiểm tra chứng từ **trước** khi chọn cấp duyệt. Không được đưa thay đổi này vào mô hình As-Is rồi gọi đó là hiện trạng.

### 1.2. Chính sách dùng để đối chiếu, không thay thế nhật ký thực tế

Các quy tắc chung của dự án gồm:

- Số tiền phải là số nguyên dương. Nếu thiếu, không nguyên hoặc không dương thì dừng và yêu cầu sửa số tiền trước khi gọi bảng quyết định, kể cả khi đồng thời thiếu chứng từ.
- Khi số tiền hợp lệ, hồ sơ thiếu chứng từ phải được trả bổ sung trước khi chọn cấp duyệt.
- Hồ sơ đủ chứng từ, dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ đúng 20.000.000 đồng trở lên do giám đốc duyệt.
- Người đề nghị không được tự duyệt. Nếu trùng vai trò, bộ phận mua hàng phải xử lý ủy quyền trước khi tiếp tục giao quyền thao tác.

Những quy tắc này là chuẩn để nhận ra chênh lệch và kiểm soát cần có. Dữ liệu hiện có **chưa xác nhận** quy trình cũ có bước kiểm tra số tiền hay xử lý ủy quyền ở đâu. Hãy đưa chúng vào danh sách cần xác minh, không tự thêm một bước đã vận hành vào As-Is. Riêng việc kiểm tra chứng từ sau khi chọn cấp là hiện trạng được đề bài mô tả, dù trái với thứ tự xử lý mục tiêu.

### 1.3. Mẫu trước thay đổi

| Phiếu | Số tiền (đồng) | Đủ chứng từ lần đầu | Gửi lần đầu | Quyết định cuối | Cấp nhận đầu tiên sau khi đủ chứng từ |
|---|---:|---|---|---|---|
| P01 | 19.999.999 | Có | 08h00 | 16h00 | Trưởng bộ phận |
| P02 | 20.000.000 | Có | 07h00 | 19h00 | Trưởng bộ phận |
| P03 | 20.000.001 | Có | 08h00 | 18h00 | Giám đốc |
| P04 | 12.000.000 | Không | 07h00 | 21h00 | Trưởng bộ phận |

Tất cả phiếu hoàn tất trong cùng ngày. P04 đã được bổ sung đủ chứng từ trước quyết định cuối. Mẫu chỉ có thời điểm gửi đầu và quyết định cuối, không có thời điểm từng lần trả, gửi lại hoặc chuyển người xử lý.

**Lưu ý đọc dữ liệu:** cột cấp nhận không phải toàn bộ lịch sử chuyển phiếu. Đặc biệt, từ dòng P04 không thể suy ra chính xác người nhận ở lần hồ sơ còn thiếu, số lần trả lại hay thời lượng từng vòng bổ sung.

### 1.4. Đề bài

Trước khi xem phần tự đối chiếu, hãy làm bốn việc:

1. Dựng một pool với các lane cho người đề nghị, bộ phận mua hàng, trưởng bộ phận và giám đốc.
2. Vẽ đường đi hiện tại, có cả nhánh đủ chứng từ và nhánh trả bổ sung ở hai cấp duyệt.
3. Lập bảng các điểm cần xác nhận về vòng trả hồ sơ; phân biệt điều đã biết với điều chưa có bằng chứng.
4. Đi bộ qua mô hình bằng P01, P02 và P04. Chỉ rõ mô hình nào vẫn cho phép quan sát được sai cấp của P02 mà không che giấu nó.

Phạm vi bài này chỉ là hiện trạng và vòng bổ sung chứng từ. Không cần thiết kế phương án CRM, lựa chọn nhà cung cấp hay giải các tình huống hoàn tiền và giao hàng của phần khác trong module.

## 2. Chốt ranh giới trước khi vẽ

Một sơ đồ có nhiều hình chưa chắc mô tả đúng quy trình. Trước hết, ghi rõ các quyết định về phạm vi:

| Nội dung | Phạm vi dùng trong bài | Điều cần làm rõ khi khảo sát thật |
|---|---|---|
| Bắt đầu | Người đề nghị bắt đầu gửi phiếu lần đầu | Bản nháp chưa gửi có nằm trong quy trình khác không? |
| Kết thúc | Quyết định cuối cùng đã được ghi nhận | Có các kết quả duyệt, từ chối hay hủy nào; kết quả nào là kết thúc thật? |
| Vòng bổ sung | Từ lúc bị trả vì thiếu chứng từ đến lúc gửi lại và được tiếp nhận lại | Có thời hạn bổ sung, bỏ cuộc hoặc hủy phiếu không? |
| Đối tượng theo dõi | Một phiếu nghiệp vụ qua các lần gửi | Hệ thống giữ mã phiếu hay tạo mã mới có liên kết với mã gốc? |
| Ngoài phạm vi | Đặt hàng, nhận hàng, thanh toán sau quyết định | Có bàn giao trạng thái cho hệ thống khác không? |

Trong mô hình nền của bài, dùng kết thúc trung tính là **“Đã ghi nhận quyết định cuối”**. Không tự thêm các nhánh từ chối, hủy hoặc quá hạn như thể chúng đã được xác nhận. Nếu phỏng vấn tìm được các kết quả này, bổ sung chúng vào phiên bản As-Is tiếp theo kèm nguồn.

Trả hồ sơ để bổ sung **không phải** hoàn tất xử lý phiếu. Nếu đặt end event tại bước trả bổ sung rồi bỏ mất đường gửi lại, mô hình sẽ làm đứt hành trình nghiệp vụ và dễ khiến người đọc tính thời gian chờ từ lần gửi sau cùng.

## 3. Chọn phần tử BPMN đúng ý nghĩa

### 3.1. Pool và lane

Trong tình huống này, các vai trò đều thuộc cùng một quy trình nội bộ, nên dùng một pool **“Phê duyệt mua hàng hiện tại”** và bốn lane:

- Người đề nghị: gửi phiếu, nhận yêu cầu bổ sung, bổ sung chứng từ và gửi lại.
- Bộ phận mua hàng: tiếp nhận, chọn cấp duyệt thủ công và chuyển hồ sơ.
- Trưởng bộ phận: kiểm tra chứng từ đối với phiếu được chuyển đến mình, trả bổ sung hoặc ra quyết định.
- Giám đốc: thực hiện các bước tương ứng đối với phiếu được chuyển đến mình.

Dùng **sequence flow** nối các bước giữa những lane này vì chúng cùng một pool. Không dùng message flow chỉ vì công việc đi từ người này sang người khác. Nếu phạm vi thực tế có đơn vị độc lập ở pool khác, khi đó mới mô hình hóa trao đổi giữa các participant bằng message flow.

### 3.2. Task, gateway và sự kiện

| Phần tử | Cách đặt tên trong bài | Điểm cần tránh |
|---|---|---|
| Start event | Bắt đầu gửi phiếu | Không vẽ một start event mới cho mỗi lần bổ sung trong cùng luồng đang theo dõi |
| Task | Chọn cấp duyệt thủ công | Không tự gắn loại service task hoặc khẳng định đã có tự động hóa |
| Exclusive gateway | Cấp đã được chọn? | Rẽ theo kết quả chọn thực tế, không rẽ theo ngưỡng tiền lý tưởng |
| Task | Kiểm tra chứng từ | Là hoạt động kiểm tra, khác với gateway phân nhánh theo kết quả |
| Exclusive gateway | Đủ chứng từ? | Hai nhánh Có/Không phải rõ ràng, không cho chạy đồng thời |
| Task | Trả hồ sơ, nêu chứng từ thiếu | Cho thấy ai trả và người đề nghị cần làm gì tiếp |
| Task | Bổ sung chứng từ | Không giả định một lần bổ sung luôn làm hồ sơ đầy đủ |
| End event | Đã ghi nhận quyết định cuối | Không coi trả bổ sung là kết thúc cuối của phiếu |

Tạm dùng task thông thường nếu chưa biết thao tác làm trên giấy, qua email hay trên một ứng dụng. Trong BPMN, chữ “thủ công” trong mô tả nghiệp vụ chưa đủ để khẳng định phải dùng **Manual Task**: một người chọn bằng tay trên hệ thống vẫn có thể là **User Task**. Chỉ chuyên biệt hóa khi đã xác minh phương tiện thực hiện.

### 3.3. Vì sao gateway chọn cấp không dùng điều kiện số tiền?

As-Is phải biểu diễn điều thực tế có thể xảy ra. P02 đủ chứng từ, đúng 20 triệu đồng nhưng đã vào trưởng bộ phận. Nếu vẽ gateway “Số tiền < 20 triệu?” rồi bắt buộc nhánh còn lại vào giám đốc, bạn đã vẽ một cơ chế đúng chính sách mà hiện trạng chưa bảo đảm.

Cách biểu diễn phù hợp là:

> Bộ phận mua hàng chọn cấp duyệt thủ công → gateway “Cấp đã được chọn?” → trưởng bộ phận hoặc giám đốc.

Gắn chú thích tại bước chọn cấp: **“Chọn bằng thao tác thủ công; mẫu có P02 chuyển sai ngưỡng.”** Chú thích chỉ ghi nhận chênh lệch, không cho phép người duyệt sai thẩm quyền tiếp tục trong thiết kế mục tiêu.

## 4. Dựng mô hình hiện trạng theo từng đoạn

### Đoạn 1: Gửi và chọn cấp

Từ start event, người đề nghị thực hiện task “Gửi phiếu”. Phiếu chuyển sang bộ phận mua hàng để “Tiếp nhận phiếu” và “Chọn cấp duyệt thủ công”. Gateway độc quyền tách theo cấp được chọn thực tế.

Trong bài này, không thêm bước kiểm tra chứng từ ở bộ phận mua hàng trước gateway, vì đây chính là cải tiến chưa có trong quy trình hiện tại.

### Đoạn 2: Kiểm tra tại người duyệt

Mỗi nhánh tới đúng lane người duyệt đã được chọn. Tại đó, đặt task kiểm tra chứng từ rồi gateway “Đủ chứng từ?”.

- **Có:** người duyệt xử lý và ghi nhận quyết định cuối; đi tới end event.
- **Không:** người duyệt trả hồ sơ và nêu phần cần bổ sung; luồng quay về người đề nghị.

Việc tách task kiểm tra khỏi gateway làm rõ ai thực sự kiểm tra và bằng chứng nào quyết định nhánh đi. Gateway không tự thực hiện công việc kiểm tra.

### Đoạn 3: Bổ sung và đi lại từ đầu

Hai nhánh trả bổ sung cùng dẫn đến task “Bổ sung chứng từ” ở lane người đề nghị, rồi quay về “Gửi phiếu”. Từ đó, phiếu lại qua bước tiếp nhận và chọn cấp thủ công.

Đường quay này phản ánh mô tả “đi lại từ đầu” của tình huống. Không nối thẳng từ bổ sung sang ra quyết định, vì như vậy sẽ bỏ qua việc kiểm tra lại. Cũng không nối thẳng về đúng người duyệt cũ nếu chưa có bằng chứng rằng hiện trạng giữ người duyệt sau khi bổ sung.

Một lần gửi lại vẫn có thể còn thiếu chứng từ. Vì vậy đường đi sau gửi lại phải có khả năng quay vào nhánh trả bổ sung thêm lần nữa, không được gắn điều kiện ngầm “đã bổ sung thì luôn đạt”.

### Sơ đồ minh họa luồng và trách nhiệm

Sơ đồ Mermaid dưới đây hỗ trợ đọc đường đi. Đây là **flowchart minh họa**, không phải bản BPMN 2.0 hay tệp có thể nhập trực tiếp vào bộ máy BPMN. Khi dựng bản BPMN bàn giao, dùng pool, lane, task, exclusive gateway, start/end event và sequence flow theo bảng ở phần tiếp theo.

```mermaid
flowchart TB
  subgraph L1[Người đề nghị]
    S((Bắt đầu)) --> N1[Gửi phiếu]
    N2[Bổ sung chứng từ] --> N1
  end
  subgraph L2[Bộ phận mua hàng]
    M1[Tiếp nhận phiếu] --> M2[Chọn cấp duyệt thủ công]
    M2 --> G1{Cấp đã được chọn?}
  end
  subgraph L3[Trưởng bộ phận]
    T1[Kiểm tra chứng từ] --> G2{Đủ chứng từ?}
    G2 -->|Có| T2[Xử lý và ghi nhận quyết định cuối]
    G2 -->|Không| T3[Trả hồ sơ, nêu chứng từ thiếu]
  end
  subgraph L4[Giám đốc]
    D1[Kiểm tra chứng từ] --> G3{Đủ chứng từ?}
    G3 -->|Có| D2[Xử lý và ghi nhận quyết định cuối]
    G3 -->|Không| D3[Trả hồ sơ, nêu chứng từ thiếu]
  end
  N1 --> M1
  G1 -->|Trưởng bộ phận| T1
  G1 -->|Giám đốc| D1
  T3 --> N2
  D3 --> N2
  T2 --> E1((Đã ghi nhận quyết định cuối))
  D2 --> E2((Đã ghi nhận quyết định cuối))
```

Hai end event biểu diễn cùng loại kết quả cuối ở hai lane khác nhau; không có nghĩa một phiếu cần đi qua cả hai. Việc dùng hai end event giúp tránh phải gán một bước quyết định chung cho sai vai trò.

### Đặc tả nút để dựng lại bằng công cụ BPMN

| ID | Phần tử BPMN | Lane | Tên | Luồng ra |
|---|---|---|---|---|
| S | Start event | Người đề nghị | Bắt đầu gửi phiếu | N1 |
| N1 | Task | Người đề nghị | Gửi phiếu | M1 |
| M1 | Task | Bộ phận mua hàng | Tiếp nhận phiếu | M2 |
| M2 | Task | Bộ phận mua hàng | Chọn cấp duyệt thủ công | G1 |
| G1 | Exclusive gateway | Bộ phận mua hàng | Cấp đã được chọn? | Trưởng bộ phận → T1; Giám đốc → D1 |
| T1 | Task | Trưởng bộ phận | Kiểm tra chứng từ | G2 |
| G2 | Exclusive gateway | Trưởng bộ phận | Đủ chứng từ? | Có → T2; Không → T3 |
| T2 | Task | Trưởng bộ phận | Xử lý và ghi nhận quyết định cuối | E1 |
| T3 | Task | Trưởng bộ phận | Trả hồ sơ, nêu chứng từ thiếu | N2 |
| D1 | Task | Giám đốc | Kiểm tra chứng từ | G3 |
| G3 | Exclusive gateway | Giám đốc | Đủ chứng từ? | Có → D2; Không → D3 |
| D2 | Task | Giám đốc | Xử lý và ghi nhận quyết định cuối | E2 |
| D3 | Task | Giám đốc | Trả hồ sơ, nêu chứng từ thiếu | N2 |
| N2 | Task | Người đề nghị | Bổ sung chứng từ | N1 |
| E1 | End event | Trưởng bộ phận | Đã ghi nhận quyết định cuối | Không có |
| E2 | End event | Giám đốc | Đã ghi nhận quyết định cuối | Không có |

Mô hình nền giả định một phiếu được chuyển cho một cấp tại một thời điểm, phù hợp mô tả đã cho. Nếu phát hiện có duyệt đồng thời hoặc nhiều cấp nối tiếp, phải xác nhận lại phạm vi; không âm thầm đổi gateway thành song song.

## 5. Xác nhận vòng trả hồ sơ bằng bằng chứng

### 5.1. Một vòng bổ sung cần được xác nhận những gì?

Một mũi tên quay về không đủ để chứng minh hiện trạng. Với mỗi đường trả bổ sung, BA cần làm rõ:

| Điểm cần xác nhận | Câu hỏi cụ thể | Bằng chứng phù hợp | Người xác nhận |
|---|---|---|---|
| Điều kiện trả | Những chứng từ nào là bắt buộc; ai xác định thiếu? | Danh mục chứng từ, một hồ sơ bị trả, lý do trả | Người duyệt và bộ phận mua hàng |
| Người thực hiện | Người duyệt tự trả hay nhờ mua hàng chuyển lại? | Nhật ký thao tác, email hoặc màn hình nghiệp vụ | Hai cấp duyệt, mua hàng |
| Người nhận việc | Người đề nghị thấy yêu cầu ở đâu và biết phải bổ sung gì? | Nội dung thông báo hoặc phiếu yêu cầu bổ sung | Người đề nghị |
| Điểm gửi lại | Sau bổ sung, hồ sơ quay về mua hàng hay về người duyệt cũ? | Chuỗi tiếp nhận và phân công sau một lần gửi lại | Mua hàng và người duyệt |
| Chọn lại cấp | Có chọn cấp lại; có thể đổi người nhận không? | Lịch sử phân công qua các lần gửi | Mua hàng |
| Lặp nhiều lần | Nếu gửi lại vẫn thiếu thì có trả thêm được không? | Hồ sơ có nhiều vòng, hoặc xác nhận rõ chưa có ví dụ | Người đề nghị, người duyệt |
| Nhận diện phiếu | Mã phiếu và số tiền có giữ nguyên không? | Mã gốc, mã lần gửi, lịch sử sửa | Mua hàng, người phụ trách hệ thống |
| Kết thúc khác | Không bổ sung nữa thì phiếu treo hay bị hủy? | Quy định và hồ sơ minh họa | Chủ quy trình |

Không cần đọc toàn bộ hồ sơ mua hàng để khảo sát đường đi. Chỉ thu thập phần đủ chứng minh bước xử lý, người chịu trách nhiệm, trạng thái và thời điểm; tránh đưa chứng từ nhạy cảm không cần thiết vào tài liệu BA.

### 5.2. Tách dữ kiện, giả thuyết và chỗ chưa biết

| Nhận định | Phân loại | Cách xử lý |
|---|---|---|
| Người duyệt kiểm tra chứng từ sau khi mua hàng chọn cấp | Dữ kiện từ mô tả tình huống | Thể hiện trong As-Is và gắn nguồn |
| P04 thiếu chứng từ lần đầu, hoàn tất sau 14 giờ | Dữ kiện từ bảng mẫu | Dùng làm điểm bắt đầu truy lại vòng bổ sung |
| P04 bị trả đúng hai lần | Chưa biết | Không ghi thành sự thật nếu chưa có lịch sử từng lần |
| Người đề nghị chậm bổ sung là nguyên nhân chính của 14 giờ | Giả thuyết | Cần thời điểm trả, nhận việc, gửi lại và các khoảng chờ khác |
| Mọi phiếu sau bổ sung đều giữ nguyên người duyệt | Chưa biết | Kiểm tra nhật ký phân công sau gửi lại |
| Chọn cấp thủ công có rủi ro chuyển sai | Nhận định có bằng chứng mẫu | P02 đã vào trưởng bộ phận dù đúng ngưỡng giám đốc |

P04 có thời gian từ gửi đầu đến quyết định dài nhất trong bốn phiếu, nhưng quan sát này không chứng minh phần chờ dài nhất nằm ở việc bổ sung. Có thể còn chờ tiếp nhận, phân công hoặc quyết định; dữ liệu hiện tại chưa chia được các đoạn đó.

### 5.3. Mẫu sự kiện cần thu thập thêm

Để xác nhận vòng lặp và phục vụ đối soát, có thể yêu cầu trích xuất các trường sau, nếu nguồn có hỗ trợ:

| Trường | Mục đích |
|---|---|
| `ma_phieu` | Nối toàn bộ hành trình của cùng một phiếu nghiệp vụ |
| `lan_gui` hoặc mã lần xử lý | Phân biệt gửi đầu với các lần gửi lại |
| `loai_su_kien` | Gửi, tiếp nhận, chọn cấp, trả bổ sung, gửi lại, quyết định |
| `thoi_diem` | Đặt đúng thứ tự và tính các khoảng chờ có bằng chứng |
| `vai_tro_thuc_hien` và `nguoi_nhan` | Xác nhận trách nhiệm và hướng chuyển |
| `ly_do_tra` | Phân biệt thiếu chứng từ với lỗi số tiền hoặc lý do khác |
| `trang_thai_truoc`, `trang_thai_sau` | Kiểm tra liệu trả bổ sung là trạng thái tạm hay kết thúc |
| `tham_chieu_bang_chung` | Liên kết tới bản ghi hoặc tài liệu được phép sử dụng |

Đây là cấu trúc dữ liệu **đề xuất thu thập**, không phải các trường đã tồn tại trong hệ thống cũ. Nếu hệ thống tạo mã mới sau mỗi lần gửi, cần một khóa liên kết về phiếu gốc; không tự cộng mỗi mã mới thành một phiếu độc lập.

### 5.4. Cách tổ chức buổi đi bộ qua mô hình

1. Mời người đề nghị, mua hàng và đại diện hai cấp duyệt cùng xem một phiên bản sơ đồ có mã.
2. Bắt đầu từ một phiếu đủ chứng từ, yêu cầu từng vai trò mô tả việc mình làm và bàn giao cho ai.
3. Chuyển sang hồ sơ thiếu chứng từ; dừng ở từng mũi tên trả và gửi lại để kiểm tra bằng chứng.
4. Hỏi riêng trường hợp gửi lại vẫn thiếu. Nếu không ai có ví dụ, ghi rõ đây là đường đi được mô tả nhưng chưa có hồ sơ minh họa.
5. Đưa P02 ra đối chiếu: sơ đồ có phản ánh được việc chọn sai cấp hay đã vô tình loại nó ra?
6. Ghi ý kiến khác nhau, người cần xác nhận và bằng chứng cần bổ sung. Không coi im lặng là đồng ý.

Xác nhận As-Is chỉ có nghĩa các bên xác nhận mô tả hiện trạng trong phạm vi đã nêu. Nó không hợp thức hóa chuyển sai thẩm quyền, không phê duyệt thiết kế mới và không thay thế quyết định triển khai.

## 6. Tự đối chiếu sau khi thực hành

### 6.1. Đường đi của P01: đủ chứng từ, nhận đúng cấp

```text
S → N1 → M1 → M2 → G1[Trưởng bộ phận]
  → T1 → G2[Có] → T2 → E1
```

P01 là 19.999.999 đồng, đủ chứng từ và được trưởng bộ phận nhận. Đường đi không có vòng bổ sung. Thời gian từ 08h00 đến 16h00 là 8 giờ.

### 6.2. Đường đi của P02: mô tả sai lệch, không che giấu sai lệch

P02 cũng đi theo nhánh trưởng bộ phận trong dữ liệu hiện trạng:

```text
S → N1 → M1 → M2 → G1[Trưởng bộ phận]
  → T1 → G2[Có] → T2 → E1
```

Số tiền 20.000.000 đồng thuộc thẩm quyền giám đốc theo chính sách. Vì vậy việc nhận đầu tiên ở trưởng bộ phận là một sai lệch cần ghi nhận tại M2/G1. Dữ liệu không cho biết ai thực sự ra quyết định cuối hay có chuyển cấp sửa sai về sau hay không; đường đi trên là cách mô hình nền biểu diễn nhánh xử lý đã chọn, không phải bằng chứng đầy đủ cho mọi bước của P02.

Thời gian gửi đầu đến quyết định cuối của P02 là 12 giờ. Không được sửa dòng dữ liệu thành giám đốc hoặc vẽ nhánh ngưỡng tự động để làm mô hình trông đúng chính sách.

### 6.3. P04: kiểm tra vòng bổ sung và giới hạn bằng chứng

Một đường đi tối thiểu có vòng bổ sung, phù hợp mô tả quy trình chung, là:

```text
S → N1 → M1 → M2 → G1[Trưởng bộ phận]
  → T1 → G2[Không] → T3 → N2
  → N1 → M1 → M2 → G1[Trưởng bộ phận]
  → T1 → G2[Có] → T2 → E1
```

Đây là **kịch bản minh họa để kiểm tra sơ đồ**, không phải nhật ký đã được chứng minh của P04. Bảng mẫu xác nhận P04 thiếu chứng từ lần đầu, đã bổ sung trước quyết định và có cấp nhận đầu tiên sau khi đủ chứng từ là trưởng bộ phận. Bảng chưa xác nhận cấp nhận trước khi bổ sung, số vòng thực tế hoặc thời điểm từng vòng. Khi khảo sát thật, phải thay kịch bản minh họa bằng chuỗi sự kiện được xác nhận.

Nếu người học cho mô hình đi qua G2[Không] lần nữa sau N2 mà luồng vẫn quay về bổ sung và gửi lại được, vòng lặp đã được thể hiện. Nếu lần gửi lại bị nối thẳng vào T2 thì mô hình đã bỏ mất kiểm tra lại.

### 6.4. Kiểm tra mốc thời gian mà không làm thành bài KPI riêng

Với bốn phiếu trước thay đổi, thời gian chờ từ gửi đầu đến quyết định cuối lần lượt là:

| Phiếu | Thời gian chờ |
|---|---:|
| P01 | 8 giờ |
| P02 | 12 giờ |
| P03 | 10 giờ |
| P04 | 14 giờ |
| Tổng | 44 giờ |
| Trung bình | 11 giờ/phiếu |

Mốc đo của P04 vẫn là **07h00**, không phải thời điểm gửi lại chưa được cung cấp. Toàn bộ thời gian bổ sung nằm trong hành trình đo từ lần gửi đầu đến quyết định cuối.

Mẫu có một phiếu sai cấp nhận đầu tiên sau khi đủ chứng từ là P02, tương ứng 1/4 = 25%. Đây là đường cơ sở để kiểm tra sự nhất quán giữa dữ liệu và mô hình, chưa phải kết luận về toàn bộ hoạt động mua hàng. Không thể tính số vòng bổ sung trung bình hoặc thời gian riêng cho từng vòng chỉ từ bảng này.

## 7. Hồ sơ bàn giao và truy vết

Một bộ bàn giao gọn nhưng kiểm tra lại được nên có:

1. **Sơ đồ As-Is:** có tên quy trình, phiên bản, ngày xác nhận, phạm vi, chú giải và mã các nút quan trọng.
2. **Bảng mô tả bước:** ai thực hiện, đầu vào, đầu ra, điều kiện chuyển và nguồn xác nhận.
3. **Bảng xác nhận vòng bổ sung:** ghi rõ điểm quay về, khả năng lặp lại, nhận diện phiếu và những ngoại lệ còn thiếu bằng chứng.
4. **Danh sách chênh lệch và câu hỏi mở:** tách riêng khỏi luồng đã xác nhận.

Ví dụ truy vết trong bài:

| Mã ghi nhận | Nguồn | Vị trí mô hình | Kết luận được phép ghi | Việc còn mở |
|---|---|---|---|---|
| OBS-01 | Mô tả quy trình hiện tại | M2, T1, D1 | Chọn cấp trước, người duyệt mới kiểm tra chứng từ | Xác nhận bằng ví dụ hồ sơ tại đơn vị khảo sát |
| OBS-02 | Mô tả đi lại từ đầu khi thiếu | T3/D3 → N2 → N1 → M1 | Vòng bổ sung quay lại tuyến tiếp nhận và chọn cấp | Kiểm tra nơi lưu lịch sử mỗi lần gửi |
| OBS-03 | Dòng P02 và ngưỡng 20 triệu | M2/G1 | Có sai cấp nhận đầu tiên trong mẫu | Kiểm tra chuỗi xử lý sau nhận sai cấp |
| OBS-04 | Dòng P04 | Nhánh trả bổ sung | Thiếu chứng từ ban đầu, có bổ sung trước quyết định | Xác nhận số lần trả, người trả và từng thời điểm |

Không ghi “đã xác nhận” nếu mới chỉ gửi sơ đồ cho các bên. Mỗi ý kiến xác nhận cần gắn phạm vi: xác nhận đường đi, xác nhận số liệu hay xác nhận chính sách. Một người biết chính sách chưa chắc biết hành vi thao tác của mọi vai trò.

## 8. Lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Đưa kiểm tra chứng từ lên trước chọn cấp trong As-Is | Trộn hiện trạng với mục tiêu | Giữ kiểm tra tại người duyệt; ghi đề xuất cải tiến ở tài liệu riêng |
| Gateway rẽ theo ngưỡng như thể hệ thống luôn làm đúng | Không biểu diễn được P02 | Rẽ theo cấp đã được chọn thủ công; gắn chênh lệch với chính sách |
| Đặt kết thúc tại trả bổ sung | Mất hành trình từ gửi đầu đến quyết định cuối | Nối tới bổ sung, gửi lại và tiếp nhận lại |
| Gửi lại là đi thẳng vào quyết định | Bỏ kiểm tra hồ sơ sau bổ sung | Cho lần gửi lại đi qua tuyến kiểm tra hiện trạng |
| Vẽ nhiều lane nhưng không có người chịu trách nhiệm trả hồ sơ | Không biết cần xác nhận với ai | Đặt bước trả trong lane người thực hiện; nếu khác mô tả thì ghi câu hỏi mở |
| Gắn thời gian 14 giờ của P04 hoàn toàn cho việc bổ sung | Suy luận nguyên nhân từ dữ liệu tổng | Thu thập thời điểm từng đoạn trước khi kết luận |
| Khẳng định cơ chế chặn số tiền sai và tự duyệt đã tồn tại | Tạo kiểm soát không có bằng chứng | Ghi rõ chưa xác nhận trong As-Is; giữ nguyên yêu cầu kiểm soát cho thiết kế mục tiêu |
| Dùng flowchart và gọi là bản BPMN hoàn chỉnh | Người nhận không phân biệt ký pháp minh họa với mô hình chuẩn | Chuyển sang đúng phần tử BPMN và kiểm tra semantics trước bàn giao |

## 9. Tiêu chí tự đánh giá

Mỗi tiêu chí chấm 0 điểm nếu thiếu, 1 điểm nếu có nhưng chưa đủ bằng chứng và 2 điểm nếu kiểm tra lại được. Với tiêu chí chưa đạt tối đa, ghi một việc cần sửa cụ thể.

| Tiêu chí | Điều kiện đạt 2 điểm |
|---|---|
| Phạm vi và trách nhiệm | Có bắt đầu, kết thúc, bốn vai trò và trách nhiệm ở từng bước; không mở rộng sang đặt hàng hoặc thanh toán |
| Luồng và quy tắc nhất quán | Giữ chọn cấp thủ công trước kiểm tra chứng từ; thể hiện hai nhánh trả và vòng gửi lại; phân biệt chính sách với hành vi hiện tại |
| Truy vết và xác nhận | P01, P02, P04 đi bộ qua được; dữ kiện, minh họa và câu hỏi mở được gắn nhãn; có người và nguồn cần xác nhận |
| Giới hạn và đo lường | Giữ mốc lần gửi đầu, không bỏ thời gian bổ sung; không suy số vòng hay nguyên nhân chậm khi thiếu nhật ký |

**Điểm kiểm soát cuối:** mô hình As-Is được phép phơi bày sai thẩm quyền đã xảy ra, nhưng không được trình bày sai lệch đó như một chính sách được chấp thuận. Một sơ đồ tốt giúp các bên nhìn cùng một hiện trạng, chỉ ra điều chưa biết và tạo nền đáng tin cho thiết kế thay đổi ở bài tiếp theo.
