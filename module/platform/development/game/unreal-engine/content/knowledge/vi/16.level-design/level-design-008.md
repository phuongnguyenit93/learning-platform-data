# Thử nghiệm với người chơi và điều chỉnh màn theo quan sát thực tế

> **Trọng tâm:** Một màn bảo tàng ảo có thể chạy đúng mọi nhánh Blueprint nhưng vẫn khiến người mới không biết bắt đầu ở đâu. Thử nghiệm với người chơi không phải mời ai đó xác nhận ý tưởng đã đúng. Nó là cách tạo điều kiện quan sát đủ rõ để biết chuyện gì xảy ra, phần nào còn chưa hiểu và thay đổi nào đáng thử tiếp.
>
> **Nguyên tắc cốt lõi:** Giữ riêng điều người chơi làm, điều họ nói, điều hệ thống ghi và cách người thiết kế diễn giải. Mọi sửa đổi phải nối với bằng chứng và một câu hỏi có thể kiểm lại; đừng biến một phỏng đoán hợp lý thành kết quả đã xác nhận.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chuyển một băn khoăn về màn chơi thành câu hỏi quan sát, thay vì hỏi chung “có vui không?”.
- Lập kế hoạch thử có nhiệm vụ, điều kiện đầu, quy tắc hỗ trợ và điểm dừng nhất quán.
- Dựng một artifact Unreal nhỏ ghi sự kiện ngữ nghĩa có giới hạn, không thu danh tính hay quỹ đạo chuyển động liên tục.
- Tách kiểm tra kỹ thuật, quan sát cách hiểu và đo hiệu năng thành các loại bằng chứng khác nhau.
- Đọc thời gian hoàn thành, thao tác sai và yêu cầu trợ giúp trong đúng bối cảnh, không loại người dừng giữa chừng khỏi mẫu một cách âm thầm.
- Chọn một sửa đổi cấp màn, giữ nguyên các yếu tố còn lại và ghi lại kết quả kiểm lại.
- Bàn giao quyết định kèm giới hạn: điều đã quan sát, điều chưa quan sát và điều kiện cần nghiên cứu tiếp.

Đây là bài thuộc Thiết kế màn chơi trong module Unreal Engine với Blueprint và C++. Sản phẩm dùng Blueprint để tập trung vào vòng lặp thiết kế, không đòi hỏi dịch vụ phân tích bên ngoài. **Chưa có project được biên dịch, phiên Unreal được chạy hoặc người tham gia thực tế nào trong tài liệu này.** Tất cả ca runtime và thử với người chơi khởi đầu là NOT RUN. Ví dụ số học ở phần sau là dữ liệu dựng để học cách đọc bảng, không phải số liệu nghiên cứu.

## 1. Từ ý kiến về màn chơi đến câu hỏi có thể quan sát

“Người mới bị lạc” cần được làm rõ: họ không thấy biển, hiểu sai chữ, bị camera che, hay muốn khám phá? Mỗi giải thích dẫn tới sửa đổi khác nhau. Thêm mũi tên chưa chắc giải quyết chữ quá nhỏ.

Tình huống là phòng bảo tàng ảo. Người chơi cần đọc A rồi C, sau đó xác nhận ở bàn ra. B là trạm tùy chọn, xem được nhưng không thay nhiệm vụ. Có thể quay lại, đọc lại, yêu cầu gợi ý và dừng; không có trừng phạt.

Câu hỏi vòng này: **Biển nhiệm vụ ở sảnh có giúp người chưa biết màn hiểu bước đầu mà không được người điều phối chỉ đường không?** Đây không phải câu hỏi về mọi nhóm người, mọi nhu cầu tiếp cận hay chất lượng toàn bộ game.

| Mã | Chỉ Text trên biển nhiệm vụ khác nhau |
|---|---|
| R01 | “Tham quan bộ sưu tập và hoàn tất hành trình.” |
| R02 | “Đọc hiện vật A, rồi đọc hiện vật C. Sau đó tới bàn Kết thúc.” |

Giả thuyết là câu cụ thể có thể làm bước đầu rõ hơn. R02 cũng có thể quá dài hoặc giảm khám phá. Giữ ánh sáng, vị trí biển, font, màu, đường đi và camera như nhau. Nếu phải sửa collision, tạo source revision mới, không tiếp tục gọi đó là phép so chỉ thay Text.

Thời gian ngắn có thể do đã biết màn, chạy không đọc hoặc được nhắc. Ít HelpRequested có thể do không biết nút H. Đi B trước có thể là tò mò. Vì thế cần sự kiện hệ thống để xác nhận trạng thái luật, cùng quan sát/câu hỏi sau lượt để hiểu ý nghĩa; không suy ý nghĩ từ log.

Phiếu ghi “không hiểu gì” thiếu điểm sửa. Một mô tả hành động theo bối cảnh có thể kiểm lại hữu ích hơn. Chưa có quan sát thật thì để trống, không tạo lời người chơi cho đủ bảng.

## 2. Ba lớp nghiệm thu không thay thế nhau

| Lớp | Câu hỏi | Bằng chứng | Không tự suy |
|---|---|---|---|
| Kỹ thuật | G ở C quá sớm có bị từ chối? | Ca tái hiện, trạng thái trước/sau, reason | Người chơi hiểu luật |
| Cách hiểu | Người mới mô tả bước tiếp theo ra sao? | Quan sát/câu trả lời tối thiểu, có bối cảnh | Mọi người mới đều nghĩ vậy |
| Hiệu năng | Thiết bị đáp ứng ngân sách? | Lượt đo đúng build/điều kiện/công cụ | Đi chậm là FPS thấp |

Kiểm kỹ thuật trước khi mời thử để không lấy lỗi nút chết làm “thiết kế khó hiểu”. Tuy vậy graph đúng không bỏ nhu cầu thử cách hiểu.

[In-Editor Testing, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/ineditor-testing-play-and-simulate-in-unreal-engine?application_version=5.6) phân biệt chế độ chơi và mô phỏng. Fixture bắt đầu ở PlayerStart; Play From Here/SIE đổi điều kiện quan sát. Xem cảnh trong Editor chưa là lượt người chơi.

Chữ lớn, nút có tên và tín hiệu không chỉ bằng màu là thiết kế có chủ đích, chưa chứng minh hỗ trợ mọi nhu cầu. [Accessibility, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/designing-ui-for-accessibility-in-unreal-engine?application_version=5.6) dẫn tới công cụ liên quan; vẫn cần kiểm riêng thiết bị/cách tương tác định hỗ trợ.

## 3. Vòng lặp thử: một câu hỏi, một thay đổi, một hồ sơ

```mermaid
flowchart TD
    A[Câu hỏi thiết kế] --> B[Giả thuyết và điều chưa biết]
    B --> C[Khóa revision và điều kiện đầu]
    C --> D[Kiểm kỹ thuật fixture]
    D --> E{Đủ sẵn sàng?}
    E -->|Không| F[Sửa triển khai rồi kiểm lại]
    F --> D
    E -->|Có| G[Giải thích tự nguyện và dữ liệu tối thiểu]
    G --> H{Người tham gia muốn bắt đầu?}
    H -->|Không| I[Không mở lượt và không ghi quan sát]
    H -->|Có| J[Mở lượt với nhiệm vụ chuẩn]
    J --> K[Quan sát không dẫn dắt]
    K --> L{Dừng hoặc có sự cố?}
    L -->|Có| M[Đóng với lý do đúng]
    L -->|Không| N[Hoàn tất theo luật]
    M --> O[Đối chiếu sự kiện và ghi chú]
    N --> O
    O --> P[Tách dữ kiện khỏi diễn giải]
    P --> Q[Chọn một thay đổi hoặc hoãn]
    Q --> R[Revision mới và câu hỏi kiểm lại]
    R --> C
```

Đường “không mở lượt” là một kết quả bình thường. Không tăng tỷ lệ hoàn thành bằng cách chỉ tính người đã hoàn tất; không biến việc từ chối hay yêu cầu dừng thành lỗi của người chơi. Khi người điều phối lỡ chỉ đường, giữ lượt nhưng gắn nhãn có hỗ trợ, không dùng nó làm bằng chứng hoàn thành độc lập.

### 3.1. Phiếu kế hoạch trước khi dựng

| Trường | Giá trị thiết kế của vòng này |
|---|---|
| QuestionId | SIGN_FIRST_STEP |
| Revision | R01 hoặc R02, được khóa trước lượt |
| Nhiệm vụ chung | Hoàn tất chuyến tham quan theo thông tin trong màn |
| Điều kiện đầu | Một người điều khiển, vị trí sảnh, chưa xem màn, preset đã chốt |
| Dữ kiện tự động | Mã sự kiện, vùng, reason, tiến trình, thời gian tương đối |
| Dữ kiện người điều phối | Nhánh đầu được quan sát, thời điểm hỗ trợ, nhóm vấn đề có bối cảnh |
| Giới hạn lượt | Đề xuất tối đa 180 giây, có thể dừng sớm theo ý người tham gia |
| Điểm kết thúc | Completed, Stopped, AssistedStop, Interrupted hoặc Invalid |
| Quyết định dự kiến | Giữ, thử wording khác, tách câu hỏi khác hoặc hoãn vì thiếu bằng chứng |

