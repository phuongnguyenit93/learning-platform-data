# Theo dõi Output Log, cảnh báo và lỗi khi mở hoặc chạy dự án

> **Trọng tâm bài học:** theo dõi Output Log và phân biệt cảnh báo, lỗi cùng thông điệp tự đặt trong đúng lần mở hoặc chạy dự án. **Nguyên tắc cốt lõi:** giữ bối cảnh trước khi lọc, tìm sự kiện có bằng chứng liên quan đến triệu chứng và kiểm tra giả thuyết bằng một thay đổi có kiểm soát; không lấy dòng đỏ cuối cùng làm nguyên nhân.

## Mục tiêu học tập

1. Mở Output Log, đọc category, mức thông báo và nội dung mà không nhầm chúng với tên lỗi.
2. Phân biệt thông báo khi mở dự án, khi chạy Play In Editor và khi thực hiện build hoặc packaging.
3. Thu thập một lượt tái hiện có mã riêng, giữ log trước và sau thao tác gây triệu chứng.
4. Phân biệt bằng chứng, giả thuyết nguyên nhân và thông báo tổng kết.
5. Viết một báo cáo ngắn có bước tái hiện, thay đổi thử, kết quả đối chứng và bản log đã che thông tin riêng tư.

## 1. Bối cảnh và phạm vi

Bài dùng một dự án học tập riêng trên máy của bạn, không sửa dự án đang phát hành. Phần hướng dẫn giao diện lấy Unreal Engine 5.6 làm mốc; hãy ghi phiên bản thực tế và dùng tài liệu tương ứng nếu vị trí bảng khác. Không bắt buộc C++.

Các đoạn log, kết quả và báo cáo mẫu bên dưới là **dữ liệu minh họa do bài học đặt ra**, không phải log được thu từ một lần chạy Unreal trong quá trình biên soạn. Bạn chỉ ghi PASS sau khi tự thực hiện và thu đủ bằng chứng. Nếu chưa chạy, ghi NOT RUN.

### 1.1. Đầu ra cần giữ sau buổi thực hành

Một gói bàn giao tối thiểu gồm:

- Phiếu môi trường và đúng bản dự án dùng để tái hiện.
- Các bước đánh số có điều kiện bắt đầu rõ ràng.
- Bản log đầy đủ trong phạm vi lần chạy, giữ riêng ở nơi được phép.
- Bản trích đã che dữ liệu riêng tư, có các dòng xung quanh sự kiện cần điều tra.
- Một bảng trước/sau cho thay đổi được thử.
- Kết luận đúng phạm vi, nêu rõ phần chưa kiểm tra.

Không cần giải quyết mọi cảnh báo của dự án để hoàn thành bài. Cần chứng minh rằng bạn biết cảnh báo nào liên quan đến ca đang xét và vì sao.

## 2. Ba câu hỏi trước khi đọc một dòng log

Đọc log hiệu quả bắt đầu bằng ba câu hỏi rất thực tế:

**Tôi đang quan sát tiến trình nào?** Một cửa sổ Editor, một lần PIE và công cụ đóng gói không phải một hoạt động đồng nhất.

**Tôi đang quan sát khoảng nào?** Các dòng từ lần thử cũ có thể vẫn làm bạn chú ý dù triệu chứng mới xuất hiện do thao tác khác.

**Tôi mong đợi điều gì?** “Không có dòng đỏ” là một quan sát, không phải đặc tả hành vi. Với ca nhận vật phẩm, cần biết vật nào phải đổi trạng thái; với ca mở bản đồ, cần biết bản đồ nào phải được nạp.

Ví dụ, bạn mở Editor, chạy thử hai lần rồi đóng gói. Khi nhìn một ảnh log có chữ “failed”, nếu không biết nó thuộc thao tác nào, bạn chưa có cơ sở để thay đổi Blueprint.

### 2.1. Phiếu ngữ cảnh nhỏ nhưng đủ dùng

Điền bằng thông tin thật của lượt chạy; không dùng tên mẫu để thay cho dữ kiện chưa biết.

| Trường | Cần ghi |
|---|---|
| Mã lần thử | Ví dụ O01 cho mở dự án, M01 cho target thiếu, V01 cho target hợp lệ |
| Engine | Phiên bản đầy đủ và cách cài đang dùng |
| Dự án | Tên bản sao học tập và mốc thay đổi có thể quay lại |
| Hệ điều hành | Phiên bản máy đang tái hiện |
| Hoạt động | Mở Editor, PIE Selected Viewport, build hoặc packaging |
| Map | Package path của map, không chỉ tên thumbnail |
| Cấu hình | Số người chơi PIE, kiểu chạy, target platform nếu có |
| Thay đổi gần nhất | Một thay đổi đã biết; nếu không biết, ghi “chưa xác định” |
| Kỳ vọng | Kết quả có thể quan sát hoặc kiểm tra |
| Thực tế | Hành vi thấy được và thông báo tương ứng |
| Bằng chứng | Tên bản trích, ảnh hoặc bản ghi gắn với đúng mã lần thử |

Mã lần thử do bạn đặt không cần trùng với session identifier của engine. Nó chỉ là khóa để các ảnh, log và ghi chú không bị trộn. Nếu log đã có định danh tiến trình hoặc phiên, giữ chúng trong bản nội bộ và ghi quan hệ với mã của bạn.

## 3. Output Log, Message Log và màn hình chơi

**Output Log** cho bạn chuỗi thông báo và bối cảnh theo diễn biến. **Message Log** tập hợp các thông báo quan trọng; với packaging có thể xem nhóm Packaging Results. Trong UE 5.6, có thể mở các bảng này từ menu Window; hộp tiến trình packaging cũng có liên kết Show Output Log. Hai bảng bổ sung nhau, không nên lấy một bảng tổng hợp thay toàn bộ diễn biến. [Tài liệu packaging của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6)

Khi một thông báo có liên kết đến đối tượng hoặc vị trí liên quan, có thể dùng nó để đi tới chỗ cần xem. Nhưng tên được chỉ ra là điểm bắt đầu điều tra, không tự chứng minh rằng chỉ đối tượng đó có lỗi.

### 3.1. Quy trình mở bảng mà không thay đổi ca thử

1. Dừng PIE nếu bạn đang chuẩn bị một lượt mới.
2. Ghi hoặc chụp trạng thái hiện tại của bộ lọc.
3. Mở Output Log, mở rộng vùng hiển thị đủ đọc cả nội dung dài.
4. Tạm bỏ chuỗi tìm kiếm và giới hạn hiển thị không cần thiết.
5. Tìm dòng đánh dấu của đúng lượt thử hoặc xác định mốc thao tác.
6. Chỉ thu hẹp sau khi đã biết đoạn ngữ cảnh cần giữ.

Nút Clear, nếu có trên giao diện đang dùng, phục vụ dọn phần nhìn. Đừng xem thao tác đó là cách “sửa” một lỗi, và đừng dựa vào nó để khẳng định mọi bản log trên đĩa đã bị xóa. Trước khi dọn, giữ lại bằng chứng còn cần.

### 3.2. Thông báo trên màn hình không phải hồ sơ bền vững

Blueprint Print String có tùy chọn Print to Screen và Print to Log. Bật Print to Log giúp thông điệp xuất hiện trong Output Log; node được đánh dấu Development Only. Vì vậy bài dùng nó để quan sát một fixture phát triển, không làm hệ thống lưu lỗi cho bản phát hành. [API PrintString của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/UKismetSystemLibrary/PrintString)

Nếu một câu chỉ hiện trên màn hình rồi biến mất, hãy kiểm tra cài đặt node và log thay vì cố nhớ nội dung. Trong ca cần bàn giao, một ảnh chữ đã hết hạn không thay thế chuỗi sự kiện được lưu.

