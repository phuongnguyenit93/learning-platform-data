# Tiếp nhận yêu cầu hủy dịch vụ đã thu tiền và người có quyền duyệt

> **Trọng tâm bài học:** Tiếp nhận yêu cầu hủy một phần tiện ích đã thu tiền bằng phiếu có định danh, phạm vi số lượng và bằng chứng, không bằng thao tác hủy toàn lượt. **Nguyên tắc cốt lõi:** Chỉ người được phân công hợp lệ, độc lập với người đề xuất và đang xem đúng phiên bản mới được quyết định; quyết định hủy không đồng nghĩa với phê duyệt hoàn hoặc tiền đã được trả lại.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt phục vụ, yêu cầu dịch vụ, kết quả, phiếu hủy và hồ sơ hoàn để xác định đúng đối tượng bị tác động.
- Lập phiếu tiếp nhận có mã dòng, số lượng, nguồn yêu cầu, liên kết chứng từ và trạng thái chờ khi thiếu bằng chứng.
- Kiểm chứng người duyệt bằng vai trò, cơ sở, phạm vi, hiệu lực phân công, tính độc lập và phiên bản đề xuất.
- Tính toán phần điều chỉnh đề xuất của từng bên trong ca giả lập, tách tiền đã thu, phần chịu còn lại và khoản chuyển xem xét hoàn.
- Thiết kế tiêu chí nghiệm thu cho yêu cầu trùng, thay đổi đồng thời, bàn giao và lưu vết mà không hủy lan hoặc tiết lộ dữ liệu bên khác.

## 1. Bối cảnh và phạm vi bài học

Một dòng dịch vụ đã thu tiền có thể xuất hiện yêu cầu hủy, nhưng ghi nhận yêu cầu chưa phải là chấp thuận hủy và càng chưa phải là đã hoàn tiền. BA cần làm rõ: yêu cầu đang nhắm tới dòng nào, người gửi có quan hệ gì với giao dịch, ai xác nhận tình trạng thực hiện, ai đề xuất, ai được duyệt và bằng chứng nào đi kèm từng quyết định.

Bài học thuộc **BUSINESS_DOMAIN_HEALTHCARE**, tập trung vào vận hành tiếp nhận, dịch vụ và viện phí trong cơ sở y tế. Các khái niệm BA tổng quát đã có ở BUSINESS_ANALYSIS, nên nội dung dưới đây đi thẳng vào ranh giới đối tượng, bàn giao trách nhiệm và dấu vết kiểm tra.

> **Ranh giới học tập:** Mọi mã, vai trò, giá, chứng từ và quyết định trong bài đều giả lập. Ca thực hành chỉ dùng dịch vụ tiện ích tự chọn, phi lâm sàng; việc hủy không ảnh hưởng quyền tiếp cận chăm sóc. Không sử dụng dữ liệu người bệnh thật, không kết nối thanh toán, không thực hiện hủy hoặc hoàn tiền thật. Bài không xác định điều kiện hủy dịch vụ y tế thực tế, không hướng dẫn chẩn đoán, điều trị, pháp lý hay tài chính và không cung cấp cách vượt kiểm soát hệ thống.

Sau khi học, người học có thể lập phiếu tiếp nhận gắn đúng dòng dịch vụ và chứng từ thu; phân tách người đề xuất với người duyệt; mô tả kết quả chờ bổ sung, chờ xác nhận, trả lại và phê duyệt có lưu vết; đồng thời giải thích vì sao bên hưởng dịch vụ, bên chịu phí và bên đã trả tiền có thể khác nhau.

## 2. Không gom mọi thứ vào một mã người bệnh

| Đối tượng | Trả lời câu hỏi nào? | Khi có yêu cầu hủy |
|---|---|---|
| Hồ sơ người bệnh | Dịch vụ được liên kết với chủ thể nào? | Dùng định danh giả lập để đối chiếu, không suy ra toàn bộ dịch vụ đều thuộc phạm vi hủy |
| Lịch hẹn | Đã giữ thời điểm và nguồn lực nào? | Hủy lịch không tự hủy các dòng dịch vụ đã thu tiền |
| Lượt khám/lượt phục vụ | Lần tiếp nhận hoặc phục vụ nào đang được theo dõi? | Hủy một tiện ích không tự đóng cả lượt |
| Chỉ định/yêu cầu dịch vụ | Có yêu cầu cung cấp dịch vụ nào? | Phải phân biệt yêu cầu gốc với phiếu xin hủy; phiếu xin hủy không thay thế yêu cầu gốc |
| Dòng dịch vụ | Hạng mục, số lượng và đơn giá nào được ghi nhận? | Chỉ rõ dòng và phần số lượng đề nghị hủy |
| Kết quả | Có đầu ra nào đã hình thành và phiên bản nào? | Không xóa hay đổi kết quả để làm cho yêu cầu hủy có vẻ hợp lệ |
| Dòng viện phí và phân bổ bên chịu | Khoản phải thu của từng bên là bao nhiêu? | Giữ liên kết với dòng dịch vụ và chứng từ điều chỉnh giả lập |
| Chứng từ thu | Đã nhận tiền của ai, cho khoản nào? | Đối chiếu phần tiền thực thu đã phân bổ, không chỉ nhìn tổng hóa đơn |
| Phiếu đề nghị hủy | Ai yêu cầu xem xét, lý do gì, đang ở bước nào? | Có vòng đời riêng, kể cả khi cuối cùng không được chấp thuận |
| Hồ sơ hoàn tiền | Khoản được duyệt đã được xử lý đến đâu? | Là luồng tiếp sau, không được coi là hoàn tất tại lúc tiếp nhận |

Ca trong bài dùng tiện ích phi lâm sàng nên không tạo chỉ định chuyên môn hoặc kết quả lâm sàng. Trong một hệ thống rộng hơn, BA vẫn phải nhận diện các đối tượng này để tránh thiết kế nút “hủy tất cả” dựa trên mỗi mã lịch hẹn.

Một chuỗi tham chiếu tối thiểu trong mô hình lớp học:

```text
Hồ sơ NB-G027
  └─ Lượt phục vụ LP-G091
      ├─ Dòng tiện ích DV-G01 → dòng viện phí VP-G01 → phân bổ hai bên
      └─ Dòng tiện ích DV-G02 → dòng viện phí VP-G02 → phân bổ hai bên

Phiếu hủy YCH-G014 → chỉ DV-G01, số lượng đề nghị: 1/2
                   → chứng từ thu THU-NB-G08 và THU-TT-G06
                   → đề xuất DX-G014-v1 → quyết định QD-G014-v1
```

Mã hồ sơ, mã lượt, mã dòng và mã phiếu hủy phục vụ các câu hỏi khác nhau. Không dùng chúng thay thế cho nhau.

## 3. Ai yêu cầu, ai đề xuất và ai duyệt?

### 3.1. Vai trò trong mô hình giả lập

**Người gửi yêu cầu** là nguồn phát sinh mong muốn được xem xét. Có thể là người sử dụng tiện ích hoặc người đại diện đã được xác minh theo quy trình giả lập. Họ không mặc nhiên có quyền xem chứng từ của bên tài trợ và không tự quyết định người nhận khoản hoàn.

**Nhân viên tiếp nhận** ghi nhận yêu cầu, đối chiếu các mã và bổ sung thông tin tối thiểu. Họ được phép nói “đã tiếp nhận để xem xét”, không được hứa “đã hủy” hoặc “chắc chắn hoàn đủ” khi chưa có quyết định.

