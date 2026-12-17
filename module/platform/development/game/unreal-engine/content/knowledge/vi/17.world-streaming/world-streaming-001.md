# Lựa chọn tổ chức màn bằng level streaming hoặc World Partition

> **Trọng tâm:** Một bảo tàng có nhiều phòng không tự động cần World Partition; một bản đồ chia thành nhiều tệp cũng chưa có chính sách tải đúng. Hãy xác định đơn vị nội dung, lý do nội dung phải hiện diện, nơi giữ trạng thái và bằng chứng sẵn sàng trước khi chọn cách tổ chức.
>
> **Nguyên tắc cốt lõi:** Tách cấu trúc biên soạn, ý định tải, trạng thái engine và quyền sử dụng nội dung. “Đã gọi load”, “level đã loaded”, “level đã visible” và “triển lãm sẵn sàng” là bốn câu khác nhau.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt persistent level, sublevel và đơn vị streaming với thư mục quản lý asset.
- Chọn giải pháp từ yêu cầu trải nghiệm và vòng đời nội dung, không từ kích thước tệp hoặc tên công nghệ.
- Giải thích khi nào level streaming có điều khiển tường minh phù hợp, khi nào cần thử World Partition theo không gian.
- Dựng một phòng điều khiển bảo tàng ảo với hai triển lãm có thể nạp/gỡ, giữ sàn và giao diện luôn hiện diện.
- Thiết kế trình điều phối hữu hạn, không phát lệnh lặp trên Tick và không nhận yêu cầu mới khi lượt trước chưa khép lại.
- Đọc riêng kết quả node, trạng thái level, bằng chứng khởi tạo triển lãm và số liệu tài nguyên.
- Bàn giao quyết định có điều kiện cùng ca nghiệm thu, phương án thay thế và những điều chưa được đo.

Bài thuộc chương **Thế giới và streaming** của module Unreal Engine với Blueprint và C++. Artifact dùng Blueprint để tập trung vào quyết định tổ chức. Chưa compile, chạy Unreal, đo tài nguyên hoặc đóng gói. Tất cả ô thực nghiệm bắt đầu **NOT RUN**. Đây là bảo tàng ảo trang trí; không triển khai địa hình chiến thuật, tình huống đối kháng hay thiết bị ngoài đời.

## 1. Quyết định từ trải nghiệm, không từ nhãn “thế giới lớn”

Bảo tàng của bài có một sảnh chung nhìn vào hai khoang. Người dùng chọn Gốm hoặc Vườn tượng; chỉ một bộ hiện vật hoạt động, được phép có khoảng chờ. Sàn, ánh sáng, camera và bảng điều khiển không được biến mất. Đơn vị cần quản lý là một bộ triển lãm có tên, không phải mọi thứ trong một bán kính.

Nếu yêu cầu đổi thành công viên liên tục, người dùng đi nhiều hướng qua các cụm cảnh quan, chính sách theo không gian cần được thử riêng. Không lấy sơ đồ hai phòng rồi đổi tên thành World Partition để coi đã giải quyết yêu cầu mới.

Viết ba câu hỏi trước khi chọn: vì sao nội dung cần hiện diện; dữ liệu nào phải sống lâu hơn actor; ai được kết luận đã sẵn sàng? Artifact không có network, chuyển map Open Level, nhiều instance cùng sublevel hoặc tối ưu đã chứng minh cho mọi nền tảng.

## 2. Bốn lớp thường bị nhập làm một

### 2.1. Tệp biên soạn và nhóm làm việc

Folder giúp tìm asset; map chứa instance và dữ liệu level; runtime residency là câu hỏi khác. Chia việc theo phòng không bắt buộc phải chia chính sách tải theo phòng.

One File Per Actor giảm chồng lấn chỉnh sửa bằng tệp instance bên ngoài trong Editor; nó không tự chứng minh lợi ích bộ nhớ runtime. Xem [One File Per Actor, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/one-file-per-actor-in-unreal-engine?application_version=5.6). Không sắp xếp external actor bằng cách đổi tên/xóa tệp thủ công.

### 2.2. Đơn vị và quyền điều khiển

Trong fixture, persistent giữ điều phối, sublevel kiểu Blueprint nhận yêu cầu có tên. Always Loaded không phù hợp với yêu cầu gỡ động. Không gán streaming volume hoặc writer thứ hai; UI disable chưa thay guard ở Manager.

### 2.3. Ý định, quan sát và quyền dùng

Load request không phải trạng thái đọc lại. Loaded, visible và pending phải có timestamp; hidden không đồng nghĩa mọi tài nguyên đã được giải phóng. Một getter đúng không bảo đảm frame sau.

Witness có ID/revision/BeginPlaySeen là cổng ứng dụng **hẹp**. Nó không kiểm texture residency, shader, collision từng hiện vật hay khả năng đọc chữ. Không đặt tên EverythingReady cho ba field đó. Các khái niệm engine đối chiếu [Level Streaming Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-streaming-overview-in-unreal-engine?application_version=5.6).

## 3. So sánh hai cách tổ chức bằng hợp đồng

World Partition tổ chức world thành các cell và dùng streaming source để chi phối tải theo không gian. Các thuộc tính actor và lớp dữ liệu có thể ảnh hưởng kết quả. Một map có World Partition nhưng Enable Streaming tắt chưa chứng minh đang thử tải theo khoảng cách. Xem [World Partition, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/world-partition-in-unreal-engine?application_version=5.6).

Bảng dưới là **khung quyết định của bài**, không phải bảng xếp hạng tốc độ do Epic công bố:

| Câu hỏi thiết kế | Level streaming tường minh | World Partition cần khảo sát |
|---|---|---|
| Đơn vị cần suy luận | Bộ nội dung có tên do ứng dụng chọn | Nội dung trong không gian với chính sách nguồn/cell |
| Dạng trải nghiệm đang nhắm tới | Sảnh chung và một triển lãm đang chọn | Công viên liên tục nhiều hướng |
| Trạng thái sản phẩm | Manager ngoài các bộ bị gỡ | Nơi cư trú và spatial loading cần được khai báo |
| Ranh giới cần kiểm | Map nào chứa actor, ai ra yêu cầu | Actor/cell/source và các phụ thuộc thực tế |
| Rủi ro điển hình trong bài | Hai writer, callback muộn, actor chung đặt nhầm level | Tham chiếu kéo nội dung, actor chung bị stream, nguồn sai |
| Bằng chứng tối thiểu | Ma trận loaded/visible + witness + vòng đời | Vết nguồn/cell + runtime trên tuyến và điểm chuyển |
| Kết luận về tài nguyên | Chưa có cho tới khi đo | Cũng chưa có cho tới khi đo |
| Chi phí đổi phương án | Đổi hợp đồng quản lý và kiểm lại | Không chỉ đổi tùy chọn trong UI |

**Chọn chính cho artifact:** level streaming tường minh, vì ba trạng thái None/Gốm/Vườn tượng là ba lựa chọn sản phẩm hữu hạn; người dùng chấp nhận chờ trong sảnh; nội dung chung có biên rõ. Đây là giả thuyết thiết kế phù hợp để kiểm, không phải tuyên bố rằng World Partition không làm được bảo tàng.

**Giữ phương án thay thế:** một bản thử World Partition riêng nếu yêu cầu trở thành khám phá công viên liên tục. Không biến đổi source của artifact trong cùng phiên rồi so ảnh trước/sau. Dữ kiện map, ranh giới trách nhiệm và tiêu chí nghiệm thu phải được chốt lại.

## 4. Sản phẩm mẫu: Museum Exhibit Residency Lab

### 4.1. Danh mục asset

Dùng các tên dưới đây như dữ kiện thống nhất. Tất cả map lưu dưới `/Game/MuseumResidency/Maps`. Nếu project đã có tên trùng ở đường dẫn khác, đổi bộ tên của fixture trước khi dựng rồi ghi revision; không để Get Streaming Level tìm mơ hồ.

| Asset | Vai trò |
|---|---|
| L_Museum_P | Persistent map không dùng World Partition cho fixture chính |
| L_Exhibit_Pottery | Sublevel triển lãm Gốm, streaming method Blueprint |
| L_Exhibit_Garden | Sublevel Vườn tượng, streaming method Blueprint |
| BP_ResidencyView | Pawn chỉ có camera, không di chuyển |
| BP_ResidencyPC | PlayerController tạo/đóng bảng điều khiển |
| BP_ResidencyDesk | Actor persistent giữ state machine và report |
| BP_ExhibitWitness | Actor trong mỗi sublevel, cung cấp ID/revision/BeginPlaySeen |
| WBP_ResidencyDesk | Widget hiển thị snapshot và gửi ý định |
| GM_ResidencyLab | GameMode đặt PC/Pawn đúng class |