Không gắn Print String vào Tick chỉ để chứng minh dự án còn chạy. Với bài này, mỗi nhánh có số thông điệp hữu hạn, do bạn kiểm soát.

## 4. Cách đọc cấu trúc và mức thông báo

Một dòng có thể gồm thời điểm, chỉ số liên quan đến khung hình hoặc luồng, category, verbosity và phần nội dung. Định dạng cụ thể phụ thuộc nguồn phát. Không giả định mọi dòng đều đủ các trường hoặc đều dùng cùng đồng hồ.

Category giúp xác định nhóm phát thông điệp; verbosity biểu thị mức của thông điệp đó. Trong C++, UE_LOG nhận category, verbosity rồi chuỗi định dạng. [Hướng dẫn logging của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/logging-in-unreal-engine?application_version=5.6)

Ví dụ cú pháp ngắn, không phải code cần thêm vào bài thực hành Blueprint:

```cpp
UE_LOG(LogTemp, Warning, TEXT("Optional exhibit caption is not configured"));
```

Dòng trên cố ý ghi một cảnh báo do chương trình chọn. Nó không khẳng định engine tự kiểm tra được ý nghĩa của “optional exhibit caption”.

### 4.1. Mức log nói gì và không nói gì?

| Mức | Ý nghĩa kỹ thuật cần nhớ |
|---|---|
| Fatal | Thông báo nghiêm trọng và dừng bằng crash; không dùng để “tô đậm” bài thử |
| Error | Ghi nhận lỗi, cần kiểm tra thao tác nào thất bại |
| Warning | Ghi nhận cảnh báo, cần đánh giá ảnh hưởng trong ngữ cảnh |
| Display, Log | Các mức thông tin; không tự có nghĩa chức năng đã đúng |
| Verbose, VeryVerbose | Chi tiết hơn; khả năng xuất hiện phụ thuộc cấu hình logging của category |

Các mức trên do ELogVerbosity định nghĩa. Đọc đúng mức trước, rồi đánh giá ảnh hưởng theo yêu cầu của tính năng. [API ELogVerbosity của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Core/ELogVerbosity__Type)

Một thông điệp có mức Warning vẫn có thể mô tả điều chặn tiêu chí hoàn thành của nhóm. Ngược lại, một lỗi thuộc phần không chạy trong ca hiện tại chưa đủ để quy nó thành nguyên nhân của mọi triệu chứng.

**Không dùng số lượng dòng đỏ làm thước đo mức độ hỏng.** Một lỗi đầu vào có thể kéo theo nhiều dòng hậu quả. Một lỗi hiếm nhưng làm sai kết quả bàn giao cũng không nhỏ chỉ vì có một dòng.

### 4.2. Nội dung có chữ “error” chưa chắc là mức Error

Trong fixture của bài, bạn sẽ viết chuỗi:

```text
[LOG_LAB] case=M01 event=TARGET_CHECK valid=false
```

Đây là **nội dung tự đặt**, không phải một category engine tên LOG_LAB và cũng không phải mức Warning. Print String xuất nó qua cơ chế của node; bài không yêu cầu đổi category hay verbosity gốc.

Tương tự, nếu bạn viết “Error fixed” vào một thông điệp thông tin, tìm từ “error” sẽ tìm ra nó. Kết quả search cần được đọc trong cấu trúc thực tế, không đếm từ khóa rồi báo số lỗi.

## 5. Mở dự án, PIE và build là ba phạm vi khác nhau

Tách phạm vi giúp bạn tránh một suy luận thường gặp: “Editor mở được, vậy bản đóng gói phải tốt”.

| Phạm vi quan sát | Câu hỏi của lượt này | Không được kết luận thay |
|---|---|---|
| Mở dự án và map | Phiên Editor có mở đúng dự án/map và có thông báo liên quan không? | Chưa chứng minh gameplay đúng |
| PIE | Hành vi thử trong cấu hình PIE có khớp kỳ vọng không? | Chưa chứng minh cooked build trên máy đích |
| Build | Công đoạn biên dịch có hoàn tất trong target/config đã chọn không? | Chưa chứng minh mọi nội dung được cook hoặc chạy đúng |
| Cook, stage, package | Pipeline có hoàn tất và tạo đầu ra cần dùng không? | Chưa chứng minh bản tạo ra có trải nghiệm đúng |
| Chạy đầu ra | Bản cụ thể có mở đúng map và đạt ca kiểm tra trên máy đích không? | Chưa chứng minh mọi thiết bị và mọi tuyến dữ liệu |

Trong pipeline, build xử lý phần biên dịch; cook chuẩn bị nội dung cho nền tảng; stage tập hợp đầu ra; package tạo bộ phân phối. Tách tên giai đoạn để xác định lỗi phát sinh ở đâu. [Build Operations của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/build-operations-cooking-packaging-deploying-and-running-projects-in-unreal-engine?application_version=5.6)

### 5.1. Một mẫu đọc lỗi packaging

Dữ liệu sau là bản **chuẩn hóa giả lập**, không phải chuỗi chính xác mà mọi phiên Unreal sẽ xuất:

```text
P01 step=01 phase=build  result=ok
P01 step=02 phase=cook   event=input_rejected asset=/Game/LogLab/MI_Label
P01 step=03 phase=cook   result=failed
P01 step=04 phase=package result=not_reached
P01 step=05 summary=operation_failed
```

Từ dữ liệu này, báo cáo đúng là: “Lượt P01 dừng ở cook sau sự kiện input_rejected của asset được nêu. Cần xem bản log gốc trước và quanh step 02 để biết lý do từ chối.”

Báo cáo sai là: “Package lỗi nên cài lại engine”, hoặc “Dòng cuối là nguyên nhân”. Step 05 tổng kết kết quả; nó không đưa thêm lý do kỹ thuật.

Không lấy ví dụ này để xóa asset MI_Label trong dự án thật. Nó chỉ giúp tập tách giai đoạn và bằng chứng. Với lỗi thực, giữ log gốc rồi xác minh asset, công cụ và cấu hình liên quan.

## 6. Lọc để điều tra, không lọc để làm biến mất vấn đề

Có hai công việc khác nhau:

- **Giữ bằng chứng:** bảo toàn đoạn đầy đủ thuộc lần tái hiện.
- **Điều tra:** tìm một tập con để trả lời câu hỏi hiện tại.

Bạn có thể tìm theo mã ca, tên asset, tên function hoặc một đoạn thông điệp. Sau đó quay về ngữ cảnh rộng để xem điều gì xảy ra trước và sau. Nếu giao diện có bộ lọc category và mức, chỉ dùng sau khi đã ghi lại trạng thái ban đầu.

### 6.1. Trình tự lọc ba lượt

**Lượt A: tìm mốc.** Tìm case identifier hoặc sự kiện bắt đầu. Xác nhận đó là lần chạy mới nhất có triệu chứng, không phải một lần thử cũ.

**Lượt B: theo đối tượng.** Tìm asset/Actor có liên quan, nhưng giữ vài dòng xung quanh và các dòng từ nhóm khác trong cùng đoạn. Một lời cảnh báo ở nhóm tải dữ liệu có thể đứng trước một lỗi ở nhóm Blueprint.

**Lượt C: theo giả thuyết.** Khi nghi một điều kiện thiếu, tìm thông điệp xác nhận điều kiện đó, rồi tìm bằng chứng đối lập. Ví dụ, có thực sự thiếu Target không, hay Target tồn tại nhưng không thuộc instance đang chạy?

Nếu một dòng chỉ xuất hiện khi bỏ filter, ghi lại điều đó. Đây là kết quả về khả năng quan sát, chưa phải kết quả sửa chương trình.