180 giây là giới hạn của bài thực hành, không phải ngưỡng để đánh giá năng lực. Nếu cần kéo dài để hỗ trợ tiếp cận hoặc trao đổi, đóng lượt đo ban đầu đúng nhãn rồi chuyển sang trao đổi ngoài lượt; không âm thầm đổi thời hạn cho một revision.

## 4. Sản phẩm mẫu: Museum Playtest Evidence Lab

Artifact có hai phần phải đi cùng nhau: màn nhỏ dùng được và bộ phiếu quan sát/quyết định. Một file CSV đẹp không bù việc game ghi sai; một graph đúng không bù phiếu hỏi dẫn dắt.

### 4.1. Danh mục asset và trách nhiệm

| Asset | Vai trò |
|---|---|
| L_MuseumEvidence | Map blockout duy nhất, revision cảnh cố định |
| BP_EvidenceWalker | Character đi bộ và camera, không tự ghi dữ liệu |
| BP_EvidencePC | Nhận input, giữ HUD, chuyển lệnh đến Manager |
| BP_EvidenceManager | Nguồn trạng thái nhiệm vụ, buffer sự kiện và summary |
| BP_ExhibitStation | Một ID cố định, box vùng đọc, nội dung tĩnh |
| BP_TaskSign | Text Render hiển thị đúng câu của revision |
| WBP_EvidenceHUD | Snapshot nội dung, tiến trình, trợ giúp và nút dừng |
| E_RunStage | Ready, Running, Terminal, Error |
| E_RunOutcome | None, Completed, Stopped, AssistedStop, Interrupted, Invalid |
| ST_EventRow / ST_RunSummary | Dữ liệu hữu hạn, không danh tính và không văn bản tự do |

Các tên RequestAction, ValidateFixture hoặc PublishSnapshot dưới đây là hàm do người học dựng, không phải node engine có sẵn. Các block là đặc tả graph. Kết nối các node cơ bản, Branch, Switch, Array, Set và Struct theo đúng thứ tự; chưa được gọi là project đã chạy.

### 4.2. Bố cục và camera

Đơn vị uu tương ứng cm. Sàn XY tại Z=0, kích thước 3600 × 2400, tâm (1800,0,0). Lối rộng ít nhất 400 uu, không bậc/cửa khóa/vật động. Tường chỉ giới hạn ngoài, đồ trưng bày đặt ngoài vùng đứng đọc.

| Thành phần | Vị trí world / cấu hình |
|---|---|
| PlayerStart | (200,0,96), yaw 0, nhìn +X |
| Biển nhiệm vụ | (700,0,150), mặt chữ hướng PlayerStart |
| A | ZoneBox tâm (1500,-700,100) |
| B | ZoneBox tâm (1500,700,100) |
| C | ZoneBox tâm (2600,0,100) |
| EXIT | ZoneBox tâm (3250,0,100) |

Mọi ZoneBox extent=(220,220,100), không xoay, scale=(1,1,1), không giao nhau. Extent là nửa kích thước. Không để ExhibitMesh chặn tâm vùng.

Character capsule radius=34, half height=88; kiểm spawn/sàn thật. WalkSpeed=300, không sprint/jump. Camera relative Z=64, FOV=80; giữ cùng mapping/độ nhạy/display giữa revision. Đây là dữ kiện fixture, không khuyến nghị chung.

Dựng blockout và kiểm collision trước. [Project Setup and Level Blockout, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/designer-01-project-setup-and-level-blockout-in-unreal-engine?application_version=5.6) tham khảo quy trình; hình học/nhiệm vụ này là thiết kế riêng. Ảnh top-down không chứng minh biển đọc được từ camera.

### 4.3. Biến revision duy nhất

BP_TaskSign có Enum SignRevision=R01/R02 được set trong Editor. BeginPlay chọn đúng câu ở mục 1 rồi Set Text cho TextRender. Không thay World Size, font, màu, transform hoặc nội dung HUD. Ghi thủ công một SourceRevision chung cho map, Character, UI và luật: MUSEUM_BASE_01. Hai phiên chỉ khác SignRevision.

Manager nhận SignRef đã gán, hỏi GetEffectiveRevision và GetEffectiveText; so đúng bảng cứng trước Ready. R01 mà Text thực là R02 phải SetupError. Không “sửa hộ” Text tại Manager rồi báo cấu hình đúng: việc ấy che phiên bản asset thực.

Cố định ánh sáng đủ đọc, exposure và tỷ lệ UI trong hồ sơ. Nếu người tham gia cần preset chữ lớn, chọn trước khi mở lượt, gắn PresentationPreset riêng và không ghép với nhóm preset khác như thể cùng điều kiện. Đáp ứng nhu cầu tương tác quan trọng hơn giữ một phép so không còn phù hợp; chỉ cần ghi trung thực ranh giới.

### 4.4. Lý do thiết kế

| Quyết định | Vì sao chọn | Giới hạn |
|---|---|---|
| Chỉ đổi Text | Câu hỏi wording rõ | Chưa biết tác động vị trí/ánh sáng |
| A rồi C, B tùy chọn | Có bước đầu và lựa chọn khám phá | Chọn B trước chưa đủ gọi nhầm |
| Event ngữ nghĩa, không quỹ đạo | Ít dữ liệu, kiểm tiến trình được | Không biết chi tiết hướng nhìn |
| Buffer RAM hữu hạn | Kiểm kê/xóa dễ | Đóng world có thể mất bằng chứng |
| Help có nhãn | Không che tác động hỗ trợ | Sau hỗ trợ không là hoàn tất độc lập |
| Một world mỗi lượt | Không lẫn lịch sử/reset ẩn | Tốn thao tác hơn |

Không đánh đổi quyền dừng, dữ liệu tối thiểu hoặc tính trung thực để lấy đủ lượt. Thiếu điều kiện thì hoãn.

### 4.5. Cổng bàn giao của một vòng thử đầu-cuối

Các mục 5–9 triển khai cùng một Museum Playtest Evidence Lab, không phải các snippet để ghép tùy ý. Đầu vào bàn giao là map/revision, câu R01 hoặc R02, bộ asset và preset đã audit; đầu ra gồm graph hoàn chỉnh, hồ sơ ca kỹ thuật, protocol và phiếu quyết định. Kế hoạch đủ chi tiết vẫn chưa là bằng chứng có người đã thử.

| Cổng | Bằng chứng cần nối với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | Bốn vùng, biển/câu thực, Character/input/display và revision đúng manifest | Dừng trước Start; sửa nguồn rồi kiểm lại, không đổi nhãn để ghép lượt |
| Sẵn sàng | Một bộ PC–Pawn–Manager–HUD đúng owner, Ready và chưa ghi Events | Giữ SetupError; không tính thời gian setup hoặc từ chối bắt đầu là lượt thất bại |
| Thực thi kỹ thuật | T01–T20 có trạng thái trước/sau, reason, count/seq và bằng chứng riêng | Ghi FAIL hoặc NOT RUN theo thực tế; chưa mở vòng diễn giải wording |
| Quan sát tự nguyện | Nhiệm vụ/protocol/preset chốt, quyền dừng rõ; ghi hỗ trợ và dữ liệu tối thiểu đã được phép | Hoãn hoặc dừng, không tự mở camera/mic, tuyển người hay bổ sung hồ sơ ngoài phạm vi |
| Phân tích | Mọi Start, terminal/missing report, nhóm revision và hỗ trợ được giữ; dữ kiện khác diễn giải | Không bù kết quả thiếu bằng số 0, trí nhớ hoặc lượt đã biết màn |
| Quyết định và kiểm lại | Một thay đổi, evidence refs, giải thích cạnh tranh, hồi quy và unknowns cụ thể | Giữ DEFERRED_UNTIL_EVIDENCE; dự kiến cải thiện không trở thành kết quả đã thu |

Sáu lựa chọn ở mục 4.4 có dấu vết tương ứng: diff Text bảo vệ phạm vi sửa; ProgressIndex kiểm luật A/C; event semantic kiểm thao tác được nhận; terminal/missing report làm rõ giới hạn RAM; hai loại hỗ trợ bảo vệ nhãn Independent; world mới ngăn lịch sử lẫn lượt. Mỗi dấu vết chỉ chứng minh lớp của nó, không thay bằng chứng cách hiểu.

**Ngoại lệ cần bàn giao rõ:** R02 có graph đúng nhưng một lượt dừng trước hoàn tất và không có final report. Giữ lượt ấy trong danh sách Start với trạng thái thiếu báo cáo, không tái tạo Duration hay gán Completed. Kiểm riêng lý do mất báo cáo trước khi dùng dữ liệu về wording. Người nhận phải truy được một quyết định từ câu hỏi tới evidence refs và điều chưa biết, không chỉ nhận một kết luận “rõ hơn”.