**Bộ phận cung cấp tiện ích** xác nhận số lượng đã thực hiện, chưa thực hiện và chứng cứ công việc. Xác nhận này chỉ là đầu vào về tình trạng cung cấp dịch vụ, không phải phê duyệt hoàn tiền.

**Nhân viên lập đề xuất** tổng hợp bằng chứng và lập phương án hủy, điều chỉnh khoản phải thu hoặc chuyển kiểm tra thêm. Một nhân sự có thể vừa tiếp nhận vừa lập đề xuất trong mô hình lớp học, nhưng không được duyệt chính đề xuất của mình.

**Người duyệt hủy** kiểm tra phạm vi được giao, tính đầy đủ và xung đột lợi ích trước khi quyết định. Quyết định hủy tiện ích chỉ có giá trị trong đúng phạm vi mô phỏng được ủy quyền; không mở rộng thành quyền quyết định chuyên môn hay điều kiện chăm sóc.

**Người rà soát tài chính và người duyệt hoàn** là các vai trò tiếp sau. Họ kiểm tra phân bổ bên chịu, tiền đã thu, phần đã hoàn, phần đang được giữ cho đề nghị khác và phạm vi duyệt. Trong thiết kế này, duyệt hủy không tự tạo quyết định hoàn tiền và không tự đánh dấu tiền đã trả lại.

**Nhân sự kiểm soát** được xem dấu vết theo nhiệm vụ. Họ không được sửa quyết định cũ hay tự phê duyệt khi đang đóng vai kiểm tra độc lập.

### 3.2. Ma trận quyền mẫu

Ma trận sau là cấu hình cho lớp học, không phải mô tả thẩm quyền của bất kỳ cơ sở thật nào.

| Hoạt động | Tiếp nhận/lập đề xuất | Bộ phận tiện ích | Người duyệt hủy | Người rà soát/duyệt hoàn | Kiểm soát |
|---|---|---|---|---|---|
| Tạo phiếu, bổ sung dữ liệu cần thiết | Có, trong phạm vi phụ trách | Không | Xem | Xem phần cần thiết | Xem theo nhiệm vụ |
| Xác nhận số lượng chưa thực hiện | Không tự xác nhận thay đơn vị | Có | Đọc bằng chứng | Đọc phần liên quan | Xem |
| Lập đề xuất hủy | Có | Cung cấp đầu vào | Không sửa thay người đề xuất | Góp ý phần phân bổ | Xem |
| Chấp thuận hoặc không chấp thuận hủy | Không | Không | Có nếu đúng phạm vi và khác người đề xuất | Không thay vai trò duyệt hủy | Không |
| Phê duyệt khoản hoàn giả lập | Không | Không | Không do chỉ có quyền duyệt hủy | Theo phân công riêng, không duyệt đề xuất do chính mình lập | Không |
| Sửa/xóa nhật ký đã ghi | Không | Không | Không | Không | Không |

Quyền được xác định bằng **vai trò + phạm vi cơ sở/dòng dịch vụ + thời hạn phân công + loại hành động + điều kiện độc lập**. Tên chức danh hoặc việc nhìn thấy màn hình không đủ chứng minh thẩm quyền.

Nếu người duyệt được chỉ định đồng thời là người đề xuất, hồ sơ phải vào hàng chờ người duyệt độc lập. Khi chưa có người thay thế hợp lệ, kết quả đúng là “chờ phân công”, không phải bỏ qua bước duyệt. Người quản trị tài khoản cũng không tự có quyền quyết định hủy hoặc hoàn chỉ vì có quyền kỹ thuật.

## 4. Phiếu tiếp nhận cần chứa gì?

Chỉ thu thập các trường cần cho xử lý yêu cầu. Ví dụ lớp học dùng mã giả, không yêu cầu số giấy tờ, ảnh hồ sơ bệnh án, dữ liệu thẻ hay số tài khoản thật.

| Nhóm dữ liệu | Trường tối thiểu trong mô hình | Ý nghĩa kiểm tra |
|---|---|---|
| Định danh yêu cầu | Mã phiếu, kênh nhận, thời điểm nhận, người ghi nhận | Truy được nguồn và thứ tự xử lý |
| Người gửi | Mã chủ thể giả lập, vai trò người gửi, trạng thái xác minh quan hệ đại diện | Chưa xác minh thì tiếp nhận có điều kiện, chưa cung cấp chi tiết của bên khác |
| Đích yêu cầu | Mã hồ sơ, lượt phục vụ, dòng dịch vụ, số lượng đề nghị | Không hủy nhầm toàn lượt hoặc dòng khác |
| Cơ sở yêu cầu | Mã lý do, mô tả ngắn, bằng chứng đính kèm được cấp quyền | Lý do “đặt nhầm” không thay cho xác nhận chưa thực hiện |
| Tình trạng thực hiện | Số lượng đã làm/chưa làm, người xác nhận, thời điểm và phiên bản | Có thể thay đổi trong khi hồ sơ đang chờ |
| Tình trạng tiền | Mã dòng viện phí, mã thu, phân bổ tiền từng bên, tiền đã hoàn, đề nghị liên quan | Tránh xem tiền người bệnh đóng là toàn bộ tiền của dòng |
| Đề xuất và duyệt | Người đề xuất, người được phân công duyệt, phiên bản đề xuất, căn cứ phân công | Tách trách nhiệm và kiểm tra đúng phiên bản |
| Theo dõi | Trạng thái, bước đang chờ, người chịu trách nhiệm, lần cập nhật tiếp theo | Hồ sơ không biến mất khi cần bổ sung |

Có thể tiếp nhận một yêu cầu thiếu chứng từ để không làm mất dấu việc đã đến quầy. Tuy nhiên, phiếu phải ở trạng thái **chờ bổ sung**, chỉ rõ nội dung thiếu và người theo dõi; không được đi tiếp như một hồ sơ đủ điều kiện trình duyệt.

Nếu chỉ tìm thấy tên tương tự hoặc nghi có hai hồ sơ trùng, nhân viên không tự chọn bản ghi có số dư thuận tiện hơn. Phiếu chuyển chờ xác minh định danh. Việc gộp hồ sơ, nếu có, là quy trình độc lập có phê duyệt và lịch sử liên kết; không được dùng yêu cầu hủy để xóa dấu của hồ sơ trùng.

## 5. Luồng tiếp nhận và trình duyệt

```mermaid
flowchart TD
    A["Nhận yêu cầu giả lập"] --> B["Tạo mã phiếu và ghi nguồn"]
    B --> C{"Xác định đúng chủ thể và dòng dịch vụ?"}
    C -->|Chưa| D["Chờ xác minh hoặc bổ sung"]
    D --> C
    C -->|Rồi| E["Đối chiếu thu tiền và yêu cầu liên quan"]
    E --> F["Đơn vị tiện ích xác nhận tình trạng"]
    F --> G{"Bằng chứng đủ và nhất quán?"}
    G -->|Chưa| H["Chờ làm rõ; chưa trình duyệt"]
    H --> F
    G -->|Đủ| I["Lập đề xuất có phiên bản"]
    I --> J{"Người duyệt độc lập và đúng phạm vi?"}
    J -->|Không| K["Chờ phân công hợp lệ"]
    K --> J
    J -->|Có| L["Kiểm tra lại phiên bản và tình trạng"]
    L --> M{"Quyết định có căn cứ"}
    M -->|Trả lại| I
    M -->|Không chấp thuận| N["Ghi lý do và thông báo kết quả"]
    M -->|Chấp thuận| O["Ghi quyết định hủy giả lập"]
    O --> P["Bàn giao phần điều chỉnh và hoàn tiền riêng"]
```

Các bước kiểm soát quan trọng:

1. **Ghi nhận trước khi đánh giá.** Có mã tiếp nhận và dấu thời điểm, ngay cả khi thiếu dữ liệu. Thông báo ban đầu không cam kết kết quả.
2. **Xác định đúng phần xin hủy.** Một trong hai bộ tài liệu là số lượng 1 của dòng 2 bộ, không phải hủy toàn hóa đơn.
3. **Kiểm tra yêu cầu trùng.** Nếu cùng dòng và cùng phần số lượng đã có phiếu đang xử lý, liên kết lần liên hệ mới vào hồ sơ đang mở. Không tự tạo thêm một quyền hoàn tiền.
4. **Xác nhận trạng thái từ bộ phận có trách nhiệm.** Nhân viên tiếp nhận không tự suy “chưa thực hiện” chỉ vì màn hình chưa có đầu ra.
5. **Trình đúng phiên bản.** Đề xuất gồm dữ liệu tại một thời điểm. Nếu số lượng, phân bổ bên trả hoặc bằng chứng thay đổi, phải tạo phiên bản mới và rà soát lại; quyết định cũ không tự bao trùm phần thay đổi.
6. **Ghi quyết định trước khi bàn giao.** Quyết định nêu phạm vi số lượng, căn cứ, người duyệt, thời điểm và phiên bản nguồn. Bàn giao hoàn tiền chứa trạng thái “cần xử lý tiếp”, không chứa kết luận “đã hoàn”.

Thời hạn tiếp nhận, bổ sung và duyệt phải do tình huống hoặc quy trình đã được phê duyệt cung cấp. BA không tự biến một thời hạn mẫu thành cam kết chung cho mọi cơ sở.

## 6. Tách ba vòng đời để không báo sai kết quả

| Vòng đời | Một số trạng thái minh họa | Điều không được suy diễn |
|---|---|---|
| Phiếu yêu cầu | Đã nhận → chờ bổ sung/chờ xác nhận → chờ duyệt → đã quyết định | “Đã nhận” không bằng “đủ dữ liệu”; “đã quyết định” có thể là không chấp thuận |
| Dòng tiện ích | Đã ghi nhận → chưa thực hiện/đang thực hiện/đã thực hiện; phần số lượng được hủy theo quyết định | Phiếu chờ duyệt không tự làm mất dòng gốc |
| Hồ sơ hoàn | Chưa lập → chờ rà soát → chờ duyệt riêng → chờ xử lý → đã có kết quả mô phỏng hoặc ngoại lệ | Chấp thuận hủy không bằng đã trả lại tiền |

Trạng thái “trả lại bổ sung” khác “không chấp thuận”. Trả lại nghĩa là người lập có thể bổ sung và trình phiên bản mới; không chấp thuận là kết quả có căn cứ của phiên bản đã xét. Người gửi rút yêu cầu thì ghi “đã rút” cùng dấu vết, không xóa phiếu. Nếu đã có quyết định và các bước sau đã bắt đầu, mong muốn rút lại phải trở thành yêu cầu xem xét mới, không sửa ngược lịch sử.

Một cấu hình kiểm soát cần nhận diện thay đổi đồng thời: người duyệt đang xem bản xác nhận “còn 1 bộ chưa in”, nhưng đơn vị tiện ích vừa báo bộ đó đã được thực hiện. Khi trình quyết định với phiên bản cũ, hồ sơ quay lại xác minh. Không có đường tắt “vẫn duyệt rồi sửa tình trạng sau”. Trong bài thực hành, mọi thay đổi chỉ diễn ra trên dữ liệu mô phỏng.

Nếu hệ thống lớp học dùng cờ “đang xem xét hủy”, cờ này chỉ giúp nhận biết và điều phối dịch vụ tiện ích. Nó không phải lệnh ngừng dịch vụ y tế, không áp dụng cho chỉ định hoặc quyết định lâm sàng.

## 7. Sản phẩm mẫu: hủy một phần tiện ích đã được thanh toán

### 7.1. Dữ kiện giả lập

Cơ sở mô phỏng HC-G có hồ sơ NB-G027 và lượt phục vụ LP-G091. Một lịch hẹn LH-G045 đã được liên kết với lượt này; ngoài ra có lịch LH-G046 được đánh dấu nghi trùng và đang xử lý trong luồng lịch hẹn riêng. Không có chỉ định, kết quả hoặc dịch vụ y tế cần đánh giá trong ca.

Hai dòng tiện ích tự chọn đã được thu đủ theo chứng từ mô phỏng:

| Dòng | Nội dung | Số lượng × đơn giá | Tổng | Phần NB chịu và đã trả | Phần bên tài trợ TT chịu và đã trả |
|---|---|---:|---:|---:|---:|
| DV-G01 | In và đóng tập bộ hướng dẫn hành chính | 2 bộ × 100.000 đồng | 200.000 đồng | 120.000 đồng | 80.000 đồng |
| DV-G02 | Thuê tủ giữ đồ tự chọn | 1 lượt × 100.000 đồng | 100.000 đồng | 80.000 đồng | 20.000 đồng |
| **Tổng** | | | **300.000 đồng** | **200.000 đồng** | **100.000 đồng** |

Các giả định đã cố định cho bài tập:

- THU-NB-G08 ghi nhận NB trả 200.000 đồng và THU-TT-G06 ghi nhận TT trả 100.000 đồng, phân bổ theo bảng. TT là bên tài trợ giả lập, **không phải doanh nghiệp bảo hiểm**; phần bảo hiểm trong ca bằng 0.
- Mỗi bộ của DV-G01 được phân bổ NB 60.000 đồng và TT 40.000 đồng. Không có giảm giá, thuế, phụ phí hoặc khác biệt làm tròn trong mô hình này.
- Bộ phận tiện ích xác nhận đã in 1 bộ, còn 1 bộ chưa thực hiện. NB chỉ đề nghị hủy **bộ chưa thực hiện**.
- Không có hoàn tiền trước đó, không có khoản giữ chỗ hoàn khác và không có tranh chấp phân bổ trong dữ liệu ban đầu.
- Quy tắc bài tập QT-G01-v1 cho phép người duyệt độc lập xem xét hủy phần tiện ích chưa thực hiện khi hồ sơ đủ bằng chứng. Nếu chấp thuận, đề xuất điều chỉnh bằng giá phân bổ của phần đó, không áp dụng phí giữ lại. Đây là quy tắc tự đặt của lớp học, không phải chính sách có thể áp dụng cho dịch vụ thật.

### 7.2. Tiếp nhận đúng phạm vi

NV-TN01 lập YCH-G014 với lý do “không sử dụng bộ hướng dẫn bổ sung”, số lượng đề nghị 1 bộ của DV-G01. Phiếu ghi mã NB, lượt, dòng và hai mã thu giả lập. Người gửi được xác minh trong tình huống là NB-G027; không thu thập thêm thông tin sức khỏe.

Lời xác nhận tiếp nhận phù hợp trong ca:

> “Yêu cầu YCH-G014 đã được ghi nhận cho 1 bộ chưa thực hiện của DV-G01. Hồ sơ đang chờ đối chiếu và duyệt. Chưa có xác nhận hủy hoặc hoàn tiền.”

Lịch nghi trùng LH-G046 không tạo thêm DV-G01, không tăng số tiền đã thu và không được xử lý bằng cách hủy toàn bộ LP-G091. Nếu người gửi đồng thời muốn bỏ lịch nghi trùng, nhân viên liên kết sang phiếu xử lý lịch riêng. Hai luồng không tự đóng thay nhau.

### 7.3. Đề xuất và quyết định độc lập