### 6.2. Khi cần thông tin chi tiết hơn

Có thể điều chỉnh verbosity theo category bằng LogCmds hoặc lệnh log; ghi cấu hình đã dùng và ưu tiên đúng nhóm cần xem. [Logging của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/logging-in-unreal-engine?application_version=5.6)

Trong bài nhập môn, ưu tiên fixture có mã ca và ít dòng trước khi thay cấu hình log. Nếu cần tăng chi tiết ở dự án thật, hãy ghi phạm vi, cách hoàn nguyên và phân biệt lần chạy có logging bổ sung với lần đo hiệu năng chuẩn.

### 6.3. Luồng quyết định từ triệu chứng đến báo cáo

Sơ đồ này là quy trình điều tra, không phải graph Blueprint để dán vào Editor. Nhánh thiếu bằng chứng quay lại đúng phạm vi quan sát; nó không mặc định yêu cầu bật mọi mức log hoặc sửa dự án.

```mermaid
flowchart TD
    A["Ghi triệu chứng và kết quả mong đợi"] --> B["Chốt mã lần thử, map và hoạt động"]
    B --> C["Giữ log gốc và trạng thái filter"]
    C --> D{"Đúng phiên và có đoạn liên quan?"}
    D -->|Không| E["Xác minh tiến trình, instance và khả năng quan sát"]
    E --> C
    D -->|Có| F["Đọc category, mức và ngữ cảnh trước sau"]
    F --> G["Tách quan sát khỏi giả thuyết nguyên nhân"]
    G --> H["Thử một thay đổi có thể hoàn nguyên"]
    H --> I["Chạy lại với cấu hình đối chứng"]
    I --> J{"Hành vi và trace cùng khớp?"}
    J -->|Chưa| K["Giữ chênh lệch và điều chỉnh giả thuyết"]
    K --> G
    J -->|Có| L["Lập báo cáo, che dữ liệu và giới hạn kết luận"]
```

Mỗi lượt thử mới phải có bằng chứng riêng. Nếu không thể chạy, dừng ở kế hoạch có trạng thái NOT RUN hoặc BLOCKED thay vì đi thẳng từ giả thuyết tới kết luận.

## 7. Sản phẩm mẫu: một probe và một target trong Level riêng

Sản phẩm nhỏ của bài là **hồ sơ chẩn đoán cho một tham chiếu chưa gán**, không phải hệ thống xử lý lỗi hoàn chỉnh.

Bạn tạo:

- Một Level học tập: `/Game/LogLab/L_LogLab`.
- Một Blueprint Actor: `/Game/LogLab/BP_LogProbe`.
- Một instance của BP_LogProbe, đặt Actor Label là `Probe_A`.
- Một Cube làm target, đặt Actor Label là `Target_A`.

Có đúng **hai Actor do bài yêu cầu**: probe và target. Nếu map mặc định có ánh sáng hoặc Actor hỗ trợ khác, ghi rõ chúng không thuộc fixture, đừng xóa tùy tiện chỉ để tổng Outliner bằng hai.

### 7.1. Điều kiện bắt đầu

1. Tạo hoặc dùng bản sao dự án học tập mà bạn có quyền sửa.
2. Tạo folder LogLab và Level riêng, lưu đúng path ở trên.
3. Đặt Cube Target_A tại một vị trí nhìn thấy được. Kích thước và màu không quyết định bài.
4. Tạo BP_LogProbe kế thừa Actor và đặt một instance Probe_A trong Level.
5. Ghi cấu hình PIE một người chơi, chế độ Selected Viewport. Không chuyển chế độ giữa hai lượt so sánh.
6. Mở Output Log, ghi trạng thái search/filter và giữ log cũ cần thiết trước khi dọn phần nhìn.
7. Ghi phiên bản engine, tên bản dự án và map thực tế vào phiếu.

Nếu một bước khác giao diện mẫu, ghi cách bạn tìm đúng chức năng trên phiên bản hiện tại. Không dùng một đường menu không tồn tại rồi kết luận dự án bị lỗi.

### 7.2. Hai biến trong Blueprint

| Biến | Kiểu | Giá trị mặc định | Mục đích |
|---|---|---|---|
| CaseId | String | Omitted | Bạn nhập mã lượt trên instance trước khi Play |
| Target | Actor Object Reference | None | Tham chiếu cần được kiểm tra trước khi dùng |

Bật Instance Editable cho hai biến để chỉnh trong Details của Probe_A. `Omitted` giúp phát hiện chưa nhập mã; không dùng nó cho lượt hợp lệ. [Blueprint Variables của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6)

Không tạo biến Target kiểu Class Reference cho bài này. Ta cần trỏ đến một instance có trong Level, không chọn một loại Actor để sinh mới.

### 7.3. Quy tắc nội dung thông điệp

Mỗi chuỗi dùng cùng tiền tố và các cặp khóa dễ đọc:

```text
[LOG_LAB] case=<CaseId> event=<EventName> <fields>
```

Dấu ngoặc nhọn ở đây chỉ là mô tả vị trí thay thế. Trong Blueprint, dùng nối String hoặc node định dạng phù hợp để chèn giá trị CaseId; không gõ nguyên chữ `<CaseId>` vào log.

Bật Print to Log cho mọi node Print String của fixture. Có thể tắt Print to Screen để người học không phụ thuộc vào chữ hiển thị chớp nhoáng. Không đổi màu chữ thành cơ chế phân loại lỗi.

### 7.4. Graph tối thiểu

Đây là recipe graph để bạn tự tạo, không phải code Unreal có thể dán vào compiler:

```text
Event BeginPlay
  -> PrintString(
       "[LOG_LAB] case=" + CaseId + " event=LAB_BEGIN",
       PrintToLog=true, PrintToScreen=false)
  -> Is Valid(Target)
       Valid:
         PrintString(
           "[LOG_LAB] case=" + CaseId +
           " event=TARGET_CHECK valid=true",
           PrintToLog=true, PrintToScreen=false)
         PrintString(
           "[LOG_LAB] case=" + CaseId + " event=FLOW_READY",
           PrintToLog=true, PrintToScreen=false)
         PrintString(
           "[LOG_LAB] case=" + CaseId +
           " event=LAB_END outcome=ready",
           PrintToLog=true, PrintToScreen=false)
       Not Valid:
         PrintString(
           "[LOG_LAB] case=" + CaseId +
           " event=TARGET_CHECK valid=false",
           PrintToLog=true, PrintToScreen=false)
         PrintString(
           "[LOG_LAB] case=" + CaseId +
           " event=FLOW_STOP reason=target_missing",
           PrintToLog=true, PrintToScreen=false)
         PrintString(
           "[LOG_LAB] case=" + CaseId +
           " event=LAB_END outcome=blocked",
           PrintToLog=true, PrintToScreen=false)
```

Dùng nhánh Is Valid có luồng thực thi hoặc bố trí Branch tương đương sao cho chỉ **một** nhánh chạy. Không nối lại các nhánh rồi vô tình in cả ready và blocked.

Is Valid kiểm tra object dùng được, không chỉ tên mà bạn nhìn thấy trong Details. [Is Valid của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid?application_version=5.6)

Graph chỉ quan sát tham chiếu; không gọi function trên Target chưa hợp lệ. Đây là điều kiện thiếu đầu vào có kiểm soát, không phải cách cố làm phát sinh runtime exception.

Compile Blueprint và xử lý mọi thông báo thật trước khi chạy. Khi Compile chưa thành công, ghi BLOCKED và giữ thông báo; không xem trace kỳ vọng phía dưới như kết quả thực của bạn.

### 7.5. Lượt O01: mở lại và ghi baseline