## 5. Hợp đồng dữ liệu: ít trường nhưng không nhập nhằng

### 5.1. Trạng thái và tiến trình

Manager giữ Stage=Ready trước khi bắt đầu. Ready chỉ tồn tại khi nguồn hợp lệ, PC–Pawn đúng và HUD đã được đăng ký. Người tham gia chưa bấm bắt đầu thì Events rỗng, không có StartTime và không có lượt “thất bại”.

Trong Running, ProgressIndex là số bước bắt buộc đã ghi nhận, thuộc {0,1,2}. RequiredIds là mảng hằng [A,C]. LastReadId ban đầu None, LastReadProgress=-1. Đọc nội dung không tự tăng ProgressIndex. Người chơi bấm G sau khi đọc ở đúng vùng để ghi nhận bước; tách đọc và cam kết giúp biết thao tác nào thực sự làm luật tiến triển.

| ProgressIndex | Bước tiếp theo | G được chấp nhận khi |
|---|---|---|
| 0 | A | Đang trong A, đã E đọc A ở index 0 |
| 1 | C | Đang trong C, đã E đọc C ở index 1 |
| 2 | EXIT | Đang trong EXIT và đã E đọc bàn EXIT ở index 2 |

B luôn có nội dung đọc được. G tại B trả OPTIONAL_NOT_REQUIRED và không xóa tiến trình. Đọc C quá sớm trả nội dung C nhưng G trả WRONG_ORDER. HUD không tự thêm mũi tên tới A; nếu không, cả R01/R02 nhận một nguồn chỉ dẫn khác và câu hỏi về biển không còn được cô lập.

LastReadId không là quyền vĩnh viễn. Khi index tăng, xóa LastReadId/LastReadProgress và nội dung panel để người chơi đọc bước mới. Nếu rời vùng rồi quay lại, G vẫn cần đúng vùng hiện tại và LastReadProgress. Vì nội dung tĩnh, cùng revision và cùng index, bài cho phép một lần đọc còn giá trị khi quay lại cùng trạm; ghi rõ chính sách này để khỏi vô tình biến khoảng cách thành luật ẩn.

### 5.2. Struct bản ghi

```text
ST_EventRow
  Seq: Integer
  ElapsedSeconds: Real
  Kind: Enum {Begin,Read,Commit,Help,Stop}
  ZoneId: Enum {None,A,B,C,EXIT}
  Reason: Name
  ProgressBefore: Integer
  ProgressAfter: Integer

ST_RunSummary
  EphemeralRunCode: Name
  SourceRevision: Name
  SignRevision: Enum {R01,R02}
  PresentationPreset: Name
  Outcome: E_RunOutcome
  TerminalReason: Name
  DurationSeconds: Real
  FinalProgress: Integer
  EventCount: Integer
  HelpCount: Integer
  WasAssisted: Boolean
  IsSyntheticTechnicalCase: Boolean
  RuntimeEvidence: String
```

EphemeralRunCode chỉ là mã lượt như T01 do người điều phối chọn, không có tên, email, tài khoản hay mã ghép xuyên nhiều buổi. Không tạo bảng đối chiếu với danh tính trong artifact. Không đặt tên Actor theo tên người tham gia. Trường RuntimeEvidence trong mẫu là NOT RUN; chỉ hồ sơ thực mới có giá trị quan sát và tham chiếu bằng chứng phù hợp.

Không có free-text trong event runtime, không ngày giờ tuyệt đối, địa chỉ mạng, giọng nói, ảnh, video hay raw location. Manager tính vùng từ vị trí hiện tại nhưng không đưa vector vào Events. Đây là tối thiểu hóa dữ liệu của bài, không phải tuyên bố rằng mọi sự kiện game đều vô hại hay mọi triển khai đều đáp ứng mọi yêu cầu quản trị.

### 5.3. Biến và giá trị khởi tạo

| Biến | Kiểu / giá trị |
|---|---|
| OwnerPC, OwnerPawn, HUD | Reference, được set khi RegisterOwner thành công |
| StationRefs | Array đúng 4 ref, ID A/B/C/EXIT duy nhất |
| SignRef | BP_TaskSign đã gán |
| Stage | Error cho tới khi đăng ký/audit xong, sau đó Ready |
| SourceRevision | MUSEUM_BASE_01 |
| SignRevisionFrozen | Chốt tại Start |
| ProgressIndex | 0 |
| LastReadId, LastReadProgress | None, -1 |
| Events | Array ST_EventRow, tối đa 128 |
| NextSeq | 1 |
| StartReal, LastAuditReal | Real, chưa có nghĩa trước Start |
| MaxDuration | 180.0 giây |
| MaxAuditGap | 1.0 giây, giới hạn chất lượng lượt của fixture |
| PollAccumulator | 0; dùng Tick tích lũy tới 0.1 giây để audit |
| HelpCount | 0 |
| WasAssisted, TerminalPublished | false |
| bAcceptingActions | false |
| SessionCode | Name, kiểm không rỗng và không nhận văn bản tùy ý |

Các ngưỡng 0.1 và 1.0 là lựa chọn thiết kế cho audit và loại lượt bị gián đoạn nặng, không là độ chính xác của quan sát tâm lý. Không bật ticking cho Station hoặc Sign khi không cần; chỉ Manager dùng Tick có công việc hữu hạn trong Running.

### 5.4. Đồng hồ và Duration

Dùng Get Real Time Seconds cùng world. [API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/GetRealTimeSeconds?application_version=5.5) mô tả nó không dừng theo game pause và không bị time dilation. Duration=Now-StartReal chỉ là thời gian trôi, không là thời gian đọc/tập trung/vận động thuần.

Mỗi action đọc Now một lần, kiểm hữu hạn/không lùi rồi dùng cho cả event lẫn deadline. Gián đoạn thì đóng Interrupted, không trừ thời gian đoán chừng. Game không tự biết nguyên nhân mất focus.

Bản đầu không pause rồi tiếp tục cùng lượt so sánh. Stop là kết thúc; trao đổi sau đó không cộng vào Duration đã chốt.

## 6. Dựng Station, Sign và phép xác định vùng

### 6.1. BP_ExhibitStation

Component tree: DefaultSceneRoot → ZoneBox, LabelText, ExhibitMesh. ZoneBox là box tham chiếu, không chặn Pawn; không dùng event overlap làm nguồn sự thật. Đặt collision No Collision vì phép kiểm trong bài là hình học vị trí. ExhibitMesh có simple collision chỉ khi cần giới hạn đi; đặt ngoài ZoneBox để người chơi không bị chặn khi đứng đọc. LabelText hiển thị ID và hình nhận diện khác nhau ngoài màu.

Biến Instance Editable: StationId, ContentText. Chỉ bốn ID đã nêu được phép tồn tại trong registry. GetDescriptor trả ID, box world transform và unscaled extent. Cả scale box lẫn Actor phải là (1,1,1); không thay scale sau BeginPlay. Nội dung A/C có độ dài tương đương, B có ghi “trạm tham khảo”, EXIT giải thích thao tác kết thúc. Không để nội dung trạm A vô tình nhắc đáp án gợi ý khác giữa revision.

Manager ValidateFixture duyệt registry một lần:

1. Ref hợp lệ, ở đúng world, class đúng.
2. Có đúng bốn ID, không None, không trùng, ref cũng không trùng.
3. Transform/extent đúng bảng fixture trong dung sai cấu hình 0.1 uu; scale đúng.
4. ContentText không rỗng; ExpectedContentRevision khớp hằng của map.
5. Các box không giao nhau theo dữ kiện đã audit; với box không xoay, so khoảng trên từng trục.
6. SignRef, player context và presentation preset hợp lệ.

Dữ kiện transform là kiểm kỹ thuật, không tự chứng minh người dùng đọc thấy chữ. Audit tĩnh và quan sát từ camera là hai mục riêng trong hồ sơ.

### 6.2. ResolveZone: hàm thuần có reason

Đầu vào PawnRef đã xác minh; đầu ra ZoneId, ResolveReason. Dùng Get Actor Location một lần. Với từng ZoneBox, Inverse Transform Location đưa điểm vào local; so abs(X)≤extent.X, abs(Y)≤extent.Y, abs(Z)≤extent.Z. Vì scale bị khóa 1, không có tranh luận extent local hay world trong fixture.

```text
ResolveZone(PawnRef)
  if PawnRef invalid -> (None,INVALID_PAWN)
  P = PawnRef.GetActorLocation
  if P not finite -> (None,INVALID_LOCATION)
  Matches = empty
  for each Ref in StationRefs:
    if Ref invalid -> (None,INVALID_STATION)
    L = Ref.ZoneBox.InverseTransformLocation(P)
    if abs(L.X)<=Ex and abs(L.Y)<=Ey and abs(L.Z)<=Ez:
      add Ref.StationId to Matches
  if Matches.Count==0 -> (None,OUTSIDE)
  if Matches.Count>1 -> (None,AMBIGUOUS_ZONE)
  return (Matches[0],ZONE_VALID)
```