NV-DX02 tổng hợp xác nhận của bộ phận tiện ích và lập DX-G014-v1:

- Phạm vi: 1 bộ chưa thực hiện của DV-G01; giữ nguyên bộ đã in và DV-G02.
- Giá trị điều chỉnh **đề xuất trong mô hình**: 1 × 100.000 = 100.000 đồng.
- Phân bổ điều chỉnh đề xuất: giảm phần NB 60.000 đồng, giảm phần TT 40.000 đồng.
- Bằng chứng: xác nhận số lượng phiên bản XN-G01-v1, dòng viện phí VP-G01, phân bổ hai chứng từ thu và QT-G01-v1.
- Đề nghị người duyệt QD-H03 xem xét. NV-DX02 không được tự duyệt đề xuất.

QD-H03 có phân công giả lập còn hiệu lực tại HC-G cho tiện ích tự chọn, khác NV-TN01 và NV-DX02. Người này kiểm tra lại phiên bản, quyết định chấp thuận trong mô phỏng và ghi QD-G014-v1. Quyết định chỉ rõ 1 bộ của DV-G01; không hủy lịch hẹn, lượt phục vụ, bộ đã in hay DV-G02.

### 7.4. Ý nghĩa số tiền sau quyết định

Theo dữ kiện và QT-G01-v1, bảng điều chỉnh dự kiến là:

| Chỉ tiêu trong mô hình | NB | TT | Tổng |
|---|---:|---:|---:|
| Đã thu ban đầu | 200.000 | 100.000 | 300.000 |
| Điều chỉnh giảm được chấp thuận | 60.000 | 40.000 | 100.000 |
| Phần chịu còn lại sau điều chỉnh | 140.000 | 60.000 | 200.000 |
| Giá trị cần đưa sang luồng xem xét hoàn | 60.000 | 40.000 | 100.000 |

Đơn vị: đồng giả lập. Tổng dòng tiện ích còn lại là 100.000 đồng cho 1 bộ DV-G01 và 100.000 đồng cho DV-G02, khớp 200.000 đồng. Phần chịu còn lại của NB là 60.000 + 80.000 = 140.000 đồng; của TT là 40.000 + 20.000 = 60.000 đồng.

Tại điểm kết thúc bài, **tiền đã thu vẫn là 300.000 đồng; chưa có giao dịch hoàn nào**. Hồ sơ mới được bàn giao để xem xét hoàn 60.000 đồng theo phần NB và 40.000 đồng theo phần TT. Không đưa toàn bộ 100.000 đồng cho NB chỉ vì NB đến quầy yêu cầu. Người nhận và phương thức hoàn, nếu bước sau được mô phỏng, còn cần kiểm tra theo hồ sơ bên thanh toán và quy trình riêng.

Nếu có bên bảo hiểm trong ca khác, phải tách khoản dự kiến chi trả, khoản được xác nhận và tiền thực nhận. Bài này không xác định quyền lợi bảo hiểm và không suy từ tỷ lệ chịu phí thành tiền mặt có thể hoàn.

### 7.5. Điểm nghiệm thu của ca

- YCH-G014 chỉ gắn phần số lượng 1/2 của DV-G01 và giữ được nguồn yêu cầu.
- Có xác nhận tình trạng từ đúng bộ phận, có đề xuất và quyết định thuộc hai nhân sự khác nhau.
- Trước quyết định, phần mềm mô phỏng không hiển thị “đã hủy”; sau quyết định không hiển thị “đã hoàn”.
- Tổng đề xuất bàn giao 100.000 đồng khớp phân bổ NB 60.000 và TT 40.000; tổng đã thu ban đầu không bị sửa thành 200.000 đồng.
- DV-G02, lịch hẹn và lượt phục vụ không bị hủy lan; lịch nghi trùng có luồng xử lý riêng.
- Lịch sử trước/sau và bằng chứng của đúng phiên bản vẫn truy được khi hồ sơ được bàn giao.

### 7.6. Hồ sơ bàn giao hoàn chỉnh và lý do thiết kế

Bộ đầu ra của ca gồm YCH-G014, xác nhận XN-G01-v1, đề xuất DX-G014-v1, quyết định QD-G014-v1 và hồ sơ HT-G014 dưới đây. Đây là bản đặc tả giấy cho lớp học, không phải lệnh gọi hệ thống hoặc giao dịch thanh toán.

| Trường của HT-G014 | Giá trị chốt tại cuối ca |
|---|---|
| Phiếu nguồn và dòng nguồn | YCH-G014; DV-G01; VP-G01; LP-G091 |
| Phạm vi quyết định hủy | 1 trong 2 bộ DV-G01, chỉ phần chưa thực hiện |
| Căn cứ và phiên bản | QT-G01-v1; XN-G01-v1; DX-G014-v1; QD-G014-v1 |
| Người xác nhận / đề xuất / duyệt | DV-IN04 / NV-DX02 / QD-H03; phân công duyệt tại HC-G còn hiệu lực |
| Tiền đã thu, chưa trừ khoản nào | THU-NB-G08: 200.000; THU-TT-G06: 100.000; tổng 300.000 đồng giả lập |
| Khoản chuyển rà soát theo bên | NB: 60.000; TT: 40.000; tổng 100.000 đồng giả lập |
| Phần chịu còn lại | NB: 140.000; TT: 60.000; tổng 200.000 đồng giả lập |
| Tình trạng ba luồng | Yêu cầu: đã có quyết định; tiện ích: chấp thuận hủy 1 bộ; hoàn: chờ rà soát, chưa duyệt hoàn, chưa hoàn tiền |
| Nơi nhận và giới hạn | Vai trò rà soát hoàn theo phân công; chỉ dữ liệu được cấp quyền, không kèm hồ sơ sức khỏe |
| Đối tượng giữ nguyên | Bộ DV-G01 đã in, toàn bộ DV-G02, hồ sơ NB, lịch hẹn và lượt phục vụ |

Các lựa chọn thiết kế cần giải thích khi nghiệm thu:

1. **Tham chiếu dòng và phần số lượng thay vì tổng hóa đơn.** Cách này giữ được bộ đã in và DV-G02, đồng thời kiểm chứng khoản điều chỉnh 100.000 đồng chứ không phải toàn bộ 300.000 đồng.
2. **Quyết định gắn phiên bản xác nhận và phân công duyệt.** Tính độc lập không chỉ là có hai tên khác nhau: quyền phải đúng HC-G, còn hiệu lực và đúng tiện ích. Khi dữ kiện thay đổi, quyết định trên bản cũ chưa được tạo; hồ sơ quay lại xác minh thay vì ghi đè bằng chứng.
3. **Bàn giao theo bên trả và giữ ba vòng đời.** Sổ thu vẫn phản ánh 300.000 đồng đã nhận, còn HT-G014 chỉ nêu khoản cần rà soát; nhờ đó giao diện không suy từ chấp thuận hủy sang đã hoàn 100.000 đồng cho NB.
4. **Lưu sự kiện và giới hạn góc nhìn.** Một lần gọi lại được liên kết cùng yêu cầu để không phát sinh đề nghị trùng; người gửi được báo tiến độ nhưng không được xem toàn bộ chứng từ TT chỉ vì là người dùng tiện ích.

### 7.7. Bộ tiêu chí nghiệm thu Given–When–Then