Không có actor Manager nào trong sublevel. Không đặt PlayerStart, ánh sáng chung, camera hoặc UI vào triển lãm. Không dùng Actor reference từ persistent map trỏ tới witness trong sublevel. Persistent giữ **Name** của level và class witness, không giữ instance hiện vật.

### 4.2. Không gian có thể dựng lại

Đơn vị cm. Mọi kích thước là kích thước đầy đủ, không phải half extent. Các cube primitive có kích thước nguồn 100 cm thì scale bằng kích thước mong muốn chia 100; kiểm lại kích thước thực trước khi ghi đã audit.

| Thành phần | Tâm world | Kích thước đầy đủ | Nơi cư trú |
|---|---|---|---|
| Sàn chung | (900,0,-10) | (2600,2200,20) | P |
| Phông sau | (1900,0,250) | (20,2200,500) | P |
| Vách trái | (900,-1100,250) | (2600,20,500) | P |
| Vách phải | (900,1100,250) | (2600,20,500) | P |
| Bệ Gốm | (1300,-450,40) | (320,320,80) | Pottery |
| Hình trưng bày Gốm | (1300,-450,150) | (120,120,140) | Pottery |
| Bệ Vườn | (1300,450,40) | (320,320,80) | Garden |
| Hình trưng bày Vườn | (1300,450,170) | (180,180,180) | Garden |
| View camera | (0,0,230), yaw 0 | FOV ngang 75 | P/Pawn |
| Desk | (-100,0,0) | Không collision | P |

Trục +X hướng vào hai khoang. Bệ và hình đều là các khối cách điệu, có nhãn chữ riêng; không cần asset ngoài. Mỗi khoang có một Text Render ghi tên và ID. Gốm dùng chữ “POTTERY • A”, Vườn dùng “GARDEN • B”; khác hình dạng và chữ chứ không chỉ khác màu.

Sàn và camera ở persistent giúp việc gỡ triển lãm không làm mất mặt đỡ hoặc người quan sát. Đây là lựa chọn cô lập vòng đời nội dung, **không phải** một mẫu dẫn người chơi qua khoảng trống đang tải. Hệ thống di chuyển tự do cần cổng tiếp cận và kiểm collision riêng, không có trong artifact này.

Dùng một bộ ánh sáng chung ở P, cấu hình render giữ nguyên giữa các lượt. Không đặt light thứ hai trong sublevel để vô tình biến thay nội dung thành thay exposure/lighting. Không dùng visibility của đèn làm witness. Tắt collision của hiện vật và Text Render trong fixture quan sát; sàn không tham gia bài toán di chuyển vì Pawn không di chuyển.

### 4.3. Registry và revision

Registry cố định gồm hai hàng. `SlotIndex` là chỉ số dữ liệu 0/1, không suy từ thứ tự Get All Actors.

| SlotIndex | Choice | LevelName | WitnessId | Revision |
|---|---|---|---|---|
| 0 | Pottery | L_Exhibit_Pottery | Pottery_A | MER-R01 |
| 1 | Garden | L_Exhibit_Garden | Garden_B | MER-R01 |

Choice `None` không có level. Một lựa chọn không nhận từ chuỗi người dùng nhập. Tạo Enum `E_ExhibitChoice` với None/Pottery/Garden và Enum `E_ResidencyStage` với Booting, Idle, Unloading, Loading, Fault, Closed. Số lượt dùng Integer64 nếu bản engine hỗ trợ trong graph đã chọn; nếu dùng Integer thì chặn trước giới hạn, không quay vòng serial.

Lưu `bSourceAudited` editable, mặc định false; nó chỉ ghi rằng người dựng đã hoàn thành phiếu nguồn ngoài runtime. Để true không tự làm phiếu audit đúng. Manager vẫn kiểm refs, loaded/visible, witness và quan hệ PC/Pawn ở mỗi cổng.

### 4.4. Kết quả cần bàn giao

Một bộ hoàn chỉnh gồm ba map, năm Blueprint chính, Widget, GameMode và report của từng ca. Bàn giao cả bảng map-membership, các pin node load/unload, graph state machine, phiên bản engine và giới hạn chưa kiểm. Không chỉ gửi ảnh một căn phòng đang có bệ.

Dòng UI phải có ít nhất: Stage, RequestedChoice, LastConfirmedChoice, OpSerial, LastObservationTime, ba field actual cho mỗi slot, AckA/AckB, Reason và một câu giới hạn: “Trạng thái engine theo lần quan sát; không phải số đo bộ nhớ”.

`LastConfirmedChoice` chỉ thay khi op thành công. Trong khi đang chuyển, giữ giá trị cũ nhưng gắn nhãn “xác nhận trước”, không hiển thị nó như nội dung hiện tại đã sẵn sàng. Khi lỗi, hiển thị Fault và yêu cầu kết thúc phiên; không có nút Retry làm người xem tưởng có hủy/cứu thao tác engine tự động.

### 4.5. Quyết định thiết kế

- P giữ owner/sàn/camera để unload không mang nguồn report đi; phần chung vẫn có chi phí.
- Gỡ trước nạp sau giúp suy luận một triển lãm nhưng có khoảng trống có chủ ý.
- Một op không queue giữ ý định rõ, đổi lại request Busy bị từ chối.
- Ack cộng trạng thái đọc lại tránh tin một dây Completed; phải quản lý hai cổng.
- Proof đọc tươi tránh cache actor bị gỡ, nhưng truy vấn này chỉ dành cho fixture nhỏ.

### 4.6. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 5–11 triển khai cùng một Museum Exhibit Residency Lab: nguồn đã audit → bind owner → Boot None → nhận một lựa chọn → gỡ/nạp có ack → đọc trạng thái và proof → đóng report. Đầu vào bàn giao là ba map đúng membership, registry MER-R01 và một lựa chọn Enum; đầu ra là bộ asset/graph hoàn chỉnh cùng hồ sơ từng ca, không chỉ một dây load nối tới ảnh triển lãm.

| Cổng bàn giao | Bằng chứng phải nối được với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | World Settings, membership, streaming method, registry và phiếu MER-R01 cùng revision | Sửa nguồn trước world mới; không dùng bSourceAudited=true thay toàn bộ phiếu kiểm |
| Bind và Boot | Một cặp PC–Pawn đúng hai chiều; hai unload ack, hai slot Off tại hai thời điểm tăng | Giữ SetupError hoặc Fault có tên; chưa mở quyền Select hoặc báo None đã xác nhận |
| Nhận ý định | Caller, Stage, fresh check, RequestedChoice và OpSerial cùng request | BUSY/ALREADY_CONFIRMED không tạo operation mới; drift không được sửa ngầm bằng lựa chọn tiếp |
| Chuyển nội dung | Send/Completed đúng đường latent, row L/V/P và proof của đúng serial | Không dùng ack bù row/proof; giữ snapshot cuối và lý do chờ/lỗi |
| Công bố | Một SUMMARY, thời điểm xác nhận và LastConfirmedChoice tách khỏi actual mới nhất | Ảnh hiện vật hoặc UI không thay report; giữ nhãn xác nhận trước khi đang chuyển hoặc lỗi |
| Đóng và chuyển giao | Timer/view do đúng owner dọn, callback muộn không đổi terminal; môi trường và Unknowns rõ | Chưa quan sát cleanup thì ghi chưa xác nhận; không nói latent request đã hủy hoặc tài nguyên đã giải phóng hết |

Năm quyết định ở mục 4.5 cần dấu vết tương ứng: P giữ nguồn báo cáo được kiểm qua R16–R18; gỡ trước nạp sau bằng thứ tự ack/row; không queue bằng R07; cổng ack cộng trạng thái bằng R01–R05; proof tươi bằng R11–R13. Những dấu vết ấy bảo vệ lý do chọn kiến trúc của fixture, không tự thành phép so hiệu năng với World Partition.

**Ngoại lệ điển hình:** load Garden đã Completed và row engine là On, nhưng witness mang Revision cũ. ReadFreshProof phải đi Invalid và Fault, không được sửa Revision tại chỗ hoặc giữ ảnh Garden rồi báo Confirmed. Bàn giao row/proof/lý do cùng serial; engine có thể vẫn giữ nội dung trong world lỗi. Kế hoạch thử tiếp bắt đầu bằng sửa nguồn và world mới, còn bản thử World Partition vẫn là một đề cương riêng chưa thực hiện.