1. Lưu Blueprint và Level; đóng các thao tác chưa hoàn tất theo cách thông thường.
2. Nếu có công việc khác chưa lưu, xử lý trước; không đóng cưỡng bức Editor để tạo lỗi.
3. Mở lại bản dự án học tập.
4. Mở đúng L_LogLab và ghi đường dẫn map.
5. Ghi thông báo liên quan quan sát được trong giai đoạn mở.
6. Chưa nhấn Play, ghi rõ “chưa chạy fixture”.

Event BeginPlay của recipe được dùng cho lượt Play. Không kết luận đã kiểm tra nhánh Target chỉ từ việc map hiển thị được.

Nếu dự án không mở, dừng bài ở O01. Giữ thông báo hộp thoại và log có thể truy cập, ghi mốc thay đổi gần nhất. Không xóa folder toàn dự án hoặc gỡ plugin hàng loạt chỉ để ép mở.

### 7.6. Lượt M01: thiếu tham chiếu có chủ đích

1. Dừng PIE nếu đang chạy.
2. Chọn đúng instance Probe_A trong Outliner.
3. Đặt CaseId = `M01`; để Target = None.
4. Ghi hoặc chụp Details, xác nhận không đang sửa Class Defaults.
5. Lưu thay đổi cần thiết theo quy trình của bản sao học tập.
6. Bắt đầu PIE Selected Viewport đúng cấu hình đã ghi.
7. Không thực hiện tương tác khác; chờ fixture BeginPlay xuất xong.
8. Dừng PIE, thu đoạn có `case=M01` cùng bối cảnh thực tế.

Bốn nội dung **kỳ vọng**, sau khi bỏ phần prefix do engine thêm, là:

```text
[LOG_LAB] case=M01 event=LAB_BEGIN
[LOG_LAB] case=M01 event=TARGET_CHECK valid=false
[LOG_LAB] case=M01 event=FLOW_STOP reason=target_missing
[LOG_LAB] case=M01 event=LAB_END outcome=blocked
```

Kết quả blocked là hành vi đúng của guard trong ca M01. Nó không có nghĩa engine crash hoặc UE_LOG mức Error đã tự xuất hiện.

Nếu bạn thấy nhiều bộ bốn dòng cùng mã, trước hết kiểm tra số instance, số phiên PIE và mã ca. Không quy mọi dòng lặp cho lỗi của logging.

### 7.7. Lượt V01: thay đúng điều kiện đang điều tra

1. Dừng PIE.
2. Chọn lại Probe_A, đặt CaseId = `V01`.
3. Chỉ thay điều kiện nghiệp vụ đang xét: gán Target tới Target_A bằng Details.
4. Kiểm tra đường tham chiếu thật, không chỉ nhìn label gần giống nhau.
5. Giữ nguyên graph, số người chơi và chế độ PIE.
6. Chạy PIE, dừng và thu đoạn `case=V01`.

Nội dung kỳ vọng:

```text
[LOG_LAB] case=V01 event=LAB_BEGIN
[LOG_LAB] case=V01 event=TARGET_CHECK valid=true
[LOG_LAB] case=V01 event=FLOW_READY
[LOG_LAB] case=V01 event=LAB_END outcome=ready
```

CaseId thay để nhận diện lần chạy, không làm thay đổi luật graph. Từ M01 sang V01, yếu tố được kiểm chứng là Target từ None sang một instance hợp lệ.

Kết luận có giới hạn: “Trong fixture và cấu hình đã ghi, gán Target làm nhánh chuyển từ blocked sang ready.” Không được kết luận “mọi lỗi tham chiếu của dự án đã hết”.

### 7.8. Lượt M02: đối chứng đảo điều kiện

Để kiểm tra giả thuyết không chỉ trùng hợp với lần Play thứ hai:

1. Dừng PIE và đưa Target của Probe_A về None.
2. Đặt CaseId = `M02`.
3. Không sửa graph hay thay map.
4. Chạy lại và ghi kết quả thực.
5. So sánh chuỗi sự kiện của M02 với M01, bỏ qua khác biệt mã ca và thời điểm.

Kỳ vọng M02 lại blocked. M02 không thay thế việc kiểm tra cả giá trị đúng và sai; nó tăng sức nặng cho quan hệ giữa điều kiện đầu vào và nhánh thực thi.

Sau khi lấy đủ bằng chứng, phục hồi Target hợp lệ nếu đó là trạng thái muốn giữ cho bài tiếp theo. Ghi rõ trạng thái cuối, không để một thiếu tham chiếu cố ý bị hiểu là lỗi mới của dự án.

## 8. Phân tích kết quả mà không phóng đại

### 8.1. Bảng so sánh mong muốn

Bảng dưới là **kết quả đích để đối chiếu**, chưa phải biên bản chạy thực tế:

| Mã | Target trước Play | Nhánh cần thấy | Số nội dung fixture kỳ vọng | Không được xuất hiện |
|---|---|---|---:|---|
| M01 | None | blocked | 4 | FLOW_READY |
| V01 | Target_A hợp lệ | ready | 4 | FLOW_STOP |
| M02 | None | blocked | 4 | FLOW_READY |

Nếu có dòng engine khác xen giữa, không xóa chúng khỏi bản gốc chỉ để giống mẫu. Đếm bốn thông điệp của fixture theo mã ca, không yêu cầu toàn bộ Output Log chỉ có bốn dòng.

### 8.2. Chia kết luận thành ba lớp

**Quan sát:** log M01 ghi valid=false và outcome=blocked; log V01 ghi valid=true và outcome=ready.

**Giải thích được kiểm tra:** trong graph đã đọc và điều kiện giữ cố định, nhánh Is Valid quyết định luồng tiếp theo. M02 trả lại blocked khi Target trở về None.

**Điều chưa biết:** recipe chưa chứng minh Target thực hiện đúng một hành vi gameplay, chưa kiểm tra network, chưa kiểm tra bản đóng gói và chưa kiểm tra hiệu năng.

Tách ba lớp này giúp người khác biết có thể dựa vào điều gì. Một báo cáo chỉ có câu “đã sửa xong” bỏ mất cả phạm vi lẫn điều kiện kiểm chứng.

### 8.3. Những sai lệch đáng điều tra

| Hiện tượng | Kiểm tra đầu tiên | Vì sao chưa kết luận ngay |
|---|---|---|
| Không thấy LAB_BEGIN | Đúng map/instance, đã Play, Print to Log và filter | Có thể fixture chưa chạy hoặc phần nhìn che thông điệp |
| V01 vẫn valid=false | Target trên đúng instance và đã thoát Play khi gán | Có thể bạn đổi Class Defaults hoặc một đối tượng khác |
| Một lượt có hai LAB_BEGIN | Số Probe, mã ca, số world/phiên cấu hình | Lặp không tự chứng minh BeginPlay bị gọi hai lần trên cùng đối tượng |
| Có cả ready và blocked | Sơ đồ nối dây và nhiều instance dùng cùng CaseId | Dữ liệu có thể bị trộn, hoặc graph nối cả hai nhánh |
| Có runtime error thật | Giữ dòng lỗi và vị trí liên quan, đọc graph ngoài recipe | Guard của mẫu không cố tình dereference None |
| Không thấy dòng sau dọn filter | Đúng tiến trình/phiên và bản log nào đang đọc | Đừng bật mọi mức verbose trước khi kiểm tra danh tính |

Khi cần hiểu vì sao một nhánh đã chạy, có thể dùng Blueprint Debugger: chọn đúng instance, đặt breakpoint ở điểm cần kiểm tra và xem dữ liệu khi dừng. Pin chưa được thực thi không có giá trị debug hiện hành để suy luận. [Blueprint Debugging Example của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-debugging-example-in-unreal-engine?application_version=5.6)