Boundary là inclusive như trên; dùng đúng một hàm cho E, G và prompt. Tại mép chính xác, người điều phối không được đổi kết quả vì “nhìn có vẻ bên ngoài”. Nếu nhiều vùng khớp, đó là lỗi nguồn, không chọn A vì thứ tự Array. Không có truy vấn ngắm hay theo dõi camera; chỉ có kiểm vùng đứng hiện tại.

UI có thể cập nhật prompt bằng ResolveZone trong audit 0.1 giây. Prompt là gợi ý gần nhất, không là quyền thao tác. E/G luôn tính vùng mới tại thời điểm bấm, nên vừa đi ra mà prompt chưa đổi không làm người chơi được commit ở xa.

### 6.3. BP_TaskSign

Tạo DefaultSceneRoot, biển mesh trang trí và TextRender hướng về sảnh. Không dùng màu làm khác biệt R01/R02. Function ApplyRevision chọn câu bằng Switch, Set Text đúng một lần khi khởi tạo. GetEffectiveText lấy Text hiện có, không trả lại chỉ biến yêu cầu. GetEffectiveRevision trả Enum và bApplied.

Manager lưu cả Enum lẫn nội dung đã chốt; Running audit nếu Enum/text/transform đổi thì terminal Invalid với SOURCE_CHANGED. Nội dung khác vì cập nhật asset phải thành revision mới trong world mới. Không hỗ trợ hot-swap A/B trong cùng lượt.

## 7. BP_EvidencePC và HUD: ý định không được đi tắt vào luật

### 7.1. Khởi tạo có thứ tự và nguồn sở hữu

GameMode chọn BP_EvidencePC và BP_EvidenceWalker làm class mặc định. Walker giữ movement/look input của project đã audit, bỏ jump/sprint cho fixture. PC không spawn thêm Pawn. Level có đúng một Manager đã đặt, StationRefs và SignRef gán bằng instance trong Details.

PC BeginPlay:

```text
Get Controlled Pawn -> Cast BP_EvidenceWalker
Get All Actors Of Class BP_EvidenceManager
if count!=1 or Pawn invalid -> show local setup error; no Start
Create Widget WBP_EvidenceHUD, OwningPlayer=self -> store HUD
HUD.InitializeOwner(self)
Manager.RegisterOwner(self,Pawn,HUD)
if rejected -> HUD.ShowSetupError(reason); return
HUD.AddToViewport
Set Input Mode Game And UI with HUD focus; ShowMouseCursor=true
HUD.ShowReadyInstruction
```

Dùng [Widget Blueprints, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/widget-blueprints-in-umg-for-unreal-engine?application_version=5.6) để dựng Designer/Graph; [AddToViewport, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/UMG/Blueprint/UUserWidget/AddToViewport?application_version=5.5) là API đưa widget vào viewport. Bài dùng snapshot và event riêng, không binding Text gọi logic nhiệm vụ mỗi frame.

RegisterOwner kiểm PC local, Pawn.GetController==PC và PC.GetPawn==Pawn, HUD owning player đúng; nhận đúng một lần khi Stage chưa Running/Terminal. Nếu cùng bộ ref gọi lại trước Start, trả ALREADY_REGISTERED không tạo thêm view. Bộ ref khác bị từ chối, không cướp owner.

Khi Manager.BeginPlay xảy ra trước PC, nó chỉ lưu trạng thái Error/UNREGISTERED và chờ RegisterOwner; không chạy ValidateOwner để báo lỗi vĩnh viễn do thứ tự BeginPlay. Trong RegisterOwner, gọi Sign.EnsureApplied trước ValidateFixture: hàm của Sign chỉ áp dụng revision cấu hình của chính nó nếu bApplied=false, rồi trả kết quả thực. EnsureApplied được phép ở bước chuẩn bị, không sửa cấu hình sai và không chạy lại trong Running. BeginPlay của Sign cũng gọi cùng hàm idempotent, nên thứ tự Actor không quyết định Ready. Nếu vẫn thiếu dữ kiện thì dừng setup trước khi mời thử, không retry vô hạn.

### 7.2. HUD và input

HUD có TextBlock nhiệm vụ chung, panel nội dung, prompt, progress, HelpStatus, SessionStatus; Button Start/Read/Commit/Help/Stop. Ready cho “Bắt đầu” hoặc “Chưa bắt đầu”; lựa chọn sau về trung tính, không summary.

| Ý định | Phím thiết kế | Nút UI |
|---|---|---|
| Read | E | Đọc trạm hiện tại |
| Commit | G | Ghi nhận bước |
| Help | H | Xem gợi ý |
| Stop | P | Dừng lượt |

P tránh xung đột Escape dừng PIE ở một số chế độ. Hiển thị cách thoát và kiểm trước buổi. Input khác là preset riêng, không đổi giữa Running rồi ghép số.

Mọi nút gửi PC→Manager với CallerPC=self; không sửa index trong widget. Không bind cùng E/G/H ở cả Character và PC. Running khóa Start, giữ Stop dễ tiếp cận. Kiểm Game And UI để click UI không quay camera hoặc tạo thêm action nền. Widget nhận thao tác của nó, không cho cùng intent đi tiếp hai đường. Không tự hứa đa thiết bị trước khi kiểm.

### 7.3. Hợp đồng snapshot

PublishSnapshot tạo struct chỉ gồm text, progress, stage/outcome, help flag và enabled state. Widget nhận dữ liệu, Set Text cho mọi field kể cả placeholder. Không truyền StationRef hay PawnRef vào nội dung view. Mỗi lần đổi panel cũng đặt rõ empty/neutral; không chỉ sửa tiêu đề mà giữ đoạn văn cũ.

Ready hiển thị thông tin tự nguyện và điều khiển cơ bản, không tiết lộ wording revision khác. Running hiển thị số bước đã ghi nhận 0/2, 1/2, 2/2; không hiển thị “hãy tới A” ngoài biển cho tới khi người dùng tự bấm Help. Đây là lựa chọn để câu hỏi về biển còn nghĩa, không là yêu cầu áp dụng mọi màn thực.

Terminal khóa Read/Commit/Help, giữ Stop không còn tác dụng thay outcome. Nó chỉ hiển thị lý do kết thúc và lựa chọn đóng view. Không tự đánh giá “bạn làm tốt/kém”; mục tiêu thử là chất lượng thiết kế, không xếp hạng người tham gia.

## 8. Manager: Start, ghi sự kiện và action có tính nguyên vẹn

### 8.1. Start và mốc nhiệm vụ

RequestStart chỉ nhận khi Ready, đúng owner, fixture hợp lệ và code thuộc danh sách mã lượt không danh tính. Nút Start xác nhận muốn vào lượt, không thay việc giải thích mục đích/dữ liệu ngoài game.

Đọc Now hữu hạn; reset index/read state/Events/HelpCount/WasAssisted/NextSeq/TerminalPublished. Chốt revisions/preset, gán StartReal=LastAuditReal=Now, Stage=Running, bAcceptingActions=true. Thêm Begin tại elapsed=0, index 0→0 rồi publish.

Không dùng BeginPlay vì lẫn setup; không dùng E đầu vì bỏ mất thời gian tìm biển. Mốc là Start được nhận sau khi sẵn sàng.

### 8.2. Reserve, append và nguyên tắc không làm nửa action

Một action có hiệu lực tạo đúng một hàng. Row chứa cả kết quả từ chối để nhìn thấy các thử sai, nhưng không log mỗi lần UI refresh. Invalid owner hoặc gọi khi không Running bị từ chối mà không ghi vào lượt đã đóng.

Events tối đa 128. Chỉ dùng 127 hàng đầu cho Begin/Read/Commit/Help; để hàng cuối cho Stop khi có thể. Trước mọi domain mutation, hàm EnsureEventRoom kiểm Count<127. Nếu đầy, CloseRun(Invalid,EVENT_CAPACITY) ngay; không commit bước rồi mới phát hiện không lưu được bằng chứng.

```text
BeginAction(CallerPC) -> ok, Now, reason
  if Stage!=Running or !bAcceptingActions -> reject NOT_RUNNING
  if CallerPC!=OwnerPC or owner pair invalid:
    CloseRun(Invalid,OWNER_LOST); reject
  Now = GetRealTimeSeconds
  if !finite(Now) or Now<LastAuditReal:
    CloseRun(Invalid,CLOCK_INVALID); reject
  if Now-StartReal>=MaxDuration:
    CloseRun(Stopped,TIME_LIMIT); reject
  if SourceChanged:
    CloseRun(Invalid,SOURCE_CHANGED); reject
  if Events.Count>=127:
    CloseRun(Invalid,EVENT_CAPACITY); reject
  return ok,Now

AppendDomainRow(Now,Kind,Zone,Reason,Before,After)
  assert Stage==Running, Count<127, finite(Now)
  Row=(NextSeq,Now-StartReal,Kind,Zone,Reason,Before,After)
  Events.Add(Row)
  NextSeq += 1
```