## 5. Chuẩn bị map trước khi viết graph

Tạo P không dùng World Partition, xác minh World Settings thay vì suy từ template. Thêm hai map nội dung bằng Levels window/Add Existing và đặt Blueprint streaming method. Initial loaded/visible tắt; Boot vẫn unload và kiểm lại.

Audit theo MER-R01: P giữ sàn/phông/vách/light/PlayerStart/Desk; mỗi sublevel giữ bệ/hình/chữ và đúng witness của mình. Kiểm Current Level trước đặt actor. Hai sublevel không Always Loaded, không streaming volume, không script tự tải, không tham chiếu chéo instance. Không Level Instance hoặc transform level khác identity. GameMode đúng; không Pawn/Desk trùng; lưu toàn bộ nguồn rồi ghi audit engine/date/revision.

Xem [Blueprint level loading tutorial](https://dev.epicgames.com/documentation/en-us/unreal-engine/loading-and-unloading-levels-using-blueprints-in-unreal-engine). Artifact không sao chép overlap của tutorial: input sảnh và chính sách không block là lựa chọn riêng. Sai membership không sửa bằng tăng timeout; tên menu/pin phải đối chiếu engine thực.

### 5.1. Luồng ra quyết định và nghiệm thu

```mermaid
flowchart TD
  A[Yêu cầu trải nghiệm] --> B{Đơn vị tải có tên?}
  B -->|Có| C[Thử explicit sublevels]
  B -->|Theo không gian| D[Đề cương World Partition riêng]
  C --> E[Audit membership và owner]
  E --> F[Boot gỡ cả hai]
  F --> G[Đọc ack và Off]
  G --> H[Idle nhận lựa chọn]
  H --> I[Gỡ một lượt hữu hạn]
  I --> J{Chọn None?}
  J -->|Có| K[Xác nhận None]
  J -->|Không| L[Nạp đúng một triển lãm]
  L --> M[Đọc ack trạng thái và proof]
  M --> N{Đủ cổng ổn định?}
  N -->|Có| O[Xác nhận và ghi report]
  N -->|Chưa quá hạn| M
  N -->|Lỗi hoặc quá hạn| P[Fault không claim hủy]
  K --> H
  O --> H
  D --> Q[Chốt nguồn và ca đo mới]
```

## 6. Dữ liệu, lời gọi engine và bất biến của Manager

### 6.1. Struct không trộn ý định với quan sát

Tạo `S_SlotObservation`:

```text
SlotIndex: Integer
bReferenceValid: Boolean
bLoaded: Boolean
bVisible: Boolean
bPending: Boolean
ObservedAt: Real
ProofCount: Integer
ProofId: Name
ProofRevision: Name
bProofBeginPlaySeen: Boolean
ProofStatus: E_ProofStatus {NotChecked, Waiting, Match, Invalid}
```

`NotChecked` không phải false. Khi level chưa visible hoặc engine còn pending, không đi tìm witness để đoán. Khi cần kiểm và chưa thấy witness, `Waiting` cho phép chờ đến deadline; thấy trùng ID, sai revision hoặc actor không thuộc hợp đồng thì `Invalid` và Fault ngay. Thiếu witness đến hết hạn sẽ là timeout có Reason riêng, không tự sinh witness thay.

Tạo `S_ResidencyReport`:

```text
OpSerial: Integer64
Kind: E_OpKind {Boot, Select}
RequestedChoice: E_ExhibitChoice
PreviousConfirmedChoice: E_ExhibitChoice
StartedAt: Real
FinishedAt: Real
Outcome: E_Outcome {Pending, Confirmed, Failed, ClosedBeforeFinish}
Reason: Name
SampleCount: Integer
LastA, LastB: S_SlotObservation
bUnloadACompleted: Boolean
bUnloadBCompleted: Boolean
bLoadCompleted: Boolean
EngineVersionText, MapRevision: String
RuntimeEvidence: String
```

`RuntimeEvidence` trong hồ sơ chưa chạy là NOT RUN. Khi triển khai, log phải do node thực phát ra; không chép các giá trị dự kiến của tài liệu vào report rồi gọi là observed. Tách `LastRequestResult` dùng cho REJECT khỏi `LastTerminalReport` để một cú bấm Busy không ghi đè báo cáo đã xác nhận.

Các biến của BP_ResidencyDesk:

| Biến | Kiểu / giá trị đầu |
|---|---|
| BoundPC, BoundPawn | BP_ResidencyPC / BP_ResidencyView reference, None |
| StreamingA, StreamingB | Level Streaming reference, None |
| Stage | E_ResidencyStage, Booting |
| RequestedChoice, LastConfirmedChoice | E_ExhibitChoice, None |
| OpSerial | Integer64, 0 |
| bOperationOpen | Boolean, false |
| bAwaitUA, bAwaitUB, bAwaitLoad | Boolean, false |
| StableCount | Integer, 0 |
| StartedAt, StageStartedAt, LastSampleAt | Real, 0 |
| PollInterval | Real, 0.10 giây |
| MaxGap | Real, 0.75 giây |
| OpTimeout | Real, 20.0 giây |
| MaxSamples | Integer, 256 |
| PollHandle, BindHandle | TimerHandle |
| Observations | Array của cặp slot row, ban đầu rỗng |
| CurrentReport, LastTerminalReport | S_ResidencyReport |
| bSourceAudited | Boolean, false |
| bClosed, bPublishing | Boolean, false |

Các ngưỡng 0.10/0.75/20/256 là **chính sách fixture**, không phải thời gian tải engine được đảm bảo. `OpTimeout` giới hạn thời gian chờ của bài; vượt nó không tự chứng minh I/O hỏng. `MaxGap` bảo vệ chất lượng quan sát; không dùng timestamp lý tưởng thay giờ thật callback timer.

### 6.2. Ánh xạ node và bằng chứng

Dùng `Get Streaming Level` theo hai Name của registry. Đọc trạng thái qua `Is Level Loaded`, `Is Level Visible` và `Is Streaming State Pending`. Ba node được liệt kê trong [ULevelStreaming, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/ULevelStreaming?application_version=5.5). Chúng trả lời ba câu ở thời điểm gọi, không trả thông tin bộ nhớ GPU hay kết quả kiểm actor ứng dụng.

Khi gửi load, dùng **Load Stream Level (by Name)**, `Make Visible After Load=true` và `Should Block on Load=false`. Tham khảo [UGameplayStatics::LoadStreamLevel, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/LoadStreamLevel?application_version=5.5). Việc gọi lại khi chưa hoàn thành không tạo cơ chế queue của sản phẩm. Bài tránh phụ thuộc vào hành vi gọi lặp bằng cách chỉ gửi một lần cho mỗi giai đoạn.

Unload đối chiếu [UnloadStreamLevel, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/UnloadStreamLevel?application_version=5.5); Name đúng registry, `Should Block on Unload=false` nếu node phiên bản hiện tại có pin đó. `Completed` không phải một bool thành công hoặc một mã lỗi. Nó đi tới cổng ghi nhận riêng rồi bộ lấy mẫu vẫn phải đối chiếu trạng thái.

Không đặt node latent trong Blueprint Function. Bốn đường gửi bên dưới là **Custom Event trong Event Graph**. Hàm thường dùng để kiểm dữ liệu, chụp row, tạo snapshot và điều khiển state; không có Delay trong transaction nhận ý định.

### 6.3. Bất biến

1. Chỉ Desk được phát lệnh load/unload cho hai level; mọi writer khác làm fixture không hợp lệ.
2. `bOperationOpen` true chỉ trong Booting/Unloading/Loading.
3. Chỉ nhận Select khi Stage=Idle và không có op mở.
4. Hai Completed của unload phải được nhận trước khi gửi load; Completed load phải được nhận trước khi Confirm.
5. Không phát lần hai cùng node latent khi lần đầu chưa Completed.
6. Timeout/Fault không hủy việc engine đang làm; phiên không nhận Retry.
7. Report chỉ có một terminal; callback sau Fault/Closed không thể biến nó thành Confirmed.
8. UI nhận snapshot dữ liệu, không trực tiếp lấy StreamingA/B hoặc witness.
9. Witness references chỉ là biến local của hàm kiểm; không lưu vào biến actor Manager hoặc Widget.
10. `LastConfirmedChoice` không thay trước cổng hoàn tất.

Điều (4) còn phục vụ vòng đời latent. Nếu chỉ đợi getter rồi nhận request mới, một đường Completed của lượt cũ có thể chưa được tiêu thụ. Bài chờ **cả dây hoàn tất và trạng thái quan sát**, rồi mới mở lượt sau. Không biến hai callback chưa tới thành “chắc engine xong rồi”.

## 7. Dựng Witness và nguồn input luôn tồn tại

### 7.1. BP_ExhibitWitness

Actor không Tick, không collision, không tự giữ PC/Desk. Biến Instance Editable `WitnessId: Name` và `Revision: Name`. Biến `bBeginPlaySeen=false` không editable.

Event BeginPlay chỉ set `bBeginPlaySeen=true`. Function `ReadProof` trả struct gồm ba giá trị đó. Không query Manager, không gọi load và không đăng ký bản thân vào một mảng persistent. Cấu trúc đơn giản cho phép gỡ sublevel mà không cần API unregister tới hệ bên ngoài.

Đặt một witness trong mỗi sublevel; default ID của class nên None, không Pottery_A. Người dựng phải gán tại từng instance. Function trả dữ liệu chứ không tự viết “Ready”; Manager quyết định từ tổ hợp states và proof. Witness BeginPlay là bằng chứng vòng đời hẹp, không thay kiểm mọi actor trong level.

Nếu người nhận bổ sung hệ mới cần giữ trạng thái khi unload, không lưu điều đó trong witness rồi hy vọng actor sống mãi. Hãy mô tả dữ liệu bền theo ID ở persistent service; khi actor trở lại phải nhận dữ liệu và đọc lại. Đây là yêu cầu thiết kế tiếp theo, không được thêm ngầm vào cổng của fixture hiện tại.

### 7.2. BP_ResidencyView và GameMode

Tạo Pawn với SceneRoot và Camera. Camera relative transform (0,0,0), actor transform theo bảng 4.2. Auto Possess Player trên actor đặt tay không dùng; để GameMode spawn đúng Pawn tại PlayerStart. PlayerStart đặt ở (0,0,230), yaw 0. Không thêm CharacterMovement hoặc input trục. PC giữ góc nhìn vào Pawn này; không có camera cut do sublevel.

GM_ResidencyLab đặt Default Pawn Class=BP_ResidencyView và Player Controller Class=BP_ResidencyPC. P có GameMode override đúng. Khi Play, cần xác minh chỉ một Pawn và một PC được dùng; tắt mọi Pawn quan sát khác đặt trong map thử. Không dựa vào index actor trong Outliner để bind.

### 7.3. Widget và PlayerController

WBP có ba nút `None`, `Pottery`, `Garden` cùng nút `Close`. Mỗi nút gọi dispatcher `OnChoiceIntent(Choice)` hoặc `OnCloseIntent`; không gọi GameplayStatics load. Bảng có TextBlocks cho snapshot của mục 4.4 và vùng nội dung nói rõ Busy/Fault/Closed.

PC BeginPlay:

1. Cast Get Pawn thành BP_ResidencyView và kiểm Get Controller của Pawn chính là self.
2. Lấy các BP_ResidencyDesk trong world, yêu cầu đúng một; None hoặc nhiều hơn một là SetupError, không chọn phần tử 0.
3. Gọi `BindOwner(self, Pawn)`; chỉ tiếp tục nếu kết quả Accepted.
4. Create Widget với Owning Player=self, kiểm valid, gán `DeskOwner` theo API Widget nếu dùng.
5. Bind hai dispatcher một lần, Add to Viewport, Show Mouse Cursor=true, Set Input Mode UI Only và Set User Focus cho nút đầu.
6. Gọi Desk `AttachView(self, Widget)` để nó gửi snapshot; không để Widget tự đọc thế giới.

Nếu tạo Widget thất bại sau Bind, gọi Desk CloseFromOwner với reason UI_CREATION_FAILED; không để một Manager tiếp tục đổi scene khi người dùng không nhìn được trạng thái. Nút Close đi qua PC, PC gọi Desk trước rồi mới Remove from Parent/unbind. `Is Valid` phải đặt trước mọi lời gọi trên ref, không sau.

PC EndPlay đóng Desk nếu còn đúng owner, unbind dispatcher của Widget mình tạo, remove Widget mình sở hữu rồi clear references. Nếu PC đang chết thì không cố set focus về nó. Không xóa Widget không do PC này tạo.

## 8. Khởi tạo: từ nguồn map tới trạng thái None được xác nhận

### 8.1. BeginPlay và BindOwner không được đua nhau

Desk BeginPlay đặt bClosed=false, Stage=Booting, tắt PollHandle nếu đang valid rồi khởi tạo bind watchdog hữu hạn. BindOwner có thể được gọi trước hoặc sau BeginPlay tùy thứ tự actor; vì vậy tạo function `EnsureLocalInitialized` idempotent: nếu chưa initialized thì chỉ reset dữ liệu local chưa chạy, đặt flag; không gửi load/unload. Cả BeginPlay và BindOwner gọi hàm này.

`BindOwner` từ chối PC/Pawn invalid, hai chiều ownership không khớp hoặc Desk đã bind khác owner. Gọi lặp cùng cặp trả ALREADY_BOUND, không chạy Boot lần hai. Khi đã có BeginPlaySeen của Desk và owner đúng, gọi `TryStartBoot` đúng một lần bằng cờ `bBootStarted`.

Watchdog bind dùng timer 0.10 giây; sau 5 giây game time chưa có đủ cặp hợp lệ thì SetupFault BIND_TIMEOUT và dọn handle. Nếu bind hoàn tất, clear handle. 5 giây là giới hạn chờ fixture; không tuyên bố tất cả project nên bind trong khoảng ấy.

### 8.2. ValidateSourceRuntime

Trước gửi request đầu tiên:

- bSourceAudited phải true và Revision/EngineVersionText không rỗng.
- BoundPC/BoundPawn còn valid và hai chiều ownership khớp.
- View target của PC đúng Pawn quan sát; nếu không, reject setup chứ không sửa camera hộ.
- Get Streaming Level hai lần cho hai Name; cả hai valid và khác nhau.
- Không có operation mở, bBootStarted chưa được dùng.
- PollInterval, MaxGap, OpTimeout, MaxSamples đúng bảng fixture và hữu hạn.

Runtime không xác nhận được mọi dòng audit như vị trí tất cả mesh hoặc sự vắng mặt của script ngoài. Đừng đặt tên `ValidateSourceRuntime` thành “kiểm toàn project”. Nó chỉ kiểm các guard đã liệt kê, bổ sung cho hồ sơ nguồn.

Nếu Get Streaming Level trả None, in đúng Name/map/revision trong SetupError. Không Load Stream Level bằng chuỗi gần giống và không tự tạo streaming object. Sai tên là lỗi cấu hình cần sửa trước world mới.

### 8.3. Mở Boot operation

`TryStartBoot` sau preflight:

```text
bBootStarted = true
OpSerial = OpSerial + 1
RequestedChoice = None
PreviousConfirmedChoice = LastConfirmedChoice
CurrentReport = report mới, Kind=Boot, Outcome=Pending
Stage = Booting
bOperationOpen = true
bAwaitUA = true; bAwaitUB = true; bAwaitLoad = false
StableCount = 0
StartedAt = Now; StageStartedAt = Now; LastSampleAt = Now
Observations = rỗng
Khởi tạo PollHandle lặp 0.10, callback PollOperation
Gửi Custom Event SendUnloadA một lần
Gửi Custom Event SendUnloadB một lần
PublishSnapshot
```

Set flags và report **trước** hai sự kiện. Một nhánh Completed có thể được gọi sớm khi level vốn đã gỡ; thứ tự đăng ký trước giúp nó không bị hiểu là callback lạ. Hai node unload khác nhau có hai điểm latent riêng trong Event Graph.

Boot cố ý yêu cầu None kể cả cấu hình đầu có load. Nó không xóa asset/map trên đĩa, không đổi metadata, không chuyển persistent world. Chỉ sau hai quan sát phù hợp và các ack mới ghi LastConfirmedChoice=None/Stage=Idle. Khi đó UI viết “None, xác nhận lúc T”, không “bộ nhớ trống”.

## 9. Nhận Select và bốn đường gửi engine

### 9.1. Cổng nhận request

Function `RequestChoice(CallerPC, Choice)` trả mã Accepted/Rejected và Reason. Kiểm theo thứ tự:

1. Nếu Closed hoặc Fault, từ chối CLOSED/FAULT_REQUIRES_NEW_WORLD.
2. CallerPC phải là BoundPC, Pawn/controller/view target vẫn khớp.
3. Choice là một trong ba Enum định nghĩa, không dùng giá trị số không hợp lệ.
4. Stage=Idle và bOperationOpen=false, ngược lại BUSY, không queue.
5. Đọc **mới** trạng thái hai level và proof của lựa chọn đã xác nhận; nếu không còn khớp, chuyển Fault EXTERNAL_STATE_DRIFT, không nhận lựa chọn mới để che drift.
6. Kiểm serial còn tăng được; không wrap.
7. Nếu Choice=LastConfirmedChoice và ảnh đọc mới khớp, trả ALREADY_CONFIRMED với timestamp; không tạo report/op mới.
8. Còn lại mở Select operation và đi Unloading.

Bước 5 không phải giám sát liên tục; nó kiểm trước ý định mới. Nếu trạng thái đã đổi trong khi Idle nhưng chưa có action, màn hình vẫn mang nhãn last observation. Muốn báo drift ngay phải có thiết kế watcher riêng và ngân sách riêng; không giả rằng fixture đã làm.

### 9.2. Mở Select operation

Sao chép PreviousConfirmedChoice và RequestedChoice, tăng serial, làm mới report/array. Đặt `Stage=Unloading`, bOperationOpen=true, hai await unload true, await load false, StableCount=0, các timestamp=Now. Bắt đầu timer Poll như Boot rồi gọi SendUnloadA/B mỗi cái một lần.

Dù từ Pottery sang Garden hay từ None sang Pottery, bài luôn gỡ cả hai trước. Nó tốn bước nhưng cho một đường suy luận thống nhất. Không “tối ưu” bằng cách bỏ unload nào đó nếu chưa viết ma trận mới; bản dạy học ưu tiên hợp đồng dễ kiểm.

Trong thời gian Unloading, RequestedChoice có thể là Garden còn LastConfirmedChoice là Pottery. UI phải hiển thị “Đang chuyển sang Garden; xác nhận trước: Pottery”, không dùng riêng một dòng “Pottery Ready” cạnh cảnh đã bắt đầu gỡ.

### 9.3. Các Custom Event engine

Đặt bốn event và node trong Event Graph. Không dùng một vòng ForEach chứa cùng latent node rồi hy vọng nó phân biệt hai yêu cầu.

```text
SendUnloadA:
  Unload Stream Level
    Level Name = L_Exhibit_Pottery
    Should Block on Unload = false
  Completed -> EngineNodeDone(UA)

SendUnloadB:
  Unload Stream Level
    Level Name = L_Exhibit_Garden
    Should Block on Unload = false
  Completed -> EngineNodeDone(UB)

SendLoadA:
  Load Stream Level (by Name)
    Level Name = L_Exhibit_Pottery
    Make Visible After Load = true
    Should Block on Load = false
  Completed -> EngineNodeDone(LA)

SendLoadB:
  Load Stream Level (by Name)
    Level Name = L_Exhibit_Garden
    Make Visible After Load = true
    Should Block on Load = false
  Completed -> EngineNodeDone(LB)
```

`EngineNodeDone` là function đồng bộ tự tạo. Nếu Closed/Fault hoặc op không mở, bỏ ảnh hưởng trạng thái; có thể giữ một bộ đếm chẩn đoán hữu hạn nhưng không phát terminal thứ hai. Nếu Booting/Unloading, chỉ UA khi bAwaitUA hoặc UB khi bAwaitUB được nhận; set flag tương ứng false. Nhận LA/LB sai giai đoạn thì Fault UNEXPECTED_NODE_COMPLETION.

Trong Loading chỉ nhận LA nếu RequestedChoice=Pottery, hoặc LB nếu Garden, và bAwaitLoad=true. Set bAwaitLoad=false. Mọi callback lặp không được tăng StableCount hoặc công bố success. Khi một event không đúng hợp đồng, lưu reason và Fault thay vì suy một lần gọi trước “chắc không sao”.

Không gọi PollOperation trực tiếp từ Completed. Timer là nơi duy nhất đọc và quyết định chuyển stage, tránh reentrant giai đoạn khi graph gửi lệnh còn đang chạy. Completed chỉ ghi ack. Không dùng DeltaSeconds của một event khác làm thời gian poll.

### 9.4. Không có Cancel/Retry giả

Clear timer không chứng minh latent request đã hủy. Vì vậy Fault khóa request mới; chỉ Close rồi kết thúc Play/tạo world mới để sửa nguồn. Hệ thật cần hủy liên tục phải có reconciliation và request generation riêng. Bài chưa triển khai hợp đồng đó, không thêm nút Cancel chỉ để ngừng quan sát.

## 10. PollOperation: quan sát trước, kết luận sau

### 10.1. Chụp một row có thời điểm

Tạo function `ReadEnginePair(Now)`. Nó kiểm StreamingA/B valid trước dereference, rồi gọi ba getter mỗi object, lưu vào local struct. Dùng cùng Now cho cặp row để biểu diễn một lần lấy mẫu theo game thread; không tuyên bố hai hàm được engine đọc nguyên tử cùng một nanosecond.

Ba node có tài liệu riêng: [IsLevelLoaded](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/ULevelStreaming/IsLevelLoaded?application_version=5.5), [IsLevelVisible](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/ULevelStreaming/IsLevelVisible?application_version=5.5) và [IsStreamingStatePending](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/ULevelStreaming/IsStreamingStatePending?application_version=5.5), đối chiếu UE 5.5. Thời gian đọc dùng `Get Game Time in Seconds` của world hiện tại. Fixture không pause; thời gian này không thay stopwatch I/O hay CPU profiler.

Trong các bảng sau viết trạng thái mỗi slot là `L/V/P`: Loaded / Visible / Pending. `0/0/0` là tổ hợp yêu cầu để công nhận Off của bài; `1/1/0` là phần trạng thái engine cần cho On. Những tổ hợp trung gian không tự là lỗi trong quá trình chuyển. Đặc biệt, không đặt “L=true và V=false” thành lỗi chỉ vì nó chưa phải đích.

### 10.2. Thứ tự xử lý một lần poll

```text
PollOperation:
  nếu Closed/Fault hoặc !bOperationOpen -> clear PollHandle; return
  nếu owner/context mất hiệu lực -> FailOperation(OWNER_LOST); return
  Now = game time hiện tại
  kiểm Now hữu hạn, không lùi và Now-LastSampleAt <= MaxGap
  nếu không -> FailOperation(OBSERVATION_GAP_OR_CLOCK); return
  nếu Now-StartedAt > OpTimeout -> FailOperation(OP_TIMEOUT); return
  nếu Observations.Length >= MaxSamples -> FailOperation(BUFFER_FULL); return
  Pair = ReadEnginePair(Now)
  nếu ref invalid -> FailOperation(STREAMING_REF_LOST); return
  LastSampleAt = Now
  append Pair với OpSerial/Stage/Now/Ack hiện tại

  nếu Booting hoặc Unloading:
    Match = !bAwaitUA && !bAwaitUB && cả hai slot là 0/0/0
    StableCount = Match ? StableCount+1 : 0
    nếu StableCount >= 2:
      nếu RequestedChoice == None -> ConfirmOperation(None)
      nếu Pottery/Garden -> EnterLoading
  nếu Loading:
    MatchEngine = đích 1/1/0 && slot còn lại 0/0/0 && !bAwaitLoad
    nếu !MatchEngine -> StableCount=0; Publish; return
    Proof = ReadFreshProof(RequestedChoice)
    nếu Proof.Invalid -> FailOperation(PROOF_INVALID); return
    StableCount = Proof.Match ? StableCount+1 : 0
    nếu StableCount >= 2 -> ConfirmOperation(RequestedChoice)
  PublishSnapshot nếu operation vẫn mở
```

Khi EnterLoading được gọi, function Poll kết thúc ngay sau đó; không rơi tiếp vào nhánh Loading trong chính sample vừa dùng để hoàn tất Unloading. Dùng Switch on Enum và Return sau mỗi nhánh thay vì hai If nối nhau. StableCount của stage mới bắt đầu bằng 0.

Nếu game time bằng LastSampleAt trong callback bất thường, cho qua kiểm không lùi nhưng không tăng ổn định từ thời điểm trùng: ghi row chẩn đoán hoặc bỏ sample và giữ StableCount. Hai lần ổn định của bài phải ở hai callback timer có Now tăng. Không đếm hai lần gọi hàm trong cùng stack.

### 10.3. EnterLoading và cổng ổn định

EnterLoading chỉ được gọi khi Unloading/Booting đã khớp hai mẫu và RequestedChoice khác None. Nó đặt Stage=Loading, StageStartedAt=Now, StableCount=0, bAwaitLoad=true trước khi gửi đúng một SendLoadA hoặc SendLoadB. StartedAt của toàn op **không reset**; tổng unload+load phải nằm trong OpTimeout. Điều này ngăn hệ chờ 20 giây mỗi chặng mà report vẫn ghi “20 giây tối đa”.

`StageStartedAt` chỉ dùng ghi chẩn đoán mỗi chặng. OpTimeout là ngưỡng kết thúc chờ; không phải mục tiêu UX. Một op Confirmed sau 12 giây có thể đạt hợp đồng kỹ thuật nhưng không đạt trải nghiệm. Cần tiêu chí UX và thiết bị đích trước khi quyết định triển khai thật.

Hai mẫu phù hợp chỉ giảm nguy cơ công bố theo một ảnh thoáng qua. Chúng không chứng minh trạng thái sẽ giữ vĩnh viễn, không thay audit người điều khiển duy nhất và không cho phép bỏ test cold start. Ghi đúng mức khẳng định “đã quan sát phù hợp hai lần trong fixture”.

### 10.4. ReadFreshProof

Chỉ gọi sau MatchEngine. Get All Actors of Class BP_ExhibitWitness vào **array local**; đọc proof của từng actor valid và đang không bị hủy. Không lưu array ra biến Desk/Widget. Sau khi hàm trả, chỉ giữ ID/revision/count/flags là dữ liệu giá trị.

Hợp đồng:

- Không có actor nào: Waiting, có thể chờ tới deadline.
- Có nhiều hơn một: Invalid DUPLICATE_OR_EXTRA_WITNESS; fixture chỉ cho một level On.
- Có đúng một nhưng ID khác RequestedChoice hoặc revision khác MER-R01: Invalid.
- ID/revision đúng nhưng BeginPlaySeen=false: Waiting.
- Đúng một, đủ ba giá trị: Match.

Nếu actor biến mất giữa khi duyệt hoặc trước ReadProof, không dereference rồi mới kiểm; trả Waiting và ghi reason transient. Một count0 ở thời điểm này không tự chỉ ra nguyên nhân load; report giữ engine states cùng ProofStatus để người nhận điều tra.

Function không cần marker từ level Off. Đừng dùng “không tìm thấy actor” một mình để xác nhận gỡ: cổng Off vẫn là row states và ack unload. Ngược lại, khi Match proof, chưa có kết luận rằng mọi mesh hoặc texture đã sẵn sàng cho gameplay; witness là thiết kế nhỏ có chủ ý.

## 11. Hoàn tất, Fault và đóng phiên không để lại lời hứa giả

### 11.1. ConfirmOperation

Chỉ một điểm ghi Confirmed:

- Kiểm bOperationOpen=true và Stage thuộc nhóm đang chạy.
- Đặt bOperationOpen=false trước mọi phát thông báo.
- Clear PollHandle, StableCount giữ lại cho report nhưng không được dùng lượt sau.
- Gán FinishedAt=Now, Outcome=Confirmed, Reason=TARGET_OBSERVED.
- Copy LastA/B và ba ack vào report.
- Gán LastConfirmedChoice bằng lựa chọn được xác nhận, Stage=Idle.
- Copy CurrentReport sang LastTerminalReport rồi in một SUMMARY.
- Công bố snapshot mới; UI bật lại ba nút Choice.

Report không tự có dung lượng RAM, thời gian render hoặc công thức “tiết kiệm bao nhiêu phần trăm”. `FinishedAt-StartedAt` là độ trễ quan sát của workflow trong world đã biết; nó gồm chính sách hai chặng, timer sampling và có thể có nhiều công việc engine. Không gọi nó là thời gian đọc ổ đĩa.

### 11.2. FailOperation

Gọi với reason có tên. Nếu op đã đóng, không phát SUMMARY nữa. Nếu mở, đóng bOperationOpen trước, clear timer, Outcome=Failed và LastTerminalReport giữ snapshot cuối cùng hợp lệ cùng lỗi. Gán Stage=Fault, không thay LastConfirmedChoice để giả nội dung mới đã có.

Fault **không** gửi unload bù hoặc load lại. Hai node engine đã gửi có thể vẫn xong sau đó. Tất cả Completed tới muộn bị guard bỏ quyền sửa Stage/report. UI nói rõ: “Phiên lỗi; engine có thể còn hoàn tất yêu cầu đã gửi. Kết thúc Play, kiểm nguồn rồi thử world mới”.

Nếu lỗi xảy ra trước một op như Bind timeout, ghi SETUP_ERROR riêng, Stage=Fault và không bịa OpSerial=1/Confirmed. Report kỹ thuật phân biệt không gửi request với đã gửi nhưng chưa xác nhận. Hai tình huống cần cách điều tra khác nhau.

### 11.3. Close và EndPlay

`CloseFromOwner` chỉ nhận đúng PC hoặc đường EndPlay nội bộ. Set bClosed=true/Stage=Closed trước khi dọn. Clear BindHandle/PollHandle; nếu op đang mở, ghi một terminal ClosedBeforeFinish với reason USER_CLOSED hoặc END_PLAY. Clear bOperationOpen, unbind/clear Widget ref của Desk; PC quản lý RemoveFromParent theo quyền sở hữu.

Không gọi DestroyActor trên witness hoặc Desk khác. Không tự mở level khác để “rollback”. Không claim engine request đã hủy. Khi kết thúc Play, world teardown do engine quản lý; đó không phải kết quả API Cancel của artifact.

Nếu Close lúc Idle, không ghi lại terminal Confirmed thành ClosedBeforeFinish; giữ LastTerminalReport và một session state Closed riêng. Nếu Close lúc Busy, các ack tới sau không được đổi report. Hai ca này phải có test độc lập.

### 11.4. Snapshot UI không là nguồn trạng thái

BuildViewSnapshot chỉ trả enum/text/serial/time/row; ApplySnapshot đặt đủ mọi field, chưa có dữ kiện thì NOT OBSERVED. Widget không đọc StreamingA/B. LastConfirmedChoice cũ phải có nhãn “xác nhận trước”, nhất là khi actual cuối không còn khớp; ảnh bệ hiện vật không được override report. UI biến mất cũng không chứng minh level đã gỡ.

## 12. Kế hoạch triển khai và hồ sơ nghiệm thu

### 12.1. Trình tự dựng

Dựng/audit ba map → Witness/Pawn/GameMode → PC/Widget → Bind/watchdog/Boot → bốn event latent → Poll/Confirm/Fail/Close → Select. Compile từng asset, giữ lỗi cụ thể. Rà không có load trong Widget/Tick. Chỉ bật bSourceAudited sau phiếu nguồn.

Play mới kiểm Boot None trước rồi Pottery/None/Garden; đợi terminal giữa lượt. Chưa chạy giữ NOT RUN; Editor/phiên ấm không thay cold start hoặc bản đóng gói trên thiết bị đích.

### 12.2. Ma trận kỹ thuật

Mỗi ca độc lập ở world mới, trừ khi setup ghi chuỗi. Các ca sửa nguồn phải phục hồi MER-R01 sau đó. Tất cả hàng dưới đây có Observed=NOT RUN; Expected là hợp đồng để đối chiếu.

| Mã | Setup / thao tác | Expected cần kiểm |
|---|---|---|
| R01 | Nền đúng, khởi tạo | Boot unload có hai ack, hai row 0/0/0 ổn định, None xác nhận |
| R02 | Từ R01 chọn Pottery | Hai unload xong trước LA; A1/1/0 B0/0/0, proof Pottery_A đúng |
| R03 | World mới, chọn Garden sau Boot | Đối xứng R02, không dùng ID Pottery |
| R04 | Pottery đã Confirmed, chọn Garden | Một op mới, gỡ cả hai rồi load B, report giữ Previous=Pottery |
| R05 | Garden đã Confirmed, chọn None | Không gửi LA/LB, chỉ công nhận sau hai Off+ack |
| R06 | Lựa chọn đã Confirmed, bấm cùng lựa chọn | Đọc mới khớp rồi ALREADY_CONFIRMED, serial không tăng |
| R07 | Bấm Garden khi đang load Pottery | BUSY, RequestedChoice và serial đang chạy không đổi |
| R08 | Gọi từ PC không phải BoundPC | WRONG_OWNER, không node engine mới |
| R09 | Đổi Name Garden thành tên không tồn tại trước Play | SetupError, chưa gửi op engine, không chọn ref A thay |
| R10 | Đặt Pottery Always Loaded trong ca nguồn sai | Audit phải phát hiện; nếu bỏ qua audit, không được tự báo Off; giữ lỗi/timeout quan sát |
| R11 | Xóa witness Garden khỏi đúng map | Engine có thể On nhưng proof Waiting; không Confirmed, hết hạn Failed |
| R12 | Hai witness trong Pottery | Proof Invalid, một terminal Fault, không chọn actor đầu |
| R13 | Revision witness sai | Fault PROOF_INVALID với row thực, không tự sửa field |
| R14 | Giả lập callback timer có gap lớn bằng đường test riêng | Failed OBSERVATION_GAP_OR_CLOCK; không bù mẫu đều |
| R15 | MaxSamples cố tình rất nhỏ trong ca kiểm buffer | Failed BUFFER_FULL trước append vượt giới hạn |
| R16 | Close khi op mở | ClosedBeforeFinish một lần, Completed muộn không làm Idle |
| R17 | Close lúc Idle sau Confirmed | Session Closed, report Confirmed cũ không bị viết lại |
| R18 | Đặt Desk vào Pottery thay vì P trong nguồn lỗi | Audit fail; không nghiệm thu runtime như fixture đúng |
| R19 | Một writer debug đổi level lúc Idle rồi gửi Select | Fresh check phát hiện drift, không dùng Select sửa ngầm |
| R20 | Mất BoundPawn hoặc đổi view target giữa Busy | Fault OWNER_LOST/context, không tiếp tục công bố Ready |

R14 là test logic nếu dùng dữ liệu giả; phải ghi “synthetic”, không gọi là engine stall đã tái hiện. R10 không buộc engine trả một lý do chính xác; điều cần kiểm là ứng dụng không xác nhận điều kiện Off sai. R19 cần ghi thao tác writer ngoài cụ thể, không để nó tồn tại trong bản nền.

### 12.3. Hồ sơ

Mỗi ca ghi engine/build/platform, revision/audit, CaseId, serial, các sends/completions, rows có timestamp, terminal, Expected/Observed và bằng chứng. Status là NOT RUN/PASS/FAIL/INCONCLUSIVE. Giữ Unknowns và dữ liệu lỗi. Chỉ rà graph thì bàn giao nhận xét tĩnh, không ký runtime; không ghép ảnh thiếu serial vào lượt thuận tiện.

## 13. Phương án World Partition và điều kiện xem lại

Đề cương công viên liên tục là **bản thử riêng chưa dựng**. Chốt phần luôn cần, streaming sources, actor phụ thuộc, nội dung biến thể và tiêu chí thiếu nội dung. Giữ nội dung/render/điểm quan sát tương đương nơi có thể; ghi phần không so trực tiếp được. Không đưa cell size/loading range tối ưu khi chưa biết mật độ/tốc độ/thiết bị.

MER-R01 chọn sublevels vì lựa chọn hữu hạn, chấp nhận chờ và ranh giới chung rõ. Chưa có network, di chuyển tự do hay lợi ích RAM/FPS đo được. Khi điều kiện thay, thử lại vòng đời, thiếu nội dung và tài nguyên; không đổi chỉ vì tên công nghệ mới.

## 14. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả có thể có | Cách sửa cụ thể |
|---|---|---|
| Gọi unload mà hiện vật vẫn còn | Mesh ở P hoặc sublevel Always Loaded làm yêu cầu không tác động đúng đơn vị, nên ảnh không thể nghiệm thu Off | Rà membership/streaming method, phục hồi nguồn và world mới; đối chiếu R10 trước khi tăng timeout |
| Bấm nhanh cho kết quả khó hiểu | Widget gọi engine hoặc Manager thiếu guard Busy khiến hai ý định tranh quyền và report không còn đại diện một request | Chỉ Desk gửi, API từ chối Busy, kiểm serial/RequestedChoice không đổi ở R07 |
| Completed là báo Ready ngay | Bỏ cổng trạng thái/witness nên công bố quyền dùng trước khi nội dung đáp ứng hợp đồng | Ghi ack riêng rồi để timer Poll xét row và proof; thử R11 khi engine On nhưng thiếu witness |
| None bị gọi là RAM bằng không | Đồng nhất gỡ level với mọi tầng tài nguyên tạo kết luận ngân sách chưa có phép đo | Đổi nhãn thành trạng thái quan sát; lập phép đo riêng cùng build/platform và baseline nếu cần số RAM |
| Mất UI khi gỡ Gốm | PC/Manager/UI phụ thuộc actor ở sublevel nên báo cáo chết cùng nội dung đang kiểm | Chuyển quyền sống sang P, rà tham chiếu instance và R18; không nhân thêm UI để che lỗi vòng đời |
| Load gọi mỗi Tick | Coi lời gọi lặp là queue khiến không biết ý định nào có hiệu lực và khó nối callback với report | Gửi đúng một Custom Event mỗi giai đoạn, đếm sends theo serial; nhận request tiếp sau cổng Idle |
| Confirmed dù sai triển lãm | Chọn witness đầu tiên thay kiểm ID/revision/count khiến một actor có mặt bị hiểu thành đúng nội dung | Đọc tươi đầy đủ; duplicate/sai revision đi Fault theo R12–R13, không chọn phần tử thuận tiện |
| Callback sau timeout làm Idle | Chỉ dọn timer mà không đóng quyền công bố cho phép continuation muộn viết lại terminal lỗi | Set bOperationOpen=false trước cleanup, guard Fault/Closed ở mọi completion; giữ R16 cùng dấu vết muộn |
| Chuyển stage rồi chạy luôn nhánh sau | Hai If nối nhau khiến sample gỡ được tính thêm cho stage nạp, xác nhận sớm hơn chính sách | Switch/Return theo stage; reset StableCount ở EnterLoading và không xét Loading trong sample vừa chuyển |
| Báo hai mẫu ổn định nhưng cùng giờ | Gọi Poll từ Completed lẫn timer làm một mốc được đếm hai lần, không còn hai quan sát tăng | Chỉ timer quyết định; yêu cầu Now tăng trước cộng StableCount, giữ timestamp thật trong hồ sơ |
| Đổi hệ tổ chức để chữa ảnh không đúng | Camera/light/membership chưa cô lập dẫn tới kết luận sai nguyên nhân và một lần chuyển kiến trúc không kiểm soát | Audit nguồn/render trước; đổi từng biến, lập bản thử riêng với tiêu chí so sánh nếu còn lý do |
| Có phiên Editor chạy nên ký mọi nền tảng | Nhầm kiểm logic với cook/render/I/O thực khiến phần chưa thử được trình bày như đã đạt | Ghi đúng build/platform và loại bằng chứng; giữ môi trường chưa thử là NOT RUN, không suy packaged từ ảnh PIE |

Các hàng là hướng khoanh vùng, không phải nguyên nhân đã đo. Giữ log/revision và chỉ đổi một biến khi điều tra.

## 15. Bài thực hành

Mỗi đề bắt đầu từ dữ kiện riêng, không cộng dồn sửa đổi. Nộp bảng dữ kiện → quyết định → lý do → bằng chứng còn thiếu trước khi mở đáp án.

### Bài 1 — Đọc trạng thái thay vì đoán từ dây Completed

Đang Loading Pottery. Ack load đã tới. A là 1/0/1, B là 0/0/0. Có được Confirmed không? Nêu thao tác tiếp và ít nhất hai điều không thể kết luận.

### Bài 2 — Một request bị từ chối có phải lượt mới?

Serial 8 đang chuyển Garden, RequestedChoice=Garden. Người dùng bấm None hai lần. Lập bảng serial, lựa chọn đích, kết quả request và việc gửi engine sau hai cú bấm.

### Bài 3 — Cấu trúc nguồn hay chất lượng quan sát?

Một lượt timeout; snapshot cuối A=1/1/0 sau khi đã gửi UA. Đội dựng tìm thấy Pottery là Always Loaded. Viết quyết định với hai nhánh: audit trước Play và đã bỏ sót audit. Có nên chỉ tăng timeout không?

### Bài 4 — Lựa chọn kiến trúc có điều kiện

Yêu cầu A: ba triển lãm do menu chọn, được phép chờ tại sảnh. Yêu cầu B: công viên liên tục, người dùng tự chọn hướng đi. Chọn một phương án cần thử cho mỗi yêu cầu, nêu một rủi ro và dữ kiện cần có; không xếp hạng FPS.

### Bài 5 — Bộ hồ sơ có đủ cho quyết định sản phẩm?

Bạn nhận: ảnh đẹp, một SUMMARY Confirmed sau 6 giây, không có rows, không ghi thiết bị; đề xuất “giảm 60% RAM, không cần kiểm thêm”. Nộp bảng bốn hàng cho quyền dùng triển lãm, giới hạn chờ kỹ thuật, trải nghiệm và tài nguyên. Mỗi hàng ghi quyết định hiện tại, bằng chứng đang có, bằng chứng thiếu và ca/phép đo bổ sung; không tự điền kết quả dự kiến thành quan sát.

<details>
<summary>Đáp án và cách suy luận cho bài thực hành</summary>

**Bài 1.** Chưa Confirmed: A chưa visible và vẫn pending. Giữ Loading, StableCount=0, tiếp tục quan sát trong deadline; chỉ xét proof khi MatchEngine. Chưa kết luận load lỗi, chưa kết luận ứng dụng sẵn sàng, cũng chưa có số đo RAM. Ack chỉ là một cổng, không bù các cổng khác.

**Bài 2.** Cả hai request là BUSY; serial vẫn 8, RequestedChoice vẫn Garden. Không gửi UA/UB mới hoặc load None; None không có load riêng. Nếu sản phẩm muốn ghi nhớ lựa chọn cuối, đó là chính sách queue mới cần thiết kế, không được suy từ hai cú bấm.

**Bài 3.** Audit phải chặn nguồn không đúng streaming method trước thử nghiệm. Nếu bỏ sót, lưu timeout/row như lỗi fixture, không báo engine không thể unload mọi level. Sửa nguồn, phục hồi MER-R01 và tạo world mới. Tăng deadline không sửa kiểu level bỏ qua yêu cầu động; không dùng row cũ ký nguồn đã sửa.

**Bài 4.** A phù hợp thử explicit sublevels vì đơn vị sản phẩm hữu hạn và có điểm chờ; rủi ro writer/vòng đời, cần membership và state/proof trace. B có lý do thử World Partition vì không gian liên tục; cần nguồn, actor dependencies và tuyến/thiết bị. Hai lựa chọn là giả thuyết, không loại trừ giải pháp khác hoặc chứng minh hiệu năng.

**Bài 5.** Quyền dùng triển lãm chưa đủ xác nhận: SUMMARY thiếu rows/proof/serial để đối chiếu nên chỉ là dấu vết cần kiểm, ảnh cũng chưa gắn ca. Giới hạn chờ kỹ thuật: 6 giây nhỏ hơn OpTimeout=20 của fixture nếu cùng đồng hồ và operation, nhưng còn cần StartedAt/FinishedAt cùng metadata và ca đổi/gỡ/đóng; không ký mọi cổng từ con số ấy. Trải nghiệm: chưa có tiêu chí chờ hoặc bằng chứng người dùng nên chưa kết luận chấp nhận được. Tài nguyên: không nhận 60% RAM hoặc độ mượt; cần build/platform/revision, baseline tương đương và phép đo đúng tài nguyên/câu hỏi. Bảng đạt yêu cầu khi mỗi hàng nối đúng loại bằng chứng, giữ Unknowns và không dùng phần kỹ thuật thay trải nghiệm hoặc ngân sách.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao một folder cho mỗi phòng không tự thành chính sách streaming?
2. Hai mẫu stable có chứng minh mọi frame sau đều Ready không?
3. Vì sao phải chờ ack unload trước khi mở load tiếp, dù getter đã Off?
4. Clear timer ở Fault có đồng nghĩa hủy latent request không?
5. Widget cần giữ witness reference để hiện tên triển lãm không?
6. Khi nào nên xem lại quyết định explicit sublevels của MER-R01?

<details>
<summary>Tự đối chiếu và giải thích</summary>

1. Folder phục vụ biên soạn/tìm asset; runtime cần đơn vị và bên ra quyết định riêng. Map-membership và nhu cầu hiện diện phải được xác định, không suy từ cây thư mục.
2. Không. Đó là quan sát hữu hạn tại hai mốc tăng; writer ngoài hoặc thay cấu hình sau đó có thể làm drift. Source audit và fresh check trước request vẫn cần.
3. Bài đóng cả quyền latent và cổng trạng thái trước tái sử dụng đường gửi. Bỏ ack có thể cho lượt mới mở khi continuation cũ chưa được tiêu thụ; getter không thay hợp đồng vòng đời node.
4. Không. Nó dừng bộ quan sát của ứng dụng. Engine có thể tiếp tục; guard Fault/Closed ngăn công bố muộn, phiên không có Retry hoặc lời hứa Cancel.
5. Không. Widget nhận snapshot giá trị và LastConfirmed có timestamp. Cache actor dễ giữ dữ liệu hết hiệu lực; proof chỉ đọc local khi cần.
6. Khi yêu cầu đổi, chẳng hạn khám phá liên tục, nhiều nguồn, network hoặc mức tài nguyên/UX có bằng chứng không đạt. Khi đó chốt bản thử mới và điều kiện so sánh, không đổi chỉ vì tên công nghệ.

</details>

## 17. Checklist nghiệm thu / rà soát

- [ ] H1 và phạm vi là lựa chọn tổ chức màn, không phải benchmark đã chạy.
- [ ] Lý do chọn sublevels và điều kiện xem lại được ghi rõ.
- [ ] Map chính đúng mô hình không World Partition của artifact.
- [ ] Membership/streaming method/no-volume đã audit theo revision.
- [ ] P giữ sàn, camera, owner và UI.
- [ ] Một writer, một op; request Busy không queue hoặc tăng serial.
- [ ] Bốn node latent nằm trong Event Graph, không trong Function/vòng lặp.
- [ ] Ack, trạng thái và proof là các cổng riêng.
- [ ] Poll có gap/deadline/capacity, hai sample thời điểm tăng.
- [ ] Fault/Close đóng quyền công bố trước cleanup, không claim cancellation.
- [ ] Witness đọc tươi, UI không giữ actor sublevel.
- [ ] Mỗi ca có Expected/Observed và metadata, chưa chạy giữ NOT RUN.
- [ ] Kết luận RAM/FPS/packaged cần bằng chứng riêng.
- [ ] Phương án World Partition là kế hoạch độc lập, không conversion đã thực hiện.
- [ ] Từng cổng bàn giao có row/ack/proof hoặc hồ sơ nguồn phù hợp, không bù cổng thiếu bằng ảnh đẹp.
- [ ] Thiếu evidence được ghi rõ; giả thuyết UX/tài nguyên không được nâng thành kết quả từ một SUMMARY.

## 18. Tài liệu tham khảo

- [Level Streaming Overview — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-streaming-overview-in-unreal-engine?application_version=5.6): mô hình persistent/sublevel và các cách điều khiển.
- [World Partition — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/world-partition-in-unreal-engine?application_version=5.6): nền tảng đối chiếu phương án theo không gian.
- [ULevelStreaming — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/ULevelStreaming?application_version=5.5): getter loaded/visible/pending và các event trạng thái.
- [LoadStreamLevel — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/LoadStreamLevel?application_version=5.5): pin load latent và giới hạn gọi lặp.
- [One File Per Actor — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/one-file-per-actor-in-unreal-engine?application_version=5.6): phân biệt cách lưu Editor với runtime.
- [Blueprint level loading tutorial](https://dev.epicgames.com/documentation/en-us/unreal-engine/loading-and-unloading-levels-using-blueprints-in-unreal-engine): ví dụ chính thức để đối chiếu node, không phải oracle hiệu năng.

Các guide/API ghim phiên bản được kiểm ở 5.6/5.5; tutorial không ghim trả nhánh 5.9 khi đọc. Chưa biết engine project của người học, nên phải kiểm pin/node và hành vi trên phiên bản thực. Bài không khẳng định đã compile, chạy, cook hay đo trên các phiên bản ấy.