| Mã | Given — trạng thái đầu vào | When — hành động trên dữ liệu giả lập | Then — kết quả quan sát được |
|---|---|---|---|
| AC-G01 | Chỉ có mã lịch LH-G045, chưa xác định dòng và khoản thu | Nhân viên ghi nhận liên hệ | Có mã phiếu, trường thiếu và người theo dõi; chờ bổ sung, chưa trình duyệt và chưa báo đã hủy |
| AC-G02 | XN-G01-v1 còn hiệu lực, đủ phân bổ, QD-H03 độc lập và có phân công đúng HC-G | Duyệt DX-G014-v1 theo QT-G01-v1 | QD-G014-v1 ghi đúng 1 bộ DV-G01; DV-G02, lịch và lượt giữ nguyên; HT-G014 chờ rà soát hoàn |
| AC-G03 | NV-DX02 đồng thời được chọn làm người duyệt | Gửi thao tác quyết định | Chưa tạo quyết định hủy; hồ sơ chờ phân công độc lập, ghi sự kiện xung đột; không đổi tài khoản để vượt kiểm soát |
| AC-G04 | Xác nhận mới cho biết bộ còn lại đã in nhưng màn hình đang mở DX-G014-v1 | Gửi quyết định dựa trên bản cũ | Chưa tạo quyết định; giữ bản cũ, quay lại xác minh và trình phiên bản phù hợp sau khi làm rõ; không tự coi là đã hủy |
| AC-G05 | YCH-G014 đang mở cho đúng 1 bộ DV-G01 | Cùng người gửi liên hệ lại qua kênh khác, đã xác minh cùng phạm vi | Liên kết lần liên hệ vào YCH-G014, không tăng số lượng hay tạo khoản hoàn thứ hai; giữ cả hai nguồn liên hệ |
| AC-G06 | QD-G014-v1 đã ghi, chưa có duyệt hoàn hoặc giao dịch hoàn | Xem bảng chốt ca | Đã thu 300.000; phần chịu còn lại 200.000; HT-G014 chờ rà soát 100.000 theo NB 60.000 và TT 40.000; không hiển thị đã hoàn |

Nhánh AC-G04 là phép thử dữ liệu thay đổi đồng thời, độc lập với nhánh thành công AC-G02; không cộng dồn hai kết quả thành một giao dịch. Với tiện ích hoặc dữ kiện ngoài phạm vi QT-G01-v1, kết quả là chuyển làm rõ theo quy trình được ủy quyền, không tự đặt quy tắc khấu trừ hay điều kiện chăm sóc.

## 8. Những nhánh ngoại lệ cần làm rõ với nghiệp vụ

| Tình huống | Cách xử lý trong bài mô phỏng | Dấu vết phải giữ |
|---|---|---|
| Người gửi chỉ cung cấp mã lịch hẹn | Tiếp nhận, yêu cầu xác định dòng dịch vụ và chứng từ; chưa trình hủy | Mã phiếu, trường thiếu, người theo dõi |
| Phiếu tương tự đã mở ở quầy khác | Liên kết lần liên hệ vào phiếu đang xử lý nếu đúng cùng phạm vi; không cộng lặp số lượng | Mã phiếu liên quan và lý do xác định trùng |
| Có hồ sơ NB nghi trùng | Chờ xác minh định danh; không tự gộp hoặc chuyển phân bổ tiền | Hai mã ứng viên và kết quả chuyển xác minh được phân quyền |
| Bộ thứ hai vừa được in sau lúc trình | Bản đề xuất hết căn cứ về tình trạng; quay lại xác minh và lập phiên bản mới | Phiên bản cũ, sự kiện thay đổi, lý do trả lại |
| Người được phân công duyệt là người đề xuất | Chờ người duyệt độc lập được phân công hợp lệ | Xung đột vai trò và lần phân công lại |
| Người duyệt có quyền ở cơ sở khác | Không cho ra quyết định cho HC-G; chuyển đúng tuyến | Lần kiểm tra quyền, phạm vi không khớp |
| Người gửi thay số lượng từ 1 lên 2 | Không sửa lặng DX-G014-v1; làm rõ 1 bộ đã thực hiện rồi lập đề xuất mới nếu có căn cứ | Nội dung yêu cầu mới và phiên bản thay thế |
| Thiếu phân bổ khoản TT đã trả | Chờ rà soát tài chính; không cho rằng NB đã trả toàn bộ | Trường phân bổ thiếu và chủ thể xác minh |
| Sau quyết định mới phát hiện phân bổ sai | Mở yêu cầu điều chỉnh liên kết quyết định gốc; giữ lịch sử và chuyển kiểm tra phần bàn giao | Mã yêu cầu điều chỉnh, phiên bản gốc, bước sau bị ảnh hưởng |
| Dòng được yêu cầu thực chất là dịch vụ y tế | Dừng áp dụng quy tắc tiện ích của lớp học; ghi ngoài phạm vi và chuyển quy trình được ủy quyền | Phạm vi bị giới hạn và nơi tiếp nhận tiếp theo |

“Dừng áp dụng quy tắc” ở dòng cuối chỉ nói đến bài tập và xử lý hành chính trong mô hình; không phải chỉ dẫn ngừng, từ chối hay thay đổi việc chăm sóc người bệnh.

## 9. Dấu vết nào giúp tái dựng quyết định?

Một hồ sơ có trạng thái cuối đúng nhưng không truy được ai đã quyết định vẫn chưa đủ để kiểm tra. Nhật ký tối thiểu của lớp học gồm:

- Mã sự kiện và mã liên kết xuyên suốt YCH-G014.
- Người thực hiện, vai trò và phạm vi phân công tại thời điểm hành động.
- Hành động: tạo phiếu, bổ sung, xác nhận, trình, trả lại, chấp thuận hoặc không chấp thuận.
- Đối tượng và phiên bản được tác động; trạng thái trước/sau.
- Lý do, mã chính sách giả lập, tham chiếu bằng chứng và kết quả kiểm tra quyền.
- Thời điểm sự kiện và thời điểm được ghi nhận nếu khác nhau.
- Kết quả thành công, bị từ chối do quyền hay cần xử lý ngoại lệ.

Ví dụ chuỗi sự kiện, không phải dữ liệu FHIR hay lệnh giao dịch:

```text
EV-G01 | NV-TN01 | Tạo YCH-G014                    | Đã nhận
EV-G02 | DV-IN04 | Xác nhận XN-G01-v1              | Còn 1 bộ chưa làm
EV-G03 | NV-DX02 | Trình DX-G014-v1                | Chờ duyệt
EV-G04 | QD-H03  | Duyệt QD-G014-v1 theo QT-G01-v1 | Chấp thuận 1 bộ
EV-G05 | NV-DX02 | Bàn giao hồ sơ HT-G014          | Chờ rà soát hoàn
```

Nhật ký không chứa dữ liệu thẻ, thông tin sức khỏe hoặc bản sao toàn bộ hồ sơ không cần thiết. Người tiếp nhận chỉ xem diễn biến cần cho nhiệm vụ; kiểm soát viên xem chi tiết theo quyền; người gửi nhận thông tin phù hợp với tư cách của mình, không mặc nhiên nhận dữ liệu của TT.

Thiết kế lưu vết của bài học không cho người dùng sửa hoặc xóa sự kiện cũ. Nếu nhập nhầm lý do thì bổ sung sự kiện đính chính có liên kết. Lịch sử quyết định nghiệp vụ và nhật ký truy cập có thể cần cách lưu riêng, nhưng phải liên kết được khi người có quyền kiểm tra.

## Lỗi thường gặp và cách sửa

### Chỉ có một nút “Hủy và hoàn”

Nút này dễ che khuất ba kết quả khác nhau: tiếp nhận mong muốn, quyết định hủy và xử lý khoản hoàn. Nên tách rõ hành động và thông báo kết quả của từng bước. Nếu giao diện gom thao tác để thuận tiện, nó vẫn phải giữ các bước kiểm soát và trạng thái độc lập bên trong mô hình nghiệp vụ.