Assert ở đây là bất biến cần nối thành Branch và lỗi rõ trong Blueprint, không là macro code có sẵn. Nếu bất biến hỏng, đóng Invalid, không tiếp tục “best effort” với report có lỗ. Count, Seq và thời gian được kiểm khi tạo Summary.

Nhánh từ chối sai thứ tự vẫn là domain action hợp lệ để ghi: Before==After, Reason có tên. Không trộn nó với request thiếu quyền sở hữu. Lệnh sau terminal không tăng count; nếu cần kiểm kỹ thuật lệnh ấy, quan sát giá trị trả về ngoài Events chứ không sửa summary đã chốt.

### 8.3. Read: snapshot mới từ vùng hiện tại

RequestRead gọi BeginAction rồi ResolveZone. OUTSIDE tạo Read/NO_STATION, xóa panel và LastRead*. INVALID_STATION, INVALID_LOCATION hay AMBIGUOUS_ZONE làm CloseRun Invalid vì nguồn/miền dữ liệu không còn hợp đồng; không tiếp tục ghi “người chơi chọn sai”.

Với ID A/B/C/EXIT hợp lệ: lấy ContentText của đúng ref theo registry, set LastReadId=ID, LastReadProgress=ProgressIndex; gán PanelText và PanelId, Append Read/CONTENT_SHOWN với Before==After rồi publish. Không cộng “đã đọc hiểu” từ CONTENT_SHOWN. Sự kiện chỉ xác nhận yêu cầu hiển thị được chấp nhận, không biết mắt hay sự chú ý của người dùng.

Nếu thiếu nội dung hoặc revision trạm thay, CloseRun Invalid; không tự lấy nội dung lần trước. Khi có nhiều request rất nhanh, graph synchronous của bài không Delay/async trong action, nên thứ tự xử lý là thứ tự các call được nhận. Không hứa nó là thứ tự vật lý của mọi thiết bị.

### 8.4. Commit: luật tăng tiến trình

```text
RequestCommit(CallerPC)
  BeginAction -> Now,Before=ProgressIndex
  ResolveZone -> ID,Reason
  if invalid source -> CloseRun(Invalid,Reason); return
  if ID==None:
    ClearReadPanel
    Append Commit,None,OUTSIDE_STATION,Before,Before
    Publish; return
  if ID==B:
    Append Commit,B,OPTIONAL_NOT_REQUIRED,Before,Before
    PublishReason; return
  Expected = (Before<2 ? RequiredIds[Before] : EXIT)
  if ID!=Expected:
    Append Commit,ID,WRONG_ORDER,Before,Before
    PublishReason; return
  if LastReadId!=ID or LastReadProgress!=Before:
    Append Commit,ID,READ_FIRST,Before,Before
    PublishReason; return
  if Before<2:
    ProgressIndex=Before+1
    ClearReadPanel
    Append Commit,ID,STEP_ACCEPTED,Before,ProgressIndex
    Publish; return
  Append Commit,EXIT,EXIT_ACCEPTED,2,2
  CloseRun(Completed,TASK_COMPLETED)
```

Ngoài trạm thì panel bị xóa để không giữ quyền từ nơi cũ. WRONG_ORDER hoặc READ_FIRST không làm mất bước đã hoàn tất. Ghi rõ điều này trong phản hồi để người dùng không tưởng phải làm lại từ đầu.

Ở EXIT sau khi đủ hai bước, E hiển thị lời xác nhận và G mới hoàn tất. Đi ngang qua bàn ra không tự đóng lượt; việc người chơi nhận ra phải xác nhận là một phần thiết kế cần thử. Nếu muốn đổi thành tự hoàn tất, đó là một sửa đổi luật riêng, không ghép cùng wording biển.

Append EXIT_ACCEPTED dùng một slot domain, còn CloseRun có hàng Stop cuối nếu còn chỗ. Việc đã reserve Count<127 bảo đảm tối đa 128 hàng; nếu có action lồng lại gây vượt giới hạn thì lỗi bất biến, không cắt bớt hàng đầu để giấu mất Begin.

### 8.5. Help và giới hạn của “có hỗ trợ”

RequestHelp qua BeginAction rồi tăng HelpCount, WasAssisted=true. Nó hiển thị cố định: “Trên biển có thứ tự A, C và bàn Kết thúc. Bạn có thể đọc lại bất kỳ lúc nào.” Append Help/IN_GAME_HINT với index không đổi. H không tự tele hoặc đọc trạm, không reset thời gian.

Trong summary, WasAssisted chỉ có nghĩa **đã dùng gợi ý trong game**; tên field không chứng minh ngoài phòng không có ai trợ giúp. Phiếu người điều phối giữ ExternalHelpObserved riêng; khi phân tích, Independent=false nếu một trong hai loại hỗ trợ được ghi nhận. Nếu không quan sát được có hỗ trợ ngoài game hay không, ghi Unknown chứ không tự false.

H lặp vẫn tăng HelpCount và có event vì đó là action khác được nhận, nhưng panel gợi ý không xếp chồng widget. Nhìn con số ấy không thể kết luận mức độ khó: có thể người chơi kiểm nút hoặc muốn đọc lại. Cần giữ chuỗi và câu trả lời sau lượt.

### 8.6. CloseRun: một summary, đúng lý do, không ghi tiếp

CloseRun(Outcome,Reason) là hàm duy nhất đi từ Running sang Terminal. Guard nếu TerminalPublished=true hoặc Stage!=Running thì trả ALREADY_TERMINAL, không thay kết quả.

1. Chốt bAcceptingActions=false trước mọi publish để callback UI không tạo action mới.
2. Đọc Now một lần. Nếu clock không hợp lệ, Duration dùng NOT AVAILABLE trong view và Summary có reason CLOCK_INVALID; không gán 0 như thời gian thật. Trong struct, thêm bDurationValid Boolean để phân biệt số placeholder.
3. Nếu Events.Count<128 và Now hợp lệ, thêm hàng Stop với Elapsed, reason và index hiện tại; Seq tăng đúng một.
4. Gán Stage=Terminal, TerminalPublished=true; tạo Summary từ cấu hình đã chốt và dữ liệu hiện có. Outcome không được nhận None.
5. Yêu cầu PC dừng nhận movement/look của lượt, rồi publish terminal snapshot. Không teleport hoặc xóa scene trước khi đã chốt trạng thái.
6. Tắt Tick của Manager; không có timer/latent job do Manager tạo.
7. Chỉ UI còn nút đóng; đóng widget không mở lượt mới. Muốn thử tiếp phải world mới, preflight lại.

Field bDurationValid thuộc ST_RunSummary bên cạnh DurationSeconds; khi false, người nhận không đưa số vào tính trung vị. RuntimeEvidence vẫn là hồ sơ do người dựng cập nhật sau thực nghiệm, không có đoạn graph tự Set “PASS”.

Stopped/USER_STOP khác Stopped/TIME_LIMIT. AssistedStop chỉ dùng cho trường hợp người điều phối đã ghi nhận trợ giúp ngoài game rồi đề nghị kết thúc, không suy từ HelpCount. Trong bản graph tối thiểu, nút Stop tạo Stopped/USER_STOP; worksheet phân loại ExternalHelp riêng. Nếu không triển khai lệnh operator có kiểm quyền, không tự thêm Outcome AssistedStop trong dữ liệu runtime.

Khi PC.EndPlay hoặc owner mất, gọi Manager.CloseRun(Interrupted,WORLD_OR_OWNER_ENDING) nếu ref còn hợp lệ. Dữ liệu RAM có thể không còn để xem sau world đóng; worksheet ghi INTERRUPTED_NO_FINAL_REPORT nếu chưa nhận summary, không dựng lại report từ ký ức. Không gọi việc EndPlay chạy là bảo đảm đã lưu được dữ liệu.

## 9. Audit hữu hạn, UI và kiểm kỹ thuật trước khi mời thử

Manager Tick chỉ hoạt động khi Running. Tích lũy DeltaSeconds để không audit mọi frame; khi accumulator≥0.1, đặt accumulator=0 và đọc Now. Nếu Now-LastAuditReal>1.0 hoặc Now lùi, CloseRun Invalid/AUDIT_GAP_OR_CLOCK. Nếu còn hợp lệ thì LastAuditReal=Now, kiểm ref/quan hệ owner, Sign revision/text/transform và thời hạn. ResolveZone chỉ để tạo prompt mới, không ghi position hay từng lần chuyển vùng.