Việc dừng bằng breakpoint làm thay đổi diễn biến thời gian. Ghi đó là lượt debug, không dùng nó làm phép đo hiệu năng chuẩn.

## 9. Từ thông báo cuối về sự kiện có liên quan đầu tiên

“Đầu tiên” trong điều tra không có nghĩa dòng đầu toàn bộ file. Nó là sự kiện sớm nhất **có bằng chứng liên quan** trong phạm vi triệu chứng và lượt thử đang xét.

Một ví dụ giả lập khác:

```text
D01 001 info    editor_opened
D01 002 warning optional_thumbnail_unavailable
D01 003 info    map_loaded name=L_Exhibit
D01 004 info    action_started action=ShowCaption
D01 005 warning caption_target_unassigned object=Probe_A
D01 006 info    action_skipped reason=target_unassigned
D01 007 error   acceptance_check_failed expected=caption_visible
```

Đây là bảng sự kiện khái niệm do bài tạo, không mô phỏng chính xác category hoặc cú pháp log Unreal.

- Dòng 007 mô tả tiêu chí không đạt.
- Dòng 005 là ứng viên nguyên nhân trực tiếp cho action ở dòng 004.
- Dòng 002 xảy ra sớm hơn nhưng chưa có liên hệ được chứng minh với caption.
- Chưa đủ cơ sở để xóa cache thumbnail, cài lại engine hoặc đổi GPU.

Một giả thuyết tốt: “Nếu Target được gán đúng trước action, cảnh báo ở 005 và việc bỏ qua ở 006 sẽ biến mất, đồng thời caption đạt tiêu chí.”

Một kiểm tra yếu: “Chạy lại rồi không thấy dòng 007 trong ảnh.” Ảnh có thể đã lọc Error, hoặc action chưa được kích hoạt. Cần cả bằng chứng action đã chạy và kết quả hành vi đạt.

### 9.1. Tìm nguyên nhân không phải chứng minh bằng thứ tự đơn thuần

Sự kiện A đứng trước B chỉ cho bạn một hướng kiểm tra. Muốn kết luận A làm B thất bại, hãy kiểm tra đường xử lý hoặc thay A có kiểm soát và đối chiếu B.

Trong hệ thống có nhiều tiến trình hoặc luồng, thứ tự các dòng thu thập còn có thể chịu ảnh hưởng của bộ đệm và cách tổng hợp. Khi cần điều tra sâu, giữ định danh hoạt động và dùng công cụ phù hợp, đừng dựng một quan hệ nhân quả chắc chắn từ hai timestamp đứng gần nhau.

Ở bài này, recipe đơn giản và mỗi lượt chỉ có một probe để giảm nhập nhằng. Đây là **lựa chọn thiết kế ca thử**, không phải quy tắc rằng dự án thật chỉ nên có một Actor phát log.

## 10. Giữ log và chia sẻ mà không làm lộ dữ liệu

Log dự án có thể chứa đường dẫn máy, tên tài khoản hệ điều hành, thông tin kết nối, cấu hình dịch vụ hoặc dữ liệu người dùng do code dự án ghi ra. Đừng gửi toàn bộ file công khai trước khi kiểm tra.

### 10.1. Hai bản phục vụ hai mục đích

**Bản nội bộ nguyên gốc:** giữ ở vị trí được nhóm cho phép, hạn chế người xem đúng nhu cầu. Không sửa nội dung để nó “đẹp” hơn.

**Bản chia sẻ đã che:** chỉ gồm phần cần cho câu hỏi, nhưng giữ chuỗi nguyên nhân và các trường kỹ thuật cần đối chiếu. Ghi rõ đã che những loại dữ liệu nào.

Ví dụ dữ liệu giả:

```text
Before:
C:/Users/AnExample/PrivateClient/Exhibit/Content/LogLab/BP_LogProbe.uasset
service_token=DEMO_SECRET_VALUE
account_id=VisitorSample17

Shared:
<PROJECT_ROOT>/Content/LogLab/BP_LogProbe.uasset
service_token=<REDACTED_SECRET>
account_id=<ACCOUNT_A>
```

DEMO_SECRET_VALUE ở đây là chuỗi minh họa, không phải thông tin đăng nhập. Nếu phát hiện bí mật thật đã lộ ngoài phạm vi cho phép, không chỉ xóa khỏi ảnh rồi coi xong; thực hiện quy trình xử lý của nhóm, bao gồm thu hồi/đổi bí mật khi phù hợp.

### 10.2. Che nhất quán để vẫn điều tra được

- Cùng một tài khoản trong nhiều dòng dùng cùng bí danh, ví dụ ACCOUNT_A.
- Hai tài khoản khác nhau không gom thành một bí danh nếu sự phân biệt cần cho ca.
- Giữ tên category, mức, mã lỗi, tên asset tương đối và bước tái hiện khi chúng không nhạy cảm.
- Giữ thứ tự và quan hệ giữa sự kiện; nếu bỏ một khoảng, ghi rõ khoảng đã lược.
- Không cắt mất dòng trước chỉ vì nó chứa path; che phần nhạy cảm thay vì mất toàn bộ bối cảnh.
- Kiểm tra cả tên file, command line và ảnh chụp Details, không chỉ nội dung chính.

Khi chỉ cần nhờ người khác xem vị trí một bản ghi nhạy cảm đã được bảo vệ, ưu tiên chia sẻ vị trí có quyền truy cập phù hợp thay vì sao chép nội dung sang kênh rộng.

### 10.3. Tìm bản log sau khi đóng Editor

Với project Editor, tìm log trong `Saved/Logs` của dự án và xác nhận đúng phiên. Với công cụ build, thiết bị hoặc bản đóng gói, ghi vị trí thực tế được công cụ báo; không áp một đường dẫn cho tất cả. [Hướng dẫn logging của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/logging-in-unreal-engine?application_version=5.6)

Không đổi tên hoặc ghi đè file đang được tiến trình sử dụng chỉ để tạo bản bàn giao. Khi sao chép, ghi thời điểm lấy bản và việc phiên còn chạy hay đã dừng.

## 11. Mẫu báo cáo đã điền cho fixture

Báo cáo sau **minh họa cách lập luận nếu bạn đã thu được đúng trace kỳ vọng**. Không thay thế số liệu thật của bạn.

```text
Title:
Probe_A cannot reach ready while Target is None

Scope:
Learning copy, L_LogLab, one Probe_A, one Target_A.
PIE Selected Viewport, one player.
Engine/OS/version: fill from actual test sheet.

Observed symptom:
M01 ended with outcome=blocked.
No FLOW_READY for case M01 in the captured fixture segment.

Reproduction:
1. Stop PIE and select Probe_A.
2. Set CaseId=M01 and Target=None.
3. Run PIE with the recorded configuration.
4. Stop and preserve the case=M01 segment.

Working explanation:
The Is Valid branch rejects the missing Target.
This is an intentional guard, not an engine crash.

Controlled change:
Set only the relevant input Target to Target_A.
Use CaseId=V01 to label the new run.

Expected comparison:
M01: false -> stop -> blocked
V01: true -> ready -> ready
M02 after restoring None: false -> stop -> blocked

Verification status:
NOT RUN in this authored example.
Replace with actual PASS/FAIL/BLOCKED and evidence after testing.

Limit:
No assertion about packaged behavior, networking or target gameplay.
```

### 11.1. Tiêu chí nghiệm thu sản phẩm học tập