### Dùng tổng hóa đơn làm giá trị đề xuất

Trong ca trên, tổng đã thu là 300.000 đồng nhưng phạm vi xin hủy chỉ có giá trị 100.000 đồng. Bỏ liên kết đến dòng và số lượng sẽ làm sai cả phạm vi hủy lẫn phân bổ bên chịu. Khi thiếu cách phân bổ khoản giảm giá hoặc phí của một gói, kết quả là chờ làm rõ, không tự chọn một cách tính.

### Cho phép “người có quyền cao nhất” tự duyệt mọi thứ

Quyền hệ thống không thay thế phân công nghiệp vụ và tính độc lập. Một người có nhiều vai trò vẫn phải bị kiểm tra xung đột cho từng hồ sơ. Không chia nhỏ một yêu cầu để né tuyến duyệt hoặc dùng tài khoản chung để làm mất danh tính người quyết định.

Nếu bỏ kiểm tra độc lập, chính người lập có thể quyết định trên hồ sơ của mình hoặc hồ sơ ngoài cơ sở phụ trách. Cách sửa là kiểm tra bộ điều kiện quyền tại thời điểm quyết định và chuyển chờ phân công khi không đạt.

### Sửa chứng từ thu cũ để số dư đẹp

Số tiền đã thu là sự kiện đã xảy ra trong mô hình. Điều chỉnh phải tạo dấu vết và liên kết riêng, không sửa ngược lịch sử thu. Ở cuối ca, phải giải thích được đồng thời: đã thu 300.000 đồng, phần chịu sau điều chỉnh 200.000 đồng và hồ sơ xem xét hoàn 100.000 đồng còn đang chờ.

### Chỉ ghi các lần duyệt thành công

Lần bị chặn do sai phạm vi, xung đột vai trò hoặc phiên bản cũ cũng cần dấu vết theo chính sách được phê duyệt. Nếu chỉ giữ kết quả cuối, người kiểm tra không biết hồ sơ đã đi sai tuyến hay vì sao chờ lâu.

Cách sửa việc chỉ ghi lần duyệt thành công là ghi cả sự kiện bị chặn và lý do, phiên bản, tác nhân theo phạm vi được phép; dùng sự kiện đính chính thay vì sửa sự kiện gốc.

## Bài thực hành

Bốn bài dưới đây độc lập, theo mức từ tiếp nhận cơ bản đến thiết kế kiểm soát tổng hợp; không cộng số tiền hoặc số lượng giữa các bài. Mọi dòng đều là tiện ích tự chọn phi lâm sàng và không ảnh hưởng quyền tiếp cận chăm sóc. Chỉ đặc tả trên giấy hoặc dữ liệu lớp học, không thực hiện hủy hay hoàn thật.

### Bài 1. Tiếp nhận khi thiếu chứng từ

**Đầu vào:** NB-A11 đã được xác minh là người gửi yêu cầu hủy DV-A11, một lượt thuê tủ tự chọn 60.000 đồng giả lập. Bộ phận tiện ích có xác nhận XN-A11-v1 rằng chưa thực hiện. Người gửi nói đã trả nhưng chưa cung cấp mã thu; dữ liệu lớp học chưa đối chiếu được khoản thu. Không có phiếu tương tự đang mở.

**Đầu ra:** Lập mẫu phiếu ít nhất 8 trường gồm cả giá trị đã biết và trường chờ bổ sung; chỉ rõ trạng thái, người theo dõi bằng vai trò và thông tin cần xác minh tiếp. Viết một câu xác nhận tiếp nhận không cam kết hủy hoặc số tiền hoàn. Không suy lời khai “đã trả” thành chứng từ đã đối chiếu.

<details>
<summary>Đáp án gợi ý Bài 1</summary>

Có thể dùng mẫu: mã YCH-A11; nguồn liên hệ lớp học; thời điểm ghi nhận mô phỏng do người làm bài điền; người ghi nhận theo vai trò tiếp nhận; người gửi NB-A11 đã xác minh; dòng DV-A11, số lượng 1 lượt; lý do đề nghị do người gửi bổ sung; xác nhận XN-A11-v1; mã thu và phân bổ **chưa đối chiếu**; trạng thái **chờ bổ sung/đối chiếu khoản thu**; vai trò tiếp nhận theo dõi và vai trò rà soát thu xác minh. Không điền số tài khoản hoặc dữ liệu thật. Thiếu lý do và chứng từ phải hiện rõ, không bịa giá trị để coi hồ sơ đã đủ.

Thông báo mẫu: “YCH-A11 đã được ghi nhận cho DV-A11 và đang chờ bổ sung, đối chiếu thông tin thu; chưa có xác nhận hủy hoặc hoàn tiền.” Biết giá 60.000 đồng và tình trạng chưa thực hiện không chứng minh có 60.000 đồng thực thu, nên chưa lập kết luận về khoản hoàn.

</details>

### Bài 2. Phạm vi một phần, phân bổ và người duyệt

Dùng dữ liệu giả lập mới: dòng tiện ích DV-X có 3 bộ, mỗi bộ 80.000 đồng, tổng 240.000 đồng đã thu đủ. NB trả 150.000 đồng, TT trả 90.000 đồng, phân bổ đồng đều mỗi bộ NB 50.000 và TT 30.000 đồng. Một bộ đã thực hiện, hai bộ chưa thực hiện; người gửi muốn hủy hai bộ chưa làm. Chưa có hoàn tiền trước đó hoặc hồ sơ hoàn đang mở. Quy tắc lớp học giống QT-G01-v1.

1. Liệt kê dữ liệu cần có trong phiếu tiếp nhận và điều gì chưa được cam kết lúc ghi nhận.
2. Lập phạm vi đề xuất và phân bổ khoản điều chỉnh theo từng bên. Phân biệt tiền đã thu với khoản chờ xem xét hoàn.
3. Chỉ định vai trò xác nhận, đề xuất và duyệt; xử lý trường hợp người duyệt dự kiến là người lập đề xuất.
4. Mô tả cách xử lý khi bộ phận tiện ích báo chỉ còn một bộ chưa thực hiện trước lúc ra quyết định.
5. Nêu dấu vết cần giữ nếu người gửi gọi lại ở kênh khác với cùng yêu cầu.

<details>
<summary>Đáp án gợi ý Bài 2 — đối chiếu 5 yêu cầu</summary>

1. Cần định danh giả lập, tư cách người gửi, dòng DV-X, số lượng 2/3, mã thu và phân bổ, lý do, xác nhận tình trạng, người theo dõi. Chỉ xác nhận đã tiếp nhận; chưa hứa hủy hoặc hoàn.
2. Đề xuất ban đầu cho hai bộ là 160.000 đồng, gồm NB 100.000 và TT 60.000 đồng. Phần chịu còn lại là NB 50.000 và TT 30.000 đồng, tổng 80.000 đồng. Khi chưa có giao dịch hoàn mô phỏng, tổng đã thu vẫn là 240.000 đồng; 160.000 đồng mới là phần đưa sang xem xét hoàn nếu đề xuất được chấp thuận.
3. Bộ phận tiện ích xác nhận tình trạng; người lập đề xuất tổng hợp hồ sơ; người duyệt độc lập xét đúng phạm vi. Nếu trùng người đề xuất và người duyệt thì chờ phân công khác hợp lệ, không dùng tài khoản thay thế để lách điều kiện.
4. Phiên bản đề xuất hai bộ không còn khớp dữ liệu. Giữ bản cũ, yêu cầu làm rõ sự thay đổi và lập phiên bản mới để duyệt lại đúng phạm vi; không tự coi hai bộ đã được chấp thuận. Chỉ khi dữ kiện mới và yêu cầu đã được làm rõ mới lập phương án một bộ phù hợp quy tắc giả lập.
5. Giữ nguồn, thời điểm và nội dung lần liên hệ mới; kiểm tra cùng dòng/cùng phạm vi rồi liên kết phiếu đang mở, không tạo thêm khoản hoàn hoặc tự đóng hồ sơ cũ.