Nếu Pawn rời giới hạn sàn do collision lỗi, gọi Invalid/OUT_OF_FIXTURE, không coi là “khám phá thú vị” trong bộ số so wording. Quy định vị trí gốc capsule X thuộc [0,3600], Y thuộc [-1200,1200], Z thuộc [0,240]; đây là guard fixture, không là khóa đường đi ẩn. Người dựng phải bảo đảm collision nhìn thấy hợp lý trước.

Về movement, BP_EvidenceWalker có Axis MoveForward và MoveRight: lấy yaw của ControlRotation, tạo forward/right vector nằm ngang, gọi Add Movement Input với giá trị trục. Axis Turn/LookUp nối Add Controller Yaw/Pitch Input; khóa pitch theo cấu hình đã audit, không tự đổi FOV. PC có thể khóa movement/look khi Ready/Terminal bằng gate bRunInputEnabled đọc từ Stage. Khi Running, chỉ thao tác menu mới chuyển focus; không Set Actor Location trên Tick.

Tạo input bằng cơ chế project đang dùng và ghi tên asset mapping trong manifest. Nếu dùng Enhanced Input, mapping hành động và trigger phải là một bộ nhất quán; không thêm song song legacy mapping cho cùng phím. Dữ kiện bắt buộc để nghiệm thu là một physical press chỉ tạo một intent và giữ release không sinh lặp không mong muốn. Bài không coi các tên key ở bảng là cấu hình tự có trong mọi template.

### 9.1. Manifest và hồ sơ từng lượt

```text
QuestionId=SIGN_FIRST_STEP
SourceRevision=MUSEUM_BASE_01
SignRevision=R01|R02
Map=L_MuseumEvidence
EngineVersion=<thực tế>
BuildMode=<PIE New Window|Standalone|Packaged cụ thể>
StartMode=DefaultPlayerStart
Display=<resolution,UI scale>
InputPreset=<asset/revision đã audit>
PresentationPreset=<đã chốt trước Start>
RunCode=<mã lượt không danh tính>
IsSyntheticTechnicalCase=true|false
ExternalHelpObserved=Yes|No|Unknown
RuntimeStatus=NOT RUN
```

Không gom PIE và bản đóng gói vào một bảng so thời gian mà không giữ cột mode. Không áp dụng một thay đổi Keep Simulation Changes giữa hai revision rồi bỏ qua nó trong manifest. Nếu cần sửa, dừng series, tạo nguồn mới và kiểm kỹ thuật lại.

### 9.2. Bộ ca kỹ thuật độc lập

Các hàng dưới đây là Expected, hiện đều NOT RUN. Mỗi ca world mới trừ khi ghi rõ chuỗi. Biến thể phá nguồn phải phục hồi trước ca kế tiếp. Không cần mời người tham gia để chạy các ca này.

| Ca | Setup/thao tác | Oracle có thể đối chiếu |
|---|---|---|
| T01 | Registry nền, chờ Ready nhưng chưa Start | Events=0, chưa có Duration, movement lượt bị khóa |
| T02 | Bấm Start hai lần | Một Begin; lần hai NOT_READY/NOT_RUNNING tương ứng, không reset mốc |
| T03 | A: E rồi G; C: E rồi G; EXIT: E rồi G | Progress 0→1→2, một Completed và một summary |
| T04 | C: E rồi G ngay từ đầu | Nội dung C hiện; WRONG_ORDER, index vẫn 0 |
| T05 | Tại A chỉ bấm G | READ_FIRST, không tiến bước |
| T06 | B: E rồi G | CONTENT_SHOWN rồi OPTIONAL_NOT_REQUIRED, index không đổi |
| T07 | A: E, đi ra ngoài rồi G | Resolve mới=OUTSIDE; panel/read state được clear, không commit |
| T08 | Commit A, sau đó G ở C chưa E | READ_FIRST tại index 1; không mượn lần đọc trước |
| T09 | Bấm H hai lần | Hai Help rows, HelpCount=2, một panel gợi ý, index không đổi |
| T10 | Stop sau bước A, rồi thử G/H | Một terminal USER_STOP; count/summary không đổi sau đóng |
| T11 | Chờ tới giới hạn mà chưa hoàn tất | TIME_LIMIT, không giả Completed; Duration được chốt một lần |
| T12 | Audit gap vượt 1 giây do can thiệp kỹ thuật | Invalid, không ghép lượt vào nhóm thời gian sạch |
| T13 | Làm Events đạt 127 rồi thử action | EVENT_CAPACITY trước mutation; có tối đa 128 hàng |
| T14 | Đổi text hoặc transform Sign khi Running | Invalid/SOURCE_CHANGED, không đổi nhãn revision để bỏ qua |
| T15 | Registry thiếu C hoặc trùng ID A | SetupError trước Start, không mở lượt giả |
| T16 | Hai vùng đọc cùng chứa Pawn do nguồn sửa | Invalid/AMBIGUOUS_ZONE, không chọn theo Array order |
| T17 | OwnerPC bị mất Pawn giữa lượt | Interrupted/owner reason, không nhận lệnh từ PC khác |
| T18 | Click UI Read so với phím E | Mỗi thao tác tạo đúng một intent, cùng luật ResolveZone |
| T19 | Kết thúc PIE trước khi xem summary | Có thể mất RAM; hồ sơ ghi thiếu final, không tự nhận saved |
| T20 | R01 enum nhưng Text là câu R02 | Preflight bị từ chối, không ghép sai phiên bản |

T13 dùng hàm audit gọi Help tuần tự, IsSyntheticTechnicalCase=true; bỏ nút fill buffer khỏi bản người tham gia. T12/T16 là ca triển khai, không thử phản ứng con người.

Chỉ khi graph/asset thật đã có và từng ca đã được thực hiện thì điền Observed, trạng thái và evidence. Compile thành công không điền thay 20 hàng; một video không có revision cũng chưa xác nhận được wording nào đang được thử.

## 10. Tổ chức buổi thử có người: kế hoạch, không phải kết quả

### 10.1. Chuẩn bị và quyền dừng

Giải thích rằng đang thử màn, không đánh giá năng lực; tham gia là tự nguyện, có thể bỏ câu hỏi hoặc dừng. Nêu đúng dữ liệu định ghi, ai xem, giữ bao lâu và cách đề nghị không dùng. Áp dụng quy trình phù hợp của tổ chức trước khi thử; bài không thay hướng dẫn quản trị.

Artifact không mời người, mở camera/mic, ghi màn hình, gửi analytics hoặc lưu file tự động. Phần bổ sung cần được cho phép riêng. Kế hoạch tối thiểu chỉ dùng sự kiện RAM và ghi chú không danh tính, không cần tên thật để nhận ra biển chưa rõ.

Đối tượng phải phù hợp câu hỏi, chẳng hạn người chưa thấy màn dùng preset đã kiểm. Đội thiết kế không tự trở thành người mới. Vài lượt có thể phát hiện vấn đề cụ thể, không đại diện mọi nhóm hoặc chứng nhận tiếp cận toàn diện.

### 10.2. Kịch bản chuẩn

Lời mở đầu dự kiến: “Bạn có thể khám phá phòng và hoàn tất chuyến tham quan theo thông tin trong màn. Đây là thử màn, không phải thử bạn. Có trợ giúp và nút dừng, bạn có thể dùng bất cứ lúc nào.” Học phím ở vùng riêng, chưa đi qua biển A/C.

Nếu dùng nói thành lời, giữ cùng protocol; nó có thể làm thời gian thay đổi. Câu “Bạn đang nghĩ gì ở đoạn này?” trung tính hơn “Bạn thấy biển A chưa?”. Câu sau đã chỉ dẫn, phải gắn can thiệp.

Không sửa màn giữa lượt. Dừng khi người tham gia muốn, gặp khó chịu, lỗi kỹ thuật hoặc hết thời hạn thỏa thuận. Ưu tiên hỗ trợ hơn tính sạch phép so rồi ghi nhãn đúng; không giữ ai mắc kẹt để lấy số.

### 10.3. Phiếu quan sát và dữ liệu tối thiểu

| Mục | Cách ghi |
|---|---|
| FirstBranchObserved | Left/Right/None/NotObserved; không suy từ Read đầu |
| Situation và VisibleAction | Bối cảnh, hành động thấy được, mốc event liên quan |
| ExternalHelp | Yes/No/Unknown và loại can thiệp ngắn |
| AfterRunAnswer | Ý liên quan về cách hiểu, không chi tiết nhận diện |
| IssueCandidate | Dữ kiện → giải thích có thể có → kiểm tiếp |

Hỏi sau lượt trước khi giải thích đáp án: “Theo bạn nhiệm vụ là gì?”, “Ở đoạn nào bạn chưa chắc làm gì tiếp?”, “Thông tin nào giúp bạn quyết định?”. Không nhớ thì ghi không nhớ; không đọc lời giải rồi yêu cầu đồng ý.