| Tiêu chí | Bằng chứng cần có |
|---|---|
| Đúng đầu vào | Ảnh hoặc bản ghi Target và CaseId trên đúng instance |
| Đúng phạm vi | Map, kiểu PIE và số người chơi được ghi |
| Có thể tái hiện | Người khác làm theo bước không cần đoán thao tác thiếu |
| Có baseline | O01 tách biệt các lần Play |
| Có đối chứng | M01, V01, M02 có điều kiện rõ |
| Không trộn ca | Thông điệp được gắn đúng mã, số instance được xác nhận |
| Kết luận có cơ sở | Cả nhánh và outcome khớp điều kiện được kiểm tra |
| Bảo toàn dữ liệu | Bản gốc không bị sửa, bản chia sẻ đã kiểm tra riêng tư |
| Trung thực | Kết quả mong muốn và kết quả thực được ghi riêng |

Một báo cáo “không có Error sau khi lọc” không đạt hàng kết luận. Một báo cáo “chưa chạy, đây là kế hoạch kiểm tra” vẫn trung thực nhưng chưa đạt yêu cầu có kết quả thực.

### 11.2. Ba quyết định thiết kế của ca nhỏ

**Hai Actor thay vì cả gameplay:** giúp khoanh vùng một tham chiếu và một nhánh mà không phụ thuộc input, UI hay nhiều loại dữ liệu.

**Guard thay vì cố gây Accessed None:** cho phép quan sát đầu vào không hợp lệ mà không dùng exception làm tín hiệu bình thường. Ta cần học đọc bằng chứng, không cần làm hỏng phiên làm việc.

**Mã ca và đối chứng đảo điều kiện:** giảm nhầm lẫn giữa lần Play và giúp kiểm tra rằng thay đổi Target thực sự liên quan đến outcome.

Nếu môi trường không cho tạo Blueprint hoặc không thể mở Editor, làm phần phân tích dữ liệu giả riêng và đánh dấu bài thực hành thực tế BLOCKED. Không tự đổi các trace giả thành kết quả PASS để hoàn thành bảng.

### 11.3. Bộ bàn giao tham chiếu đầu-cuối

Bảng sau hoàn thiện hợp đồng đầu ra cho fixture đã dựng ở mục 7. Các tên bản trích là **tên đề xuất để bạn lưu sau khi có dữ liệu thật**, không phải file sẵn có trong dự án hay bằng chứng đã được thu. Bản log gốc vẫn giữ ở nơi nội bộ có quyền phù hợp; bản trích chia sẻ phải qua bước che dữ liệu ở mục 10.

| Lượt | Đầu vào và hoạt động | Kết quả đích cần đối chiếu | Bằng chứng dự kiến | Trạng thái trong bài soạn |
|---|---|---|---|---|
| O01 | Mở lại bản dự án và đúng L_LogLab, chưa Play | Ghi baseline mở dự án; không tính là đã chạy BeginPlay của fixture | Phiếu môi trường, path map và bản trích O01-open.txt nếu có thông báo liên quan | NOT RUN |
| M01 | Probe_A, CaseId=M01, Target=None; PIE một người | LAB_BEGIN → TARGET_CHECK false → FLOW_STOP → LAB_END blocked; không có FLOW_READY | Ảnh đầu vào M01 và bản trích M01-case.txt kèm ngữ cảnh | NOT RUN |
| V01 | Cùng map, graph và cấu hình; CaseId=V01, Target=Target_A hợp lệ | LAB_BEGIN → TARGET_CHECK true → FLOW_READY → LAB_END ready; không có FLOW_STOP | Ảnh đầu vào V01 và bản trích V01-case.txt | NOT RUN |
| M02 | Cùng điều kiện so sánh; CaseId=M02, đưa Target về None | Trở lại nhánh blocked; bốn nội dung fixture, không đếm dòng engine xen giữa | Ảnh đầu vào M02 và bản trích M02-case.txt | NOT RUN |

Khi thực hiện thật, thêm cột kết quả quan sát và vị trí bằng chứng thực tế, giữ nguyên cột kỳ vọng. Nếu V01 vẫn blocked, không đổi kết quả thành ready cho khớp bảng: xác nhận đúng instance, giá trị Target và nhánh thực thi, rồi tạo lượt thử mới cho thay đổi tiếp theo. Khi đã thu xong, ghi Target cuối cùng được phục hồi về trạng thái nào; không để thiếu tham chiếu cố ý trở thành lỗi bàn giao ngoài ý muốn.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân cần kiểm tra | Hệ quả thực tế | Cách sửa và điểm kiểm chứng |
|---|---|---|---|
| Chỉ chụp dòng cuối operation_failed | Đang xem summary mà bỏ giai đoạn và đầu vào phía trước | Chọn sai công đoạn để sửa, không tái hiện được | Giữ đoạn trước/sau; ghi build, cook hay package dừng ở đâu và chỉ ra dòng liên quan đầu tiên |
| Chỉ tìm từ error rồi đếm kết quả | Trộn nội dung String với verbosity | Đếm cả câu thông tin, bỏ sót một điều kiện bắt buộc mức Warning | Đọc category và mức gốc; đối chiếu A/B/C ở Bài 1 trước khi kết luận |
| Không thấy dòng mới khi filter còn từ lượt cũ | Search, category hoặc mức hiển thị chưa được ghi lại | Tưởng graph không chạy và sửa code không cần thiết | Chụp trạng thái rồi bỏ từng giới hạn; xác nhận mã ca và kiểm tra lại bản log đúng phiên |
| Cùng mã ca có cả ready và blocked | Trộn lần Play, nhiều Probe hoặc nhiều world/phiên | Gán hai outcome cho cùng một instance mà không có chứng cứ | Đặt mã lượt mới, xác nhận một Probe và cấu hình đã chốt; giữ các dòng trộn để giải thích thay vì xóa |
| Hết triệu chứng sau khi đổi nhiều thứ | Target, map và cấu hình cùng thay | Không biết thay đổi nào có tác dụng, không bảo vệ được giả thuyết | Quay về mốc trên bản học tập, đổi một điều kiện; chạy lượt đối chứng và ghi riêng CaseId chỉ để nhận diện |
| Bỏ qua mọi Warning | Coi mức log là quyết định nghiệm thu | Tiêu chí target bắt buộc vẫn không đạt dù pipeline có thể tiếp tục | So nội dung với yêu cầu; ghi ảnh hưởng cụ thể và kiểm tra hành vi liên quan, không nâng mức bằng cách đổi màu |
| In mỗi frame dù không đổi trạng thái | Tick bị dùng thay điểm phát sự kiện cần quan sát | Dòng quan trọng chìm trong lượng thông báo lớn | Với fixture, chỉ in tại BeginPlay và nhánh đã định; đếm bốn nội dung theo mã ca, không đếm toàn Output Log |
| Tắt logging để “sửa” màu đỏ | Thay khả năng nhìn thay vì điều kiện gây lỗi | Hành vi vẫn sai nhưng mất chứng cứ | Giữ log trước thay đổi, khôi phục phạm vi quan sát cần thiết và kiểm tra lại tiêu chí hành vi |
| Xóa folder hàng loạt trước khi giữ dữ liệu | Chưa biết nguồn lỗi nhưng chọn biện pháp rộng | Mất cấu hình, log hoặc bằng chứng để so sánh | Bảo toàn bản sao; chỉ thử một thay đổi hẹp có cách hoàn nguyên, không ép xóa chỉ để mở dự án |
| Gửi nguyên log hoặc ảnh chưa rà | Path, định danh và bí mật có thể được code ghi vào | Lộ dữ liệu ngoài người cần xem | Giữ bản gốc hạn chế quyền; che nhất quán trên bản chia sẻ, so lại cả tên file và người nhận |
| Báo packaged đã đạt từ PIE | Đồng nhất hai phạm vi chạy | Người nhận tin vào phần chưa được kiểm tra | Ghi đúng hoạt động, target/config và phần chưa thử; chỉ thêm kết quả packaged sau ca riêng có bằng chứng |
| Viết PASS bằng trace mẫu | Nhầm đầu ra đích với kết quả quan sát | Hồ sơ kiểm tra không còn đáng tin và che mất việc chưa chạy | Giữ NOT RUN hoặc BLOCKED có lý do; chỉ thay bằng PASS/FAIL sau khi thu dữ liệu thật và đối chiếu tiêu chí |