</details>

### Bài 3. Kiểm tra phân công và phiên bản trước quyết định

**Đầu vào:** Tại cơ sở giả lập HC-C, DV-C13 là 2 bộ tài liệu hành chính, mỗi bộ 50.000 đồng, NB trả đủ 100.000 đồng; không có TT, bảo hiểm hay hoàn trước đó. XN-C13-v1 ghi 1 bộ đã in, 1 bộ chưa in. NV-C01 lập DX-C13-v1 cho YCH-C13, đề nghị hủy bộ chưa in theo quy tắc lớp học giống QT-G01-v1. Ứng viên duyệt A chính là NV-C01; ứng viên B là NV-C02, chỉ được phân công ở HC-K; ứng viên C là NV-C03, độc lập, có phân công đúng HC-C và còn hiệu lực. Trước khi C gửi quyết định, XN-C13-v2 đã xác nhận cả 2 bộ đều in xong; màn hình C vẫn hiển thị v1.

**Đầu ra:** Lập bảng đánh giá ba ứng viên, nêu kết quả tại thao tác của C, trạng thái tiếp theo và một bản ghi sự kiện gồm tác nhân, phiên bản đang xem, phiên bản mới, lý do, kết quả. Không tự quyết định ngoại lệ hoàn tiền hoặc sửa ngược XN-C13-v1.

<details>
<summary>Đáp án gợi ý Bài 3</summary>

| Ứng viên | Đánh giá | Kết quả |
|---|---|---|
| A — NV-C01 | Cùng người đề xuất, không độc lập | Chờ phân công người khác; chưa được quyết định |
| B — NV-C02 | Phạm vi HC-K không khớp HC-C | Không cho quyết định cho HC-C; chuyển đúng tuyến |
| C — NV-C03 | Đúng vai trò, phạm vi, hiệu lực và độc lập | Đạt điều kiện về người duyệt, nhưng còn phải kiểm tra dữ kiện trước quyết định |

Thao tác dựa trên v1 của C chưa tạo được quyết định vì XN-C13-v2 đã làm thay đổi căn cứ “còn 1 bộ chưa in”. Giữ DX-C13-v1 và XN-C13-v1, chuyển chờ xác minh/làm rõ; nếu còn căn cứ cho đề xuất khác thì lập phiên bản mới, không tự áp dụng QT-G01-v1 cho phần đã thực hiện. Cũng không ghi “không chấp thuận” như một quyết định đã ban hành chỉ vì phép kiểm tra phiên bản không đạt.

Bản ghi mẫu: EV-C13; tác nhân NV-C03; hành động gửi quyết định cho DX-C13-v1; xác nhận đang xem XN-C13-v1, xác nhận hiện có XN-C13-v2; lý do dữ kiện thực hiện thay đổi; trước là chờ duyệt, sau là chờ xác minh; kết quả chưa tạo quyết định. Cần thời điểm sự kiện mô phỏng và liên kết YCH-C13 để tái dựng thứ tự. Tiền đã thu vẫn 100.000 đồng, chưa có hoàn vì kiểm tra quyền hoặc làm mới bằng chứng không phải giao dịch tiền.

</details>

### Bài 4. Thiết kế bàn giao khi có yêu cầu trùng và bên trả khác người gửi

**Đầu vào:** DV-D14 là 1 lượt giữ đồ tự chọn giá 100.000 đồng giả lập, chưa thực hiện theo xác nhận còn hiệu lực. NB-D14 được xác minh là người sử dụng và gửi yêu cầu YCH-D14 tại quầy; dòng tiện ích liên kết lượt LP-D14 và lịch LH-D14. Toàn bộ phần chịu thuộc bên tài trợ TT-D; phần NB và bảo hiểm đều bằng 0. Khi tiếp nhận, chỉ có lời khai TT đã trả, chưa có liên kết chứng từ. NB gọi lại qua điện thoại cùng phạm vi rồi đề nghị xem chi tiết chứng từ của TT, nhưng không có quyền xem chi tiết này. Ở nhánh bổ sung thành công, vai trò rà soát có quyền đối chiếu THU-TT-D14, xác nhận TT đã trả đủ 100.000 đồng và chưa có hoàn/hồ sơ hoàn khác; người duyệt độc lập đúng phạm vi chấp thuận hủy theo QT-G01-v1. Chưa có duyệt hoàn hoặc giao dịch hoàn.

**Đầu ra:** Thiết kế bảng xử lý ba điểm: thiếu chứng từ, gọi lại cùng yêu cầu, đủ hồ sơ và được duyệt hủy. Nêu dữ liệu trong bàn giao, một thông báo cho NB không lộ chứng từ TT và chuỗi tối thiểu 5 sự kiện kiểm tra. Bảo toàn lịch hẹn và lượt phục vụ liên kết, không biến kết quả này thành quyền cho NB nhận tiền.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

| Điểm kiểm tra | Trạng thái/kết quả đúng | Bằng chứng giữ lại |
|---|---|---|
| Chưa đối chiếu được thu | YCH-D14 chờ bổ sung; chưa trình duyệt như hồ sơ đủ | Nguồn yêu cầu, trường thiếu và vai trò theo dõi |
| Gọi lại đúng phạm vi | Liên kết cuộc gọi vào YCH-D14, không tạo yêu cầu/giá trị hoàn thứ hai; không cung cấp chi tiết TT | Kết quả xác minh cùng chủ thể, dòng, số lượng; nguồn liên hệ và kết quả kiểm tra quyền xem |
| Đủ hồ sơ, duyệt hủy hợp lệ | Ghi quyết định hủy 1 lượt DV-D14; bàn giao chờ rà soát hoàn, chưa duyệt hoàn, chưa hoàn | Xác nhận chưa thực hiện, phân bổ, THU-TT-D14, phiên bản đề xuất, quyết định và căn cứ phân công |

Bàn giao chứa YCH-D14, DV-D14, số lượng 1 lượt, căn cứ QT-G01-v1, mã quyết định, phiên bản bằng chứng, mã thu, tiền đã thu 100.000 đồng thuộc TT, phần chịu còn lại 0 và giá trị chuyển rà soát 100.000 đồng theo TT; phần NB bằng 0. Chỉ vai trò rà soát có quyền mới xem chứng từ cần thiết. Không ghi người nhận hoàn là NB; người nhận/phương thức còn thuộc bước xác minh riêng. Lịch hẹn và lượt phục vụ liên kết không bị thay đổi.

Thông báo cho NB: “YCH-D14 đã được chấp thuận hủy trong phạm vi 1 lượt DV-D14; hồ sơ liên quan đến khoản thu đang chờ rà soát theo quy trình riêng, chưa có xác nhận hoàn tiền.” Không kèm chứng từ TT hoặc mặc định người dùng tiện ích là người trả tiền.