RAM có thể mất khi world đóng. Nếu có quyền giữ hồ sơ, chỉ chuyển trường tối thiểu cần dùng trước khi đóng; kiểm người xem/thời hạn. Không sao chép raw desktop hoặc toàn nhật ký hệ thống. Nếu người tham gia yêu cầu không dùng, không giữ bản khác dưới tên backup trái ý họ.

## 11. Phân tích: từ quan sát tới quyết định sửa

### 11.1. Phân loại trước khi tính

Liệt kê mọi Start, kể cả Stopped, Invalid và thiếu report, theo revision/preset/mode. Independent có Yes/No/Unknown, kết hợp gợi ý trong game và hỗ trợ bên ngoài. Công bố mẫu số của “hoàn tất độc lập”; không xóa lượt dừng hoặc nhập hỗ trợ vào độc lập.

Invalid do collision không là lỗi hiểu nhiệm vụ, nhưng vẫn phải báo lý do loại khỏi phép so. Thời gian chỉ tính cho nhóm đúng điều kiện. **Ví dụ dựng:** ba Completed độc lập có Duration 52, 68, 91 giây, trung vị 68. USER_STOP ở giây 40 không thành “hoàn thành 40 giây”. Đây là phép tính minh họa, không là kết quả đã thu.

### 11.2. Dữ kiện khác diễn giải

Mẫu vấn đề cần điền từ quan sát thật: nhánh đầu được thấy, Read đầu ở B, câu trả lời chưa nêu bước đầu. Có thể giả thuyết wording chưa rõ, nhưng còn giải thích cạnh tranh: tò mò, chữ nhỏ hoặc camera lệch. Kiểm preset/camera và hỏi cách hiểu trước khi kết luận.

Log Read(B) không chứng minh nhánh đầu hoặc hiểu sai biển. Nếu ghi chú và log mâu thuẫn, giữ mâu thuẫn. Tần suất cũng không là toàn bộ độ nghiêm trọng: Stop không tiếp cận được cần ưu tiên dù mới thấy trong một ca; sở thích màu không tự quan trọng hơn khả năng tiếp tục.

### 11.3. Phiếu thay đổi một biến

```text
DecisionId=SIGN_D01
QuestionId=SIGN_FIRST_STEP
EvidenceRefs=<row/ghi chú được phép dùng hoặc NOT COLLECTED>
ObservedFacts=<sự kiện thực>
Interpretation=<giả thuyết>
CompetingExplanation=<điều chưa loại trừ>
Change=R01 Text -> R02 Text, các thuộc tính khác giữ nguyên
ExpectedEffect=<dấu hiệu muốn kiểm>
RegressionChecks=<T01..T20 liên quan>
RetestPlan=<đối tượng/protocol/preset, kiểm hiệu ứng học>
Outcome=NOT RUN
Decision=DEFERRED_UNTIL_EVIDENCE
```

Text gồm câu chữ, độ dài và mức cụ thể, không cô lập riêng từng yếu tố. Nếu R02 có vẻ tốt hơn, chỉ kết luận phương án wording đáng giữ/kiểm tiếp trong điều kiện đó; không chứng minh biển dài hơn luôn tốt.

Người đã chơi R01 biết A/C khi thử R02. Đổi thứ tự không xóa trí nhớ. Ưu tiên FirstExposure cho câu hỏi bước đầu; Returning dùng riêng cho học/kiểm hồi quy. Nhóm nhỏ không kiểm soát không tạo khẳng định nhân quả mạnh.

### 11.4. Giữ, sửa hoặc hoãn

| Bằng chứng | Hướng quyết định |
|---|---|
| Kỹ thuật chưa tin được | Sửa fixture, chưa so wording |
| Có chuỗi quan sát nhưng nhiều giải thích | Chọn kiểm phân biệt, không sửa mọi thứ |
| Phương án mới rõ hơn ở điều kiện đã thử, không thấy hồi quy liên quan | Giữ tạm với phạm vi/câu hỏi còn mở |
| Thêm chữ gây khó với preset cần hỗ trợ | Kiểm trình bày ở vòng riêng, không hy sinh hỗ trợ |
| Chưa có dữ liệu thực hoặc dữ liệu thiếu | NOT RUN/insufficient evidence |

Kết thúc bằng chủ sở hữu quyết định và dữ kiện còn thiếu. “Chưa có FirstExposure ở R02” cụ thể hơn “cần test thêm”. Lịch không là lý do điền kết quả chưa thu.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ai cũng hoàn thành nên báo màn rõ | Chỉ tính người đi tới cuối làm lượt dừng biến mất, mẫu số không còn phản ánh mọi Start | Kê mọi Start và terminal/missing report, nêu mẫu số cùng lý do loại từng nhóm |
| Thấy Read(A) nên ghi “đọc hiểu A” | Log hiển thị bị nhầm thành nhận thức, dẫn tới sửa sai vấn đề thiết kế | Giữ tên CONTENT_SHOWN theo hành vi hệ thống; hỏi cách hiểu sau lượt và lưu Unknown nếu chưa biết |
| R02 nhanh hơn nên kết luận wording thắng | Người đã biết màn hoặc preset khác tạo yếu tố lẫn, không tách được hiệu ứng riêng của câu | Tách FirstExposure/Returning và điều kiện, hạ mức khẳng định rồi kiểm một biến |
| Người điều phối liên tục nhắc đường | Nguồn chỉ dẫn ngoài game thay đổi nhiệm vụ thực, nên hoàn tất không còn độc lập | Ưu tiên hỗ trợ rồi ghi ExternalHelp; giữ lượt trong nhóm có hỗ trợ, không xóa |
| Thay biển, ánh sáng và tốc độ cùng lúc | Nhiều đầu vào đổi khiến không biết yếu tố nào giải thích sai khác | Tạo vòng riêng, khóa manifest và kiểm diff thuộc tính trước mỗi revision |
| Xóa lượt Invalid để bảng đẹp | Che lỗi fixture và làm mẫu thiên lệch, người nhận không đánh giá được độ tin cậy | Giữ lý do loại trong danh sách mọi Start; sửa nguồn trước lượt mới và tách nhóm phân tích |
| Buffer đầy nhưng tiến trình vẫn tăng | Mutation trước reserve làm luật đã đổi nhưng thiếu dấu vết, summary không còn trọn vẹn | EnsureEventRoom trước action; đóng Invalid/EVENT_CAPACITY và kiểm index giữ nguyên ở T13 |
| UI còn đoạn văn cũ ngoài vùng | Snapshot không xóa đủ field, nội dung cũ bị hiểu là quyền commit ở chỗ mới | ClearReadPanel và publish placeholder qua cùng đường từ chối; đối chiếu E rồi rời vùng rồi G |
| Thời gian có nhiều số lẻ nên coi rất chính xác | Định dạng bị coi là độ chính xác phép đo, bỏ qua mốc Start/gap và loại lượt | Giữ mốc/loại Duration cùng bDurationValid; làm tròn khi trình bày và nêu giới hạn |
| Ghi âm/quay màn vì “tiện xem lại” | Thu quá nhu cầu, chưa rõ quyền/người xem làm thay đổi phạm vi dữ liệu đã thỏa thuận | Dùng ghi chú tối thiểu; chỉ bổ sung sau quy trình cho phép riêng, không tự bật công cụ thu |
| Một lời khen trở thành toàn bộ kết luận | Hỏi dẫn dắt hoặc bỏ hành vi mâu thuẫn khiến diễn giải được chọn theo ý muốn | Giữ dữ kiện trái chiều, hỏi mở và ghi giải thích cạnh tranh trước khi chọn sửa |
| Test không có người nhưng báo “người chơi thích” | Dữ liệu dựng bị đổi nhãn thành quan sát, tạo kết luận không có nguồn kiểm chứng | Tách synthetic technical, runtime và human evidence trong phiếu; human chưa có thì NOT COLLECTED |

## 13. Bài thực hành

Giải từng đề bằng dữ kiện riêng, không cộng dồn sửa đổi. Nộp bảng dữ kiện → kết luận được phép → điều chưa biết → bước tiếp theo, rồi mới mở đáp án.

### Bài 1 — Mẫu số không được biến mất

Dữ liệu dựng có 6 Start: 3 Completed độc lập, 1 Completed dùng H, 1 USER_STOP và 1 Invalid/SOURCE_CHANGED. Hãy ghi báo cáo ngắn không che bất kỳ lượt nào và chỉ rõ vì sao “4/4 hoàn thành” gây hiểu sai. Không suy tỷ lệ cho dân số ngoài bộ dựng.

### Bài 2 — Đọc log không đọc được ý nghĩ

Một row Read/B/CONTENT_SHOWN xuất hiện đầu tiên. Observer ghi FirstBranchObserved=NotObserved. Sau lượt chưa có trả lời. Nêu hai kết luận có thể nói chắc và ba điều không được suy. Đề xuất câu hỏi sau lượt không nhắc đáp án A/C.

### Bài 3 — Chọn phép kiểm phân biệt