Không có một mẹo lọc nào thay thế việc hiểu điều kiện ca thử. Nếu bị rối, thu nhỏ số biến và ghi lại bước thay vì tăng số ảnh.

## 13. Bài thực hành

### Bài 1. Phân biệt mức với nội dung

Bạn nhận ba dòng đã chuẩn hóa:

```text
A category=Lab severity=Display message="error counter reset to zero"
B category=Lab severity=Warning message="required target is missing"
C category=Lab severity=Error message="verification failed"
```

Yêu cầu:

1. Dòng nào có mức Error?
2. Vì sao tìm từ “error” không trả lời được câu hỏi đó?
3. Nếu tính năng bắt buộc có target, bạn sẽ điều tra dòng nào cùng với C?
4. Viết một câu kết luận không gán nguyên nhân chỉ bằng màu hoặc từ khóa.

### Bài 2. Tìm phần còn thiếu của báo cáo

Một người gửi: “Build lỗi. Tôi thấy operation_failed. Đã thử chạy lại năm lần.”

Được biết họ mở Editor thành công, nhưng chưa ghi target platform, cấu hình, thời điểm lỗi hoặc đoạn log trước summary. Hãy viết:

- Sáu thông tin cần bổ sung.
- Một bước bảo toàn bằng chứng trước khi họ đổi môi trường.
- Một điều **chưa được phép kết luận** từ báo cáo hiện tại.

Không yêu cầu họ gửi thông tin tài khoản hay toàn bộ ổ đĩa.

### Bài 3. Phân tích hai lần thử không đồng nhất

R01 dùng Target=None và PIE một người chơi. R02 dùng Target_A nhưng đồng thời tăng số người chơi lên hai và thay map. R01 blocked, R02 có một ready và một blocked.

1. Vì sao chưa đủ để kết luận Target là thay đổi duy nhất gây kết quả?
2. Thiết kế lại tối thiểu hai lượt so sánh.
3. Trường nhận diện nào cần có để không trộn instance khi thử nhiều người chơi sau này?
4. Nếu chưa cần kiểm tra nhiều người chơi, nên giữ phạm vi nào cho fixture nhập môn?

### Bài 4. Giữ giá trị điều tra khi che dữ liệu

Bạn có đoạn giả:

```text
T01 account=Visitor17 asset=C:/Users/Example/ClientX/Game/Content/LogLab/BP_LogProbe
T02 account=Visitor23 asset=C:/Users/Example/ClientX/Game/Content/LogLab/BP_LogProbe
T03 account=Visitor17 result=blocked secret=DEMO_PRIVATE
```

Tạo bản chia sẻ:

- Không lộ tên người dùng máy, tên khách hàng, tài khoản hoặc secret.
- Vẫn biết T01 và T03 cùng một tài khoản.
- Vẫn biết asset nào đang được điều tra trong phạm vi tương đối của dự án.
- Ghi một câu mô tả các loại dữ liệu đã che.

### Bài 5. Thiết kế lượt kiểm chứng khi không thấy thông điệp

Ca độc lập dùng Level `/Game/FilterLab/L_FilterLab`, một `Probe_B` và một `Target_B` hợp lệ. Probe_B có CaseId và Target chỉnh trên instance. Graph chỉ chạy khi BeginPlay, kiểm tra Is Valid(Target) rồi in đúng một nhánh bằng Print String với Print to Log bật:

- Nhánh hợp lệ: LAB_BEGIN → TARGET_CHECK valid=true → FLOW_READY → LAB_END outcome=ready.
- Nhánh không hợp lệ: LAB_BEGIN → TARGET_CHECK valid=false → FLOW_STOP reason=target_missing → LAB_END outcome=blocked.

Người thử đã gán Target_B, đặt CaseId=N01, chạy PIE Selected Viewport một người nhưng không thấy thông điệp fixture. Ảnh Output Log cho thấy search vẫn là `case=OLD01` và đang giới hạn category/mức từ một cuộc điều tra cũ. Đây là **dữ kiện tình huống**, không phải kết quả bạn đã chạy; chưa biết bản log gốc có chứa N01 hay không.

Bàn giao:

1. Trình tự bảo toàn và kiểm tra khả năng quan sát trước khi sửa graph; mỗi bước nêu bằng chứng sẽ giữ.
2. Hai giả thuyết khác nhau giải thích việc không thấy thông điệp, cùng cách phân biệt. Không kết luận chắc chắn rằng filter là nguyên nhân duy nhất chỉ từ ảnh.
3. Thiết kế lượt N02 giữ graph/map/cấu hình, chỉ đưa Target về None; ghi chuỗi đích và điều không được thấy.
4. Phiếu cho N01/N02 gồm đầu vào, chuỗi kỳ vọng, chuỗi thực tế, trạng thái, vị trí bằng chứng và giới hạn. Chưa tự chạy thì ghi NOT RUN; thiếu môi trường thì ghi BLOCKED với lý do, không chép mẫu vào cột thực tế.

## 14. Đáp án gợi ý

<details>
<summary>Đáp án gợi ý cho Bài 1–5</summary>

**Bài 1.** Chỉ C có severity=Error. A chứa từ error trong message nhưng mức là Display. B có thể liên quan vì target là điều kiện bắt buộc, tuy nhiên phải đọc luồng xử lý và cùng phạm vi lần thử với C. Một kết luận phù hợp: “C báo tiêu chí kiểm tra thất bại; B là ứng viên điều kiện đầu vào cần xác minh, chưa đủ chứng cứ chỉ từ ba dòng để khẳng định quan hệ nhân quả.”

**Bài 2.** Có thể cần: phiên bản engine/OS; bản dự án và mốc thay đổi; target platform/config; bước đã thực hiện; công đoạn dừng; đoạn log trước/sau cùng mã lần thử. Giữ bản log gốc và ảnh cấu hình trước khi thay đổi. Chưa kết luận hỏng engine, thiếu SDK, lỗi Blueprint hay cần xóa cache chỉ từ summary operation_failed. Nếu công cụ đã báo lỗi SDK cụ thể ở phần trước, đó mới là bằng chứng để kiểm tra đúng nhánh.

**Bài 3.** R02 đổi nhiều biến và có thể có nhiều world/instance, nên hai outcome không phải một phép so đơn giản. Giữ cùng map, một người chơi, một Probe; lượt đầu Target=None, lượt sau Target_A; dùng mã riêng, rồi thêm lượt đảo về None nếu muốn. Khi mở rộng cần phân biệt run, process/world/role và instance theo dữ liệu thực tế của môi trường; không dùng một CaseId chung làm danh tính duy nhất. Bài nhập môn giữ cấu hình một người chơi để cô lập tham chiếu.

**Bài 4.** Một bản hợp lệ:

```text
T01 account=<ACCOUNT_A> asset=<PROJECT_ROOT>/Content/LogLab/BP_LogProbe
T02 account=<ACCOUNT_B> asset=<PROJECT_ROOT>/Content/LogLab/BP_LogProbe
T03 account=<ACCOUNT_A> result=blocked secret=<REDACTED_SECRET>
```