Chuỗi sự kiện có thể gồm: (1) tạo YCH-D14 và ghi thiếu chứng từ; (2) liên kết cuộc gọi cùng phạm vi; (3) ghi kết quả không cấp quyền xem chi tiết TT; (4) vai trò có quyền đối chiếu THU-TT-D14; (5) trình đề xuất có phiên bản; (6) người duyệt hợp lệ ghi quyết định; (7) bàn giao chờ rà soát hoàn. Mỗi sự kiện có mã, tác nhân, thời điểm mô phỏng, đối tượng/phiên bản, trước–sau và lý do. Không ghi lại nội dung tài liệu bị hạn chế trong thông báo cho NB, vì nhật ký kiểm tra không phải kênh phát tán chứng từ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có mã người bệnh và mã lịch hẹn vẫn chưa đủ để xác định phạm vi hủy một tiện ích đã thu tiền?
2. Một người có chức danh quản lý và nhìn thấy màn hình duyệt có mặc nhiên được duyệt mọi hồ sơ không? Cần kiểm tra những điều kiện nào?
3. Khác biệt giữa “đã tiếp nhận”, “đã chấp thuận hủy”, “đã duyệt hoàn” và “đã hoàn” là gì?
4. Vì sao người sử dụng tiện ích, người chịu phí và người đã trả tiền không thể được coi là một chủ thể duy nhất?
5. “Trả lại bổ sung”, “không chấp thuận” và “người gửi rút yêu cầu” có được dùng thay nhau khi thống kê không? Vì sao?
6. Vì sao cả lần quyết định bị chặn và lần đề nghị xem chứng từ không được phép cũng cần dấu vết, nhưng không nên gửi nhật ký thô cho người yêu cầu?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra — 1 đến 6</summary>

1. Hai mã chỉ giúp tìm chủ thể và kế hoạch thời gian; một lượt có thể có nhiều dòng, số lượng và khoản thu. Cần mã dòng, phần số lượng và liên kết chứng từ để không hủy lan hoặc lấy tổng hóa đơn làm khoản đề xuất.
2. Không. Kiểm tra vai trò được giao, cơ sở, dòng/loại tiện ích, hiệu lực tại thời điểm hành động, loại hành động và độc lập với người đề xuất; tiếp đó kiểm tra phiên bản dữ kiện. Khả năng truy cập màn hình hoặc quyền quản trị tài khoản không thay thế thẩm quyền quyết định.
3. “Đã tiếp nhận” chỉ ghi nhận mong muốn; “đã chấp thuận hủy” xác nhận quyết định đúng phạm vi tiện ích; “đã duyệt hoàn” là quyết định riêng về hồ sơ khoản hoàn; “đã hoàn” còn đòi hỏi bằng chứng xử lý và đối chiếu kết quả của giao dịch hoàn mô phỏng. Không tự đẩy trạng thái bước sau khi bước trước hoàn thành; bài này dừng ở bàn giao chờ rà soát.
4. Có thể NB sử dụng nhưng TT chịu phí và đã trả một phần hoặc toàn bộ. Chứng minh phần chịu và tiền thực thu giúp không đề xuất sai bên; người gửi yêu cầu không tự trở thành người nhận hoàn hay người được xem chứng từ của bên khác.
5. Không. Trả lại là cần bổ sung để có thể trình phiên bản tiếp; không chấp thuận là quyết định đối với phiên bản đã xét; rút yêu cầu là ý chí người gửi được ghi nhận với trạng thái và lịch sử riêng. Dùng lẫn sẽ làm sai kết quả xử lý và không giải thích được bước chờ.
6. Dấu vết giúp biết kiểm soát quyền, phạm vi và phiên bản đã hoạt động ra sao, không chỉ ghi kết quả thành công. Nhật ký thô có thể chứa tác nhân hoặc tham chiếu chứng từ hạn chế, nên chỉ cấp cho vai trò có nhiệm vụ; người gửi nhận thông báo phù hợp với quyền của mình.

</details>

## Checklist nghiệm thu

- [ ] Phiếu chỉ rõ đúng hồ sơ, lượt, dòng và phần số lượng; hủy tiện ích không tự hủy lịch, lượt hoặc dòng khác.
- [ ] Có nguồn yêu cầu, tư cách người gửi đã xác minh và trạng thái chờ cụ thể khi thiếu bằng chứng; thông báo tiếp nhận không hứa kết quả.
- [ ] Số lượng chưa thực hiện do đúng đơn vị xác nhận, có thời điểm và phiên bản; không suy từ việc chưa thấy đầu ra.
- [ ] Trước quyết định, kiểm tra người duyệt độc lập, đúng cơ sở/phạm vi và còn hiệu lực; xung đột chuyển chờ phân công.
- [ ] Phép thử cập nhật bằng chứng đồng thời làm bản đề xuất cũ quay lại xác minh, không tạo quyết định trên dữ kiện đã thay đổi.
- [ ] Phần điều chỉnh theo NB và TT cộng đúng tổng; TT không được ghi nhầm là bảo hiểm, dự kiến bảo hiểm không bị coi là tiền thực nhận.
- [ ] Ca G giữ nguyên tổng đã thu 300.000 đồng; phần chịu còn lại 200.000; bàn giao rà soát 100.000 theo NB 60.000 và TT 40.000, chưa hoàn.
- [ ] Yêu cầu liên hệ lặp cùng phạm vi được liên kết, không cộng lặp số lượng, tạo hồ sơ hoàn thứ hai hoặc xóa nguồn liên hệ.
- [ ] Quyết định, khoản điều chỉnh và hồ sơ hoàn có vòng đời tách biệt; chấp thuận hủy không tự thành đã duyệt hoàn hoặc đã hoàn.
- [ ] Lưu được tác nhân, phân công, phiên bản, lý do và trước–sau cho cả kết quả bị chặn; đính chính bằng sự kiện mới, không sửa/xóa sự kiện cũ.
- [ ] Góc nhìn của người gửi và vai trò rà soát đúng quyền, không lộ chứng từ TT, dữ liệu thẻ hoặc thông tin sức khỏe không cần thiết.
- [ ] Toàn bộ bài thực hành dùng tiện ích tự chọn và dữ liệu giả lập; không áp dụng vào dịch vụ y tế, chăm sóc, hủy/hoàn thật hay hướng dẫn vượt kiểm soát.

## Tài liệu tham khảo

Các nguồn dưới đây được dùng để đối chiếu cách phân biệt yêu cầu, công việc và lưu vết. Chúng không quy định ai tại một cơ sở được duyệt hủy, ai được nhận tiền hoặc mức hoàn bao nhiêu. Các vai trò, trạng thái tiếng Việt, mã và quy tắc QT-G01-v1 trong bài là thiết kế minh họa của lớp học.

- [HL7 FHIR R4 ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): tham khảo cách tách yêu cầu dịch vụ với các công việc thực thi liên quan. Không bắt buộc ánh xạ tiện ích tự chọn trong ca vào ServiceRequest.
- [HL7 FHIR R4 Task](https://hl7.org/fhir/R4/task.html): tham khảo việc theo dõi công việc, trạng thái thực hiện và đầu vào/đầu ra; phù hợp để thảo luận vì sao phiếu xử lý hủy cần vòng đời riêng.
- [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo dấu vết sự kiện, tác nhân, đối tượng và kết quả phục vụ kiểm tra quyền/truy cập. Một mô hình nhật ký không tự giải quyết đầy đủ việc lưu giữ hay thẩm quyền nghiệp vụ tại cơ sở.

R4 là phiên bản được cố định để học trong bài, không phải tuyên bố về phiên bản mới nhất. Khi mô hình hóa hệ thống thật, các quy định nghiệp vụ và phân quyền phải được chủ thể có thẩm quyền xác nhận trong một quy trình triển khai riêng.