R02 được thử sau R01 với cùng người, đồng thời tăng font 20% và đổi walk speed. Bạn được đề nghị viết “wording mới giảm thời gian”. Hãy chỉ ra biến lẫn, thiết kế một vòng nhỏ hơn và ghi câu kết luận phù hợp với dữ liệu hiện có.

### Bài 4 — Bảo vệ action khi đầy buffer

Events.Count=127, ProgressIndex=1, LastReadId=C, LastReadProgress=1, Pawn trong C. G được gọi hợp lệ. Hãy lần theo reserve/mutation/terminal: index nào được giữ, outcome/reason nào, tối đa bao nhiêu row? Nếu graph tăng index rồi mới kiểm, phải sửa thứ tự nào?

### Bài 5 — Ra quyết định mà không bịa kết quả

Bạn chỉ có 20 ca kỹ thuật đã có bằng chứng, chưa có người tham gia. Một teammate muốn đổi Outcome phiếu thành “R02 rõ hơn”. Viết phiếu SIGN_D01 tối thiểu gồm bằng chứng hiện có, điều chưa biết, một thay đổi giữ được, kế hoạch kiểm tiếp và trạng thái quyết định. Nộp thêm bảng ba hàng: graph/luật, cách hiểu wording, quyền dùng dữ liệu; mỗi hàng ghi kết luận hiện được phép, bằng chứng còn thiếu và điều kiện tiếp tục. Không tự tuyển người hoặc mở công cụ thu để hoàn tất bài.

<details>
<summary>Đáp án tham khảo cho bài thực hành</summary>

**Bài 1.** Kê đủ 6: ba độc lập, một có gợi ý, một dừng, một Invalid. Có thể báo 3/5 lượt không Invalid hoặc 3/6 Start nhưng phải nêu mẫu số và mọi loại lượt. “4/4” che dừng/lỗi và nhập hỗ trợ. Bộ dựng không nói hiệu quả thật.

**Bài 2.** Chắc rằng Read ở B được nhận và nội dung được công bố; nhánh đầu chưa được observer thấy. Không suy hiểu nội dung, ý định thay A bằng B hoặc đã thấy biển. Hỏi “Bạn định làm gì đầu tiên, thông tin nào giúp bạn quyết định?”; câu trả lời không thay bằng chứng thiếu.

**Bài 3.** Hiệu ứng học, font và speed đều lẫn. Vòng mới chỉ đổi Text, giữ source/preset/protocol và dùng FirstExposure cho câu hỏi bước đầu. Hiện chỉ nói lượt khác điều kiện cho kết quả khác, chưa quy riêng wording; thiếu nguồn lực thì hoãn.

**Bài 4.** Đầy reserve nên Invalid/EVENT_CAPACITY trước mutation; index vẫn 1, không STEP_ACCEPTED. Thêm Stop nếu còn slot, Count≤128. Chuyển reserve lên trước thay đổi, không xóa lịch sử để lấy chỗ.

**Bài 5.** EvidenceRefs chỉ ca kỹ thuật; human evidence=NOT COLLECTED. Chuẩn bị R02 không chứng minh rõ hơn. ExpectedEffect là giả thuyết, RetestPlan ghi FirstExposure/preset/hỗ trợ; Outcome=NOT RUN, Decision=DEFERRED_UNTIL_EVIDENCE. Bảng quyết định tách ba hàng: graph/luật có bằng chứng ở 20 ca nhưng không xác nhận engine/preset khác; cách hiểu wording chưa có bằng chứng, cần vòng tự nguyện đúng protocol rồi mới xét; quyền dùng dữ liệu phải rõ phạm vi/người xem/thời hạn, thiếu thì hoãn chứ không thu trước. Không tự ghi âm, tuyển hoặc giữ dữ liệu ngoài phạm vi được cho phép. Tiêu chí đạt là mỗi kết luận nối với đúng loại nguồn và phần chưa biết, không phải phiếu có một kết quả tích cực.


</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao BeginPlay không là mốc Start phù hợp của câu hỏi này?
2. Completed có HelpCount=0 đã đủ gọi là hoàn tất độc lập chưa?
3. USER_STOP tại giây 40 có phải thời gian hoàn thành 40 giây?
4. Prompt đang ghi A nhưng người chơi đã ra ngoài khi bấm G: dùng dữ kiện nào?
5. Vì sao R02 chỉ đổi Text vẫn không cô lập riêng “mức cụ thể” khỏi độ dài?
6. Khi không nhận được final report vì world đóng, nên làm gì với hồ sơ?
7. Kỹ thuật PASS có thay được quan sát cách hiểu hoặc kiểm tiếp cận không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. BeginPlay gồm thời gian setup/thông tin trước nhiệm vụ; mốc cần là Start được nhận sau khi người tham gia sẵn sàng.
2. Chưa. Có thể đã được hỗ trợ bên ngoài; cần kết hợp phiếu observer, giữ Unknown nếu không biết.
3. Không. Đó là thời điểm dừng, outcome khác Completed và không được đưa vào nhóm thời gian hoàn thành.
4. ResolveZone mới ở action là nguồn sự thật, không dùng snapshot prompt trễ; ngoài vùng thì không commit.
5. Đổi câu đồng thời đổi số chữ và nội dung truyền đạt. Kết luận áp dụng phương án wording trong điều kiện thử, không chứng minh cơ chế đơn lẻ.
6. Ghi Interrupted/missing final và giới hạn RAM; không tái tạo report hoặc thời gian từ trí nhớ rồi gọi là log.
7. Không. Các lớp bằng chứng trả lời câu hỏi khác nhau; hỗ trợ tiếp cận cần kế hoạch và điều kiện phù hợp riêng.

</details>

## 15. Checklist nghiệm thu / rà soát

- [ ] Câu hỏi và giả thuyết được viết trước khi xem kết quả.
- [ ] R01/R02 chỉ khác Text trong source đã khóa; manifest ghi preset/mode.
- [ ] PlayerStart, camera, Character và registry bốn vùng đã audit.
- [ ] Ready không mở lượt hoặc ghi dữ liệu trước Start.
- [ ] E/G tính vùng mới và luật đọc/commit không đi tắt qua HUD.
- [ ] Reserve diễn ra trước mutation; count/seq và terminal được kiểm.
- [ ] Summary phân biệt Duration hợp lệ, outcome, gợi ý và thiếu report.
- [ ] Bộ T01–T20 có Observed riêng; phần chưa chạy vẫn NOT RUN.
- [ ] Dữ liệu dựng không được nhập vào bảng kết quả với người.
- [ ] Kế hoạch giải thích tự nguyện, điểm dừng và dữ liệu tối thiểu rõ ràng.
- [ ] Không bật dịch vụ analytics, ghi âm/video hoặc lưu danh tính trong artifact.
- [ ] Ghi chú tách hành động quan sát, lời trả lời và diễn giải.
- [ ] Mọi Start được kê khai; hỗ trợ/dừng/lỗi không bị loại âm thầm.
- [ ] Sửa một biến, kiểm hồi quy và ghi điều còn chưa biết trước vòng tiếp.
- [ ] Nối từng cổng bàn giao với evidence refs đúng revision; phần thiếu không được bù bằng ảnh hoặc số dựng.
- [ ] Phiếu quyết định tách chất lượng graph/luật, cách hiểu wording và quyền dùng dữ liệu trước khi chấp nhận vòng sau.
- [ ] Không tuyên bố chất lượng trải nghiệm hoặc tiếp cận đã được chứng minh khi chưa có bằng chứng.

## 16. Tài liệu tham khảo

- [In-Editor Testing, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/ineditor-testing-play-and-simulate-in-unreal-engine?application_version=5.6): phân biệt PIE/SIE, chế độ cửa sổ và vị trí bắt đầu khi tái hiện.
- [Project Setup and Level Blockout, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/designer-01-project-setup-and-level-blockout-in-unreal-engine?application_version=5.6): tham khảo dựng blockout, tỷ lệ và vòng lặp kiểm không gian.
- [Accessibility, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/designing-ui-for-accessibility-in-unreal-engine?application_version=5.6): điểm vào công cụ hỗ trợ UI, không phải chứng nhận tự động cho fixture.
- [Widget Blueprints, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/widget-blueprints-in-umg-for-unreal-engine?application_version=5.6): Designer/Graph và thành phần dựng HUD.
- [GetRealTimeSeconds, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/GetRealTimeSeconds?application_version=5.5): đối chiếu ý nghĩa đồng hồ dùng cho thời gian trôi của lượt.
- [AddToViewport, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/UMG/Blueprint/UUserWidget/AddToViewport?application_version=5.5): tra thao tác đưa widget vào viewport và thứ tự lớp.

Nguồn được đối chiếu theo version trong link; engine thực chưa biết. Fixture, protocol và số liệu dựng là thiết kế của bài, không là kết quả Epic/người tham gia. Ghi sai khác khi đổi engine, không đổi nhãn bằng chứng.