Ghi: “Đã che tên người dùng máy, khách hàng, định danh tài khoản và secret; giữ alias nhất quán cùng đường dẫn asset tương đối.” Không đổi cả Visitor17 và Visitor23 thành ACCOUNT_A vì sẽ làm mất sự phân biệt có thể cần điều tra.

**Bài 5.** Trước hết giữ ảnh search/filter và sao lưu bản log đúng phiên ở nơi nội bộ được phép. Ghi map, kiểu PIE, một Probe_B, đầu vào Target/CaseId trên đúng instance và mốc chạy. Sau đó bỏ search OLD01, bỏ giới hạn category/mức từng bước và tìm N01 trong cả đoạn gốc. Giả thuyết A là phần nhìn che dòng đã phát; bằng chứng phân biệt là nội dung N01 tồn tại trong bản gốc nhưng không hiện với filter cũ. Giả thuyết B là fixture chưa phát đúng lượt, chẳng hạn đang ở sai map hoặc instance; cần xác minh phiên, Probe_B và BeginPlay trước khi sửa graph. Nếu cả hai chưa giải thích đủ, giữ trạng thái chưa xác định thay vì ép chọn A.

N01 có Target_B hợp lệ nên chuỗi đích là LAB_BEGIN → TARGET_CHECK true → FLOW_READY → LAB_END ready. Dừng PIE, đặt mã N02 và Target=None trên cùng instance, giữ nguyên graph/map/cấu hình rồi chạy đối chứng nếu có môi trường; N02 cần bốn nội dung ở nhánh blocked và không có FLOW_READY. CaseId chỉ đổi danh tính lượt, không đổi luật. Phiếu hợp lệ đặt kỳ vọng này tách khỏi chuỗi thực tế và tên bằng chứng; khi chưa chạy, cả N01 và N02 vẫn NOT RUN, không tự điền trace giả làm quan sát. Kết luận chỉ bao phủ khả năng quan sát và guard trong ca đã kiểm chứng, không bao phủ packaged build.

Với sản phẩm chính ở mục 7, vẫn bàn giao riêng O01/M01/V01/M02 theo cùng nguyên tắc: một bảng mỗi lượt, điều kiện đầu vào, kiểu chạy, chuỗi thật, trạng thái, bằng chứng và giới hạn. Giữ các dòng khác ngoài fixture trong bản gốc và giải thích mức liên quan trước khi loại khỏi bản trích.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao Editor mở được chưa chứng minh gameplay hoặc packaged build đúng?
2. Category và verbosity khác nhau ở điểm nào?
3. Vì sao dòng tổng kết cuối không nhất thiết là nguyên nhân?
4. Trong fixture, outcome=blocked có đồng nghĩa engine phát Error không?
5. Nếu không tìm thấy thông điệp, cần kiểm tra gì trước khi sửa graph?
6. Vì sao cần giữ bản gốc và bản chia sẻ riêng?
7. Một trace ở breakpoint có thể dùng trực tiếp làm phép đo hiệu năng chuẩn không?
8. Một ca thử nên được kết luận thế nào nếu chưa thực hiện được trong Unreal?

<details>
<summary>Gợi ý trả lời tám câu tự kiểm tra</summary>

1. Vì mở Editor, chạy gameplay và chạy đầu ra đóng gói là các phạm vi kiểm tra khác nhau. Phải thực hiện ca cụ thể ở phạm vi muốn kết luận.
2. Category phân nhóm nguồn phát; verbosity là mức thông điệp. Nội dung String có từ warning hoặc error không tự đổi mức gốc.
3. Summary có thể chỉ báo một công đoạn đã thất bại. Cần tìm sự kiện có liên quan trước đó, đọc ngữ cảnh và kiểm tra giả thuyết.
4. Không. Đó là nội dung do fixture đặt cho nhánh guard. Print String không tự biến từ blocked thành UE_LOG mức Error.
5. Đúng map, phiên, kiểu chạy, instance, mã ca, Print to Log và trạng thái filter. Chưa thấy trên màn hình không chứng minh code không thực thi.
6. Bản gốc giữ đầy đủ bằng chứng trong phạm vi được phép; bản chia sẻ giảm dữ liệu riêng tư mà vẫn giữ quan hệ cần điều tra.
7. Không. Tạm dừng và debug thay đổi quá trình chạy; cần phép đo riêng, cấu hình phù hợp và ghi rõ phương pháp.
8. Ghi NOT RUN hoặc BLOCKED cùng lý do và bước còn thiếu, không thay trace minh họa thành bằng chứng thực.

</details>

## 16. Checklist nghiệm thu

- [ ] Ghi được engine, bản dự án, package path map và cấu hình cho từng lượt; thông tin chưa biết được đánh dấu rõ.
- [ ] Tách O01 mở dự án khỏi M01/V01/M02 Play; không dùng baseline mở map làm bằng chứng BeginPlay đã chạy.
- [ ] Xác định bản trích lấy từ Output Log hay Message Log và giữ đoạn diễn biến cần cho câu hỏi, không chỉ ảnh Packaging Results.
- [ ] Chỉ ra category, mức gốc và message trên một dòng; không gọi LOG_LAB hoặc outcome=blocked là native Error.
- [ ] Gán mã riêng cho các lượt và xác nhận đúng một Probe của fixture; không trộn các kết quả cùng mã chưa giải thích.
- [ ] Giữ log gốc, đoạn trước/sau cùng thay đổi gần nhất; phân biệt summary với giả thuyết nguyên nhân.
- [ ] Ghi trạng thái search/category/mức rồi kiểm tra từng giới hạn trước khi kết luận thông điệp không được phát.
- [ ] Đổi duy nhất điều kiện Target khi so M01 với V01, giữ graph/map/cấu hình; dùng M02 làm đối chứng đảo điều kiện.
- [ ] Đối chiếu đủ bốn nội dung theo mã ca và nhánh đích; dòng engine xen giữa không bị xóa khỏi bản gốc để ép đủ số.
- [ ] Rà đường dẫn, định danh, bí mật, tên file và ảnh trên bản chia sẻ; alias nhất quán, người nhận đúng phạm vi được phép.
- [ ] Tách kỳ vọng với kết quả thực và vị trí bằng chứng; chưa chạy ghi NOT RUN hoặc BLOCKED, không biến trace mẫu thành PASS.
- [ ] Ghi giới hạn đúng PIE/build/packaged run đã kiểm tra và trạng thái Target cuối; phần chưa thử không bị gọi là đã hoàn tất.

## 17. Tài liệu tham khảo

- [Logging in Unreal Engine](https://dev.epicgames.com/documentation/en-us/unreal-engine/logging-in-unreal-engine?application_version=5.6): Output Log, UE_LOG, category và điều khiển logging.
- [ELogVerbosity::Type](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Core/ELogVerbosity__Type): định nghĩa các mức; chọn phiên bản phù hợp khi đối chiếu API.
- [UKismetSystemLibrary::PrintString](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/UKismetSystemLibrary/PrintString): Print to Log và tính chất Development Only của công cụ quan sát.
- [Packaging Unreal Engine Projects](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6): Output Log, Message Log và ngữ cảnh packaging.
- [Build Operations: Cook, Package, Deploy, and Run](https://dev.epicgames.com/documentation/en-us/unreal-engine/build-operations-cooking-packaging-deploying-and-running-projects-in-unreal-engine?application_version=5.6): phân biệt các công đoạn.
- [Blueprint Debugging Example](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-debugging-example-in-unreal-engine?application_version=5.6): chọn instance, breakpoint và giá trị quan sát trong Blueprint.
- [Blueprint Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): biến tham chiếu và chỉnh giá trị theo instance.
- [Is Valid](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid?application_version=5.6): điều kiện kiểm tra object của fixture.
