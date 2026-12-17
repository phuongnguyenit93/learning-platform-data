# Phân công người hoặc nhóm phụ trách từng công việc

> **Trọng tâm bài học:** Thiết kế trách nhiệm cho từng công việc hành chính bằng cách tách hàng đợi nhóm, người được đề nghị nhận và chủ cá nhân đã xác nhận. **Nguyên tắc cốt lõi:** Chỉ chuyển trách nhiệm khi chuyển tiếp hợp lệ đã được lưu; bàn giao, quá hạn hoặc đổi người phụ trách không tự cấp quyền dữ liệu, sửa đối tượng nguồn hay thay đổi nghĩa vụ thanh toán.

## Mục tiêu học tập

- Phân biệt hàng đợi nhóm, người được đề nghị nhận và chủ trách nhiệm cá nhân trên một dòng thời gian.
- Thiết kế các bước phân công, nhận việc, bắt đầu, bàn giao và kết thúc mà không để mất trách nhiệm giữa các bước.
- Kiểm chứng quyền, phạm vi cơ sở, ca làm và phiên bản trước mỗi lần thay đổi phân công.
- Xử lý riêng hai người cùng nhận, yêu cầu gửi lặp, thay ca và quá hạn bằng các điều kiện chấp nhận kiểm thử được.
- Đối chiếu đầu ra công việc với hồ sơ, lịch, lượt, chỉ định, kết quả và khoản tiền liên quan để phát hiện thay đổi vượt thẩm quyền.

## 1. Bối cảnh và phạm vi của bài học

Trong vận hành y tế, một lịch hẹn có thể cần kiểm tra trùng, một lượt tiếp nhận có thể thiếu giấy tờ, một yêu cầu cung cấp bản kết quả có thể chờ kiểm tra quyền, hoặc một khoản viện phí có thể cần đối soát. Mỗi việc cần xác định được **đang nằm ở hàng đợi nào, ai chịu trách nhiệm xử lý, người đó đã nhận hay chưa và ai tiếp quản nếu việc bị bỏ dở**.

Bài học tập trung vào cách biểu diễn và kiểm soát trách nhiệm cho các công việc hành chính, điều phối dịch vụ. Kiến thức BA nền tảng như stakeholder, use case và tiêu chí chấp nhận đã có trong `BUSINESS_ANALYSIS`; ở đây chỉ vận dụng vào những điểm dễ sai của miền y tế.

> **Giới hạn:** Toàn bộ mã, nhân sự, thời điểm, cơ sở, số tiền và quy tắc thời hạn trong bài là giả lập. Các ví dụ không giao việc thật, không lựa chọn nhân sự theo tình trạng người bệnh, không hướng dẫn chẩn đoán hoặc điều trị. Những thời hạn minh họa là mục tiêu vận hành của ca học tập, không phải mức độ khẩn cấp lâm sàng hay quy định bắt buộc cho cơ sở thực tế.

## 2. Đơn vị phân công là công việc cụ thể

### 2.1. Không phân công bằng một nhãn chung trên hồ sơ

Nhãn “hồ sơ này do Lan phụ trách” quá rộng nếu đồng thời có việc kiểm tra lịch, xác minh quyền cung cấp bản kết quả và đối soát phí. Ba việc có thể thuộc ba nhóm, có thời hạn khác nhau và cần những quyền khác nhau.

Nên mô tả mỗi công việc bằng một kết quả có thể xác nhận. Ví dụ:

| Công việc vận hành | Đối tượng chính được tham chiếu | Bằng chứng hoàn thành | Điều không được tự suy ra |
|---|---|---|---|
| Kiểm tra hai lịch có dấu hiệu trùng và lập đề xuất xử lý | Hai mã lịch hẹn | Biên bản đối chiếu và mã đề xuất chuyển phê duyệt | Lịch đã được hủy, gộp hoặc đổi giờ |
| Kiểm tra bộ giấy tờ tiếp nhận | Lượt tiếp nhận và danh mục giấy tờ | Danh sách đủ/thiếu có phiên bản | Hồ sơ định danh đã được hợp nhất |
| Kiểm tra điều kiện cung cấp bản kết quả đã được phát hành | Yêu cầu cung cấp và phiên bản kết quả | Kết luận kiểm tra quyền, phạm vi được cung cấp | Nội dung kết quả đã được sửa hoặc được phép phát hành lại |
| Lập bảng đối soát cho khoản hủy dịch vụ đã được duyệt | Quyết định hủy và các dòng phí liên quan | Bảng đối soát từng bên, đề xuất điều chỉnh | Đã hoàn tiền hoặc đã xóa công nợ |

Tên việc cần thể hiện hành động và giới hạn. “Kiểm tra quyền cung cấp bản sao RES-801/v2” rõ hơn “xử lý kết quả”. Người được phân công chỉ được thực hiện những thao tác mà vai trò và phạm vi truy cập của họ cho phép.

### 2.2. Giữ riêng các đối tượng nghiệp vụ

Có thể liên kết công việc tới một đối tượng chính và một số tham chiếu hỗ trợ, nhưng không dùng chung một mã cho tất cả:

- **Hồ sơ định danh:** nhận diện chủ thể; không phải danh sách việc đang chờ.
- **Lịch hẹn:** thời gian và tài nguyên dự kiến; không chứng minh đã có lượt thực tế.
- **Lượt:** lần tương tác/tiếp nhận được hệ thống ghi nhận; không thay cho từng yêu cầu dịch vụ.
- **Chỉ định/yêu cầu dịch vụ:** đối tượng yêu cầu riêng; giao người kiểm tra hành chính không thay đổi nội dung chuyên môn của đối tượng này.
- **Kết quả:** đối tượng có trạng thái và phiên bản; nhận việc cung cấp bản sao không cho quyền sửa kết quả.
- **Dòng phí, hóa đơn và khoản thu:** theo dõi nghĩa vụ, chứng từ và tiền; thay người phụ trách công việc không chuyển nghĩa vụ thanh toán giữa các bên.

Công việc lưu mã tham chiếu cần thiết thay vì chép toàn bộ nội dung nhạy cảm vào tiêu đề, thông báo hoặc ghi chú bàn giao.

## 3. Hàng đợi nhóm khác với chủ trách nhiệm cá nhân

### 3.1. Năm vai trò cần tách

| Thành phần | Trả lời câu hỏi | Ví dụ giả lập |
|---|---|---|
| Người yêu cầu | Ai đề nghị có công việc này? | Nhân viên tiếp nhận tạo yêu cầu kiểm tra lịch |
| Nhóm/hàng đợi chịu trách nhiệm | Đơn vị nào phải theo dõi để việc không bị bỏ quên? | `Q-DC-A`, hàng đợi điều phối tại cơ sở A |
| Người được đề nghị nhận | Đề nghị hiện đang chờ ai phản hồi? | `NV-LAN`, chưa xác nhận nhận việc |
| Chủ trách nhiệm cá nhân | Ai đã nhận và đang chịu trách nhiệm thực hiện? | `NV-LAN`, đã nhận lúc 14:42 |
| Người giám sát/điều phối | Ai được phân công lại, xử lý vướng mắc hoặc tiếp quản theo quyền? | Trưởng ca điều phối cơ sở A |

Người tạo việc không mặc nhiên là chủ trách nhiệm. Người xem hoặc nhận thông báo cũng chưa phải người đã nhận việc.

Trong mô hình của bài, **mỗi công việc mở có đúng một nhóm chịu trách nhiệm chính**. Công việc có thể chưa có chủ cá nhân khi đang chờ nhận; nếu đã có, chỉ có tối đa một chủ cá nhân tại một thời điểm. Nhóm vẫn theo dõi công việc sau khi có chủ cá nhân để giám sát tồn đọng và bàn giao. Đây là quy tắc thiết kế của tình huống, không phải khuôn mẫu duy nhất cho mọi hệ thống.

Nếu nhiều người cùng đóng góp, lưu thêm người hỗ trợ hoặc tách các việc con có đầu ra độc lập. Không ghi hai chủ cá nhân ngang hàng vào cùng một trường rồi để hệ thống không biết ai phải phản hồi khi quá hạn.

### 3.2. Hai cách đưa việc đến người thực hiện

**Nhận từ hàng đợi:** Công việc nằm tại `Q-DC-A`, chưa có người được đề nghị. Thành viên đủ quyền có thể gửi yêu cầu nhận. Hệ thống chấp nhận đúng một yêu cầu hợp lệ và cập nhật chủ cá nhân.

**Phân công có xác nhận:** Điều phối viên đề nghị `NV-LAN` nhận một công việc. Hệ thống lưu đề nghị đang chờ, nhưng chưa coi Lan là chủ cá nhân. Khi Lan xác nhận, hệ thống mới ghi chủ cá nhân và thời điểm nhận.

Bài này dùng cách thứ hai cho luồng chính. Cần thống nhất từ ngữ trên giao diện:

| Thao tác | Ý nghĩa trong mô hình |
|---|---|
| Đưa vào hàng đợi | Nhóm bắt đầu chịu trách nhiệm theo dõi |
| Đề nghị nhận | Có ứng viên cụ thể, đang chờ phản hồi |
| Nhận việc | Người thực hiện chấp nhận trách nhiệm |
| Bắt đầu | Người đã nhận bắt đầu xử lý; khác thời điểm nhận |
| Từ chối đề nghị | Không nhận trách nhiệm; phải nêu lý do theo danh mục phù hợp |
| Trả lại hàng đợi | Chấm dứt trách nhiệm cá nhân theo một chuyển tiếp được phép; nhóm tiếp nhận lại trách nhiệm theo dõi |

Một tổ chức có thể cho phép phân công bắt buộc không cần bước nhận. Khi đó phải đặt tên riêng cho thao tác, quy định ai có quyền, thông báo cho người được giao và lưu lý do. Không âm thầm giả lập việc người nhận đã xác nhận.

## 4. Dữ liệu tối thiểu để quản lý trách nhiệm

Không cần thiết kế một hệ thống quản trị dự án hoàn chỉnh. Một tập trường có ý nghĩa rõ ràng đã giúp tránh nhiều lỗi vận hành:

| Nhóm dữ liệu | Trường minh họa | Ý nghĩa và ràng buộc |
|---|---|---|
| Danh tính việc | `taskId`, `taskType`, `sourceEventId` | Phân biệt công việc với sự kiện sinh ra nó; một sự kiện có thể tạo nhiều loại việc hợp lệ |
| Đối tượng và phạm vi | `focusType`, `focusId`, `focusVersion`, `facilityId` | Biết đang xử lý đối tượng/phiên bản nào, tại cơ sở nào |
| Trách nhiệm nhóm | `responsibleQueueId` | Một nhóm chính đối với việc mở; không dùng thay mã người |
| Đề nghị | `offeredTo`, `offeredAt`, `offerExpiresAt` | Người hoặc nhóm đích đang chờ xác nhận; đề nghị không phải chủ hiện tại |
| Chủ cá nhân | `currentOwnerId`, `acceptedAt` | Có sau khi nhận hợp lệ; lưu lịch sử các nhiệm kỳ sở hữu, không chỉ giá trị cuối |
| Thực hiện | `workStatus`, `startedAt`, `completedAt`, `outputRefs` | Phân biệt đang chờ, đang làm, tạm dừng và đã kết thúc |
| Bàn giao | `handoverId`, `targetQueueId`, `targetOwnerId`, `handoverStatus` | Đề nghị bàn giao riêng; không ghi đè chủ cũ ngay khi tạo đề nghị |
| Thời hạn | `acceptanceDueAt`, `completionDueAt`, `deadlinePolicyVersion` | Tách hạn nhận và hạn hoàn thành; lưu quy tắc có hiệu lực |
| Chờ/vướng mắc | `holdReason`, `waitingOnRef`, `nextReviewAt` | Chờ ai hoặc chờ đối tượng nào; không chỉ ghi “đang chờ” |
| Kiểm soát thay đổi | `version`, `commandId`, `reasonCode`, `actorId` | Ngăn ghi đè đồng thời, xử lý lặp và truy vết người thao tác |

Các tên trường này là **mô hình nghiệp vụ nội bộ để học**, không phải một cấu trúc FHIR hoàn chỉnh. Nên giữ lịch sử trách nhiệm thành các khoảng hiệu lực, ví dụ Lan từ 14:42 đến 14:53, Minh từ 14:53 đến khi hoàn thành. Nhờ vậy báo cáo không gán toàn bộ thời gian xử lý cho người đang có tên cuối cùng.

## 5. Phân công và nhận việc: kiểm tra gì ở mỗi bước?

### 5.1. Điều kiện trước khi đề nghị

Điều phối viên kiểm tra:

1. Công việc tồn tại, chưa kết thúc và đang thuộc phạm vi mình được điều phối.
2. Đối tượng tham chiếu còn hợp lệ cho loại việc này; nếu đã đổi phiên bản hoặc bị hủy thì phải đánh giá lại trước khi tiếp tục.
3. Nhóm đích được phép xử lý loại công việc và cơ sở tương ứng.
4. Người được đề nghị có vai trò hợp lệ, thuộc phạm vi được phép và có ca làm phù hợp theo cấu hình.
5. Chưa có đề nghị hoặc bàn giao xung đột; nếu thay đề nghị cũ thì phải đóng đề nghị cũ có lý do.
6. Thời hạn, đầu ra và giới hạn thao tác đã được xác định.

Tiêu chí điều phối trong bài chỉ gồm phạm vi cơ sở, loại việc hành chính, quyền, ca làm và tải công việc. Không sử dụng triệu chứng, chẩn đoán hay mức độ nặng để quyết định người xử lý.

### 5.2. Điều kiện khi người nhận xác nhận

Phải kiểm tra lại tại thời điểm nhận, không chỉ tin kết quả lúc tạo đề nghị. Ví dụ người được đề nghị có thể vừa bị thu hồi quyền, hết ca, hoặc công việc đã được người có quyền thu hồi.

Một yêu cầu nhận hợp lệ cần đáp ứng đồng thời:

- Người thao tác là đối tượng được đề nghị; hoặc là thành viên đủ điều kiện nếu đây là việc mở nhận từ hàng đợi.
- Công việc còn nhận được, chưa có chủ xung đột và đề nghị chưa hết hiệu lực.
- Quyền với công việc và quyền với dữ liệu cần dùng vẫn phù hợp.
- Phiên bản mà người nhận đang thấy còn là phiên bản hiện hành.

Hệ thống cập nhật trách nhiệm và lịch sử trong cùng một lần chuyển tiếp có kiểm soát. Chỉ sau khi lưu thành công mới xác nhận “đã nhận”. Một thông báo đã gửi hoặc một nút đã đổi màu trên máy người dùng không đủ làm bằng chứng.

### 5.3. Nhận việc không cấp thêm quyền dữ liệu

Một người được giao kiểm tra trạng thái hành chính của yêu cầu kết quả có thể chỉ cần mã yêu cầu, phiên bản đã phát hành và phạm vi được phép cung cấp. Họ không mặc nhiên được mở toàn bộ hồ sơ hoặc sửa nội dung kết quả.

Nếu thiếu quyền cần thiết, hệ thống từ chối thao tác liên quan, ghi nhận lý do và đưa việc về luồng điều phối phù hợp. Không cho phép người giao việc tự nâng quyền của người nhận chỉ bằng cách đổi tên chủ trách nhiệm.

## 6. Trạng thái công việc, bàn giao và quá hạn là các chiều riêng

### 6.1. Luồng trạng thái minh họa

```mermaid
stateDiagram-v2
    [*] --> ChoNhan: Tao viec vao nhom
    ChoNhan --> ChoXacNhan: De nghi mot nguoi nhan
    ChoXacNhan --> ChoNhan: Tu choi hoac het han de nghi
    ChoNhan --> DaNhan: Nhan tu hang doi hop le
    ChoXacNhan --> DaNhan: Nguoi duoc de nghi xac nhan
    DaNhan --> DangLam: Bat dau xu ly
    DangLam --> TamDung: Thieu dau vao va co ly do
    TamDung --> DangLam: Du dieu kien tiep tuc
    DangLam --> HoanThanh: Dau ra dat dieu kien
    ChoNhan --> DaHuy: Huy co tham quyen
    ChoXacNhan --> DaHuy: Huy co tham quyen
    DaNhan --> DaHuy: Huy co tham quyen
    DangLam --> DaHuy: Huy co tham quyen
    TamDung --> DaHuy: Huy co tham quyen
    HoanThanh --> [*]
    DaHuy --> [*]
```

Sơ đồ trên là luồng nội bộ, chưa mô tả mọi trường hợp lỗi. Bàn giao có thể xảy ra khi đã nhận, đang làm hoặc tạm dừng. Việc bàn giao đổi trách nhiệm; nó không tự chứng minh công việc đã hoàn thành, cũng không tự xóa lý do đang chờ.

Nên theo dõi riêng:

- **Trạng thái thực hiện:** chờ nhận, chờ xác nhận, đã nhận, đang làm, tạm dừng, hoàn thành, đã hủy.
- **Trạng thái bàn giao:** không có, chờ nhận bàn giao, đã nhận, bị từ chối, hết hiệu lực, bị thu hồi.
- **Tình trạng thời hạn:** chưa đến hạn, sắp đến hạn, quá hạn; tính từ hạn và trạng thái kết thúc.

Ví dụ một việc có thể đồng thời là “đang làm”, “chờ nhận bàn giao” và “quá hạn”. Nếu gom cả ba vào một trường trạng thái, chuyển sang “quá hạn” có thể làm mất thông tin ai đang làm và ai đang chờ nhận.

### 6.2. Kết thúc công việc khác với kết thúc dịch vụ

Tiêu chí hoàn thành phụ thuộc loại việc. Với việc “kiểm tra trùng lịch và lập đề xuất”, đầu ra hợp lệ có thể là báo cáo xác nhận có trùng cùng mã đề xuất xử lý đã được chuyển đúng nơi phê duyệt. Nó không đòi hỏi người kiểm tra tự hủy một lịch.

Nếu đầu ra còn thiếu, không dùng “hoàn thành” để dọn hàng đợi. Nếu công việc được tạo nhầm, phải dùng luồng hủy hoặc ghi nhận tạo sai có lý do, thay vì giả vờ đã làm xong. Đối với việc đã kết thúc, nhu cầu mới hoặc thay đổi nguồn nên được ghi bằng công việc tiếp nối có liên kết, không âm thầm sửa lịch sử người đã làm.

## 7. Bàn giao và thay ca không được tạo khoảng trống trách nhiệm

### 7.1. Bàn giao hai bước

Giả sử Lan đã nhận việc và cần bàn giao cho Minh:

1. Lan hoặc điều phối viên có quyền tạo đề nghị bàn giao, chỉ rõ người/nhóm đích, lý do, đầu việc còn lại, mốc đã làm, đầu vào còn thiếu và thời hạn hiện tại.
2. Hệ thống kiểm tra quyền và lưu đề nghị. **Lan vẫn là chủ cá nhân trong lúc chờ.**
3. Minh đọc nội dung tối thiểu cần thiết và xác nhận nhận bàn giao.
4. Hệ thống kiểm tra lại phiên bản, quyền và trạng thái, rồi đóng khoảng trách nhiệm của Lan và mở khoảng trách nhiệm của Minh tại cùng một mốc chuyển giao.
5. Thông báo kết quả cho các bên liên quan sau khi chuyển giao đã được lưu.

Không cập nhật `currentOwnerId = Minh` ngay ở bước tạo đề nghị rồi chờ Minh xác nhận sau. Cách đó vừa gán trách nhiệm chưa được chấp nhận, vừa có thể làm mất người đang phải theo dõi.

Nếu Minh từ chối hoặc đề nghị hết hạn, Lan vẫn là chủ hiện tại. Nhóm theo dõi việc điều phối tiếp theo. Nếu Lan không còn khả năng xử lý, phải có chuyển tiếp ngoại lệ rõ ràng thay vì giữ tên Lan vô thời hạn.

### 7.2. Người cũ hết ca hoặc không còn quyền

Trong ca giả lập, điều phối viên có quyền dùng thao tác **thu hồi về nhóm có giám sát** khi chủ cá nhân không thể tiếp tục:

- Ghi lý do thu hồi, người phê chuẩn nếu chính sách yêu cầu và tình trạng đầu ra dở dang.
- Chốt khoảng trách nhiệm cá nhân; công việc tiếp tục thuộc nhóm chịu trách nhiệm chính, chưa có chủ cá nhân.
- Hiển thị rõ “chưa có người nhận”, chuyển cảnh báo tới người giám sát nhóm và tạo thời hạn nhận mới theo quy tắc đã phê duyệt.
- Không đổi hạn hoàn thành gốc nếu chưa có quyết định gia hạn riêng.

Thao tác này không chứng minh đã có người tiếp tục làm. Nhóm phải nhìn thấy tồn đọng chưa nhận, kể cả khi hệ thống đã gửi nhiều thông báo.

Khi đổi cả nhóm, giữ nhóm cũ chịu trách nhiệm cho đến khi nhóm đích xác nhận nhận, hoặc áp dụng thao tác chuyển giao bắt buộc mà người giám sát được ủy quyền rõ ràng. Cần xác định ai được tiếp nhận khi nhóm đích đang ngoài giờ. Không chuyển sang một hàng đợi không có người giám sát rồi coi là bàn giao thành công.

### 7.3. Gói bàn giao tối thiểu

Một gói bàn giao nên có:

- Mã việc, loại việc, mã đối tượng và phiên bản đang xử lý.
- Nhóm/chủ hiện tại, nhóm/người đích và lý do chuyển.
- Những bước đã hoàn tất cùng bằng chứng tham chiếu.
- Việc còn lại, điều kiện đang chờ, nơi cần xin quyết định.
- Hạn hiện hành, thời điểm rà soát tiếp theo và lần cảnh báo gần nhất.
- Giới hạn quyền, những thao tác chưa được phê duyệt, ảnh hưởng tài chính chưa xử lý nếu có.

Không chép toàn bộ nội dung hồ sơ vào thông báo bàn giao. Bàn giao trách nhiệm và cấp quyền truy cập là hai quy trình cần phối hợp nhưng phải được kiểm soát riêng.

## 8. Thời hạn, cảnh báo và báo cáo trách nhiệm

### 8.1. Hai hạn khác nhau

**Hạn nhận** đo việc có được tiếp nhận kịp thời hay không. **Hạn hoàn thành** đo việc có tạo ra đầu ra yêu cầu đúng hẹn hay không. Gửi đề nghị chưa dừng đồng hồ nhận. Chỉ lần nhận hợp lệ mới dừng đồng hồ đó theo quy tắc của loại việc.

Trong tình huống học tập:

- Hạn nhận ban đầu: 5 phút từ lúc tạo việc.
- Hạn hoàn thành: một thời điểm tuyệt đối được lưu trên công việc.
- Hạn nhận bàn giao: 5 phút từ lúc đề nghị bàn giao.
- Tạm dừng do thiếu xác nhận hành chính **không** dừng đồng hồ hạn hoàn thành.
- Bàn giao không đặt lại hạn hoàn thành gốc.

Nếu hệ thống khác cho phép dừng đồng hồ ở một số lý do chờ, BA phải xác định lý do nào hợp lệ, ai phê duyệt, cách tính giờ làm việc và phiên bản quy tắc. Không lấy thời gian quá hạn rồi trừ mọi khoảng “tạm dừng” một cách mặc định.

### 8.2. Quá hạn không làm thay đổi chủ trách nhiệm

Khi đến hạn mà chưa kết thúc, hệ thống đánh dấu quá hạn và cảnh báo người/nhóm có quyền. Nó không tự đánh dấu thất bại, hoàn thành hay đổi chủ.

Cảnh báo cần phân biệt:

| Tình huống | Nơi nhận cảnh báo vận hành |
|---|---|
| Chưa ai nhận và quá hạn nhận | Người giám sát hàng đợi |
| Có đề nghị cá nhân nhưng chưa được nhận | Người được đề nghị và điều phối viên theo cấu hình |
| Đang có chủ và quá hạn hoàn thành | Chủ hiện tại và người giám sát nhóm |
| Bàn giao chưa được nhận trước khi người cũ hết ca | Người giám sát ca; không chỉ người nhận đích |
| Chủ hiện tại bị thu hồi quyền cần thiết | Người có quyền điều phối và quản lý truy cập liên quan |

Nên chống gửi lặp theo mã việc, loại mốc hạn và cấp cảnh báo. Tái kiểm tra định kỳ không đồng nghĩa mỗi lần đều phát một thông báo mới. Nếu gia hạn được duyệt, lưu hạn cũ, hạn mới, người duyệt, lý do và thời điểm; báo cáo vẫn phải phân biệt đúng hạn gốc với đúng hạn sau gia hạn.

Chỉ số hữu ích gồm tỷ lệ chưa nhận quá hạn, thời gian chờ nhận, số lần bàn giao chưa được xác nhận, số việc không có chủ cá nhân và thời gian hoàn thành theo hạn gốc. Chỉ số này phục vụ cải thiện quy trình; không dùng số việc hoàn tất đơn thuần để kết luận chất lượng hay năng lực chuyên môn của nhân sự.

## 9. Đồng thời, gửi lặp và nguồn thay đổi

### 9.1. Hai người cùng nhận một việc

Ở một nhánh độc lập, `W-311` đang ở hàng đợi `Q-DC-A`, chưa có ứng viên riêng và chưa có chủ cá nhân, phiên bản `v1`. Lan và Minh đều đủ quyền, cùng nhìn thấy `v1` rồi cùng bấm nhận.

Kết quả mong đợi:

1. Yêu cầu hợp lệ được chấp nhận đầu tiên đổi việc sang đã nhận, ghi một chủ duy nhất và tăng phiên bản.
2. Yêu cầu còn lại không được ghi đè. Giao diện báo công việc đã thay đổi và yêu cầu tải lại trạng thái.
3. Lần nhận bị từ chối không sinh thêm khoảng trách nhiệm, không tăng bộ đếm nhận thành công và không gửi thông báo nhận việc thành công.

Kiểm tra phải có hiệu lực tại nơi lưu trạng thái, không chỉ vô hiệu hóa nút trên một màn hình. Với tích hợp FHIR R4 có hỗ trợ phiên bản, cơ chế `ETag`/`If-Match` được dùng để tránh cập nhật mất dữ liệu; phiên bản không khớp dẫn đến `412 Precondition Failed`. Đây là kiểm soát phiên bản, không tự thay thế các điều kiện nghiệp vụ hoặc kiểm tra quyền. [HL7 FHIR R4: Managing Resource Contention](https://hl7.org/fhir/R4/http.html#concurrency).

### 9.2. Cùng một yêu cầu được gửi lại

Người nhận có thể bấm hai lần hoặc ứng dụng gửi lại vì mất kết nối sau khi hệ thống đã lưu thành công. Với cùng `commandId`, cùng người gửi và cùng nội dung trong phạm vi chống lặp đã thiết kế, hệ thống trả lại kết quả đã ghi nhận thay vì nhận việc lần hai.

Cần phân biệt:

- **Trùng yêu cầu:** cùng một ý định thao tác được gửi lại; xử lý lặp an toàn.
- **Cạnh tranh hợp lệ:** hai ý định khác nhau cùng tác động một phiên bản; kiểm tra xung đột.
- **Khóa chống lặp dùng sai:** cùng khóa nhưng khác người hoặc khác nội dung; không áp dụng lại kết quả như thể đó là cùng yêu cầu.
- **Sự kiện nguồn gửi lại:** không tạo thêm việc cùng loại cho cùng bước và cùng đối tượng nguồn nếu đã có việc tương ứng. Không dùng mỗi mã hồ sơ để chặn trùng, vì một hồ sơ có thể có nhiều việc hợp lệ.

Độ dài thời gian giữ khóa và quy tắc nhận diện việc trùng cần được thống nhất. Không hứa chống lặp vô hạn nếu dữ liệu khóa đã hết thời gian lưu.

### 9.3. Đối tượng nguồn đổi sau khi giao

Nếu lịch hẹn được người có quyền hủy trong lúc công việc kiểm tra trùng đang làm, công việc cần được đánh giá lại: còn cần báo cáo hay phải kết thúc theo lý do không còn áp dụng? Chủ cá nhân không tự xóa việc để tránh quá hạn.

Tương tự, nếu kết quả tham chiếu đã có phiên bản thay thế, người đang xử lý cung cấp bản sao phải dừng bước phát hành trong luồng nghiệp vụ tương ứng và xin kiểm tra lại phiên bản được phép. Phân công không cho quyền sửa lineage hoặc đổi bản kết quả đã được phê duyệt. Thay đổi nguồn và thay đổi trách nhiệm phải có dấu vết riêng, liên kết được với nhau.

## 10. Ví dụ hoàn chỉnh: kiểm tra lịch trùng và bàn giao cuối ca

### 10.1. Dữ kiện

Ngày giả lập `18/12/2026`, mọi mốc giờ dưới đây theo `UTC+07:00`:

- Cơ sở `CS-A` có nhóm điều phối `Q-DC-A`.
- `NV-LAN` có ca 07:00–15:00; `NV-MINH` có ca 14:30–22:00. Cả hai đủ quyền kiểm tra lịch tại CS-A.
- `NV-HA` chỉ có phạm vi CS-B, không được nhận việc CS-A.
- Hai lịch `AP-901`, `AP-902` thuộc cùng hồ sơ giả lập `HS-301`, cùng khung giờ dự kiến và cùng mã dịch vụ hành chính đang được rà soát. Đây mới là dấu hiệu cần đối chiếu, chưa phải quyết định hủy một lịch.
- `W-310`: “Kiểm tra AP-901/AP-902 và lập đề xuất xử lý cho người có quyền duyệt”. Đầu ra bắt buộc là biên bản đối chiếu, các mã lịch đã kiểm tra và mã đề xuất đã được chuyển phê duyệt.
- Công việc được tạo 14:40; hạn nhận 14:45; hạn hoàn thành 15:10. Chờ xác nhận hành chính không dừng đồng hồ. Chưa có dòng phí, khoản thu hoặc thay đổi trách nhiệm thanh toán phát sinh từ công việc này.

### 10.2. Diễn biến và trạng thái lưu được

| Giờ | Sự kiện giả lập | Kết quả và trách nhiệm |
|---|---|---|
| 14:40 | Tạo `W-310/v1` tại Q-DC-A | Nhóm chịu trách nhiệm; chưa có chủ cá nhân |
| 14:41 | Điều phối viên đề nghị Lan nhận, lưu `v2` | Chờ xác nhận; chưa có chủ cá nhân |
| 14:42 | Lan nhận bằng lệnh `CMD-310-ACCEPT`, lưu `v3` | Chủ cá nhân là Lan; đã nhận đúng hạn |
| 14:42 | Ứng dụng gửi lại đúng lệnh trên | Trả lại kết quả đã ghi; vẫn `v3`, không nhận lần hai |
| 14:43 | Lan bắt đầu, lưu `v4` | Đang làm; nhóm vẫn theo dõi |
| 14:50 | Tạo đề nghị bàn giao `HG-71` cho Minh, lưu `v5` | Lan vẫn là chủ; bàn giao đang chờ nhận |
| 14:53 | Minh xác nhận HG-71 trên phiên bản hiện hành, lưu `v6` | Chủ chuyển từ Lan sang Minh tại 14:53; không đổi hạn 15:10 |
| 14:54 | Máy Lan gửi yêu cầu hoàn thành cũ dựa trên `v5` | Bị từ chối do phiên bản/trách nhiệm đã đổi; không lưu thành công |
| 14:55 | Minh ghi thiếu xác nhận đầu vào hành chính, lưu `v7` | Tạm dừng có lý do, người cần phản hồi và mốc rà soát; Minh vẫn là chủ |
| 15:11 | Bộ kiểm tra hạn phát hiện chưa kết thúc | Quá hạn hoàn thành; cảnh báo một lần cho Minh và giám sát nhóm, không đổi chủ |
| 15:12 | Có đầu vào cần thiết, Minh tiếp tục, lưu `v8` | Đang làm; giữ hạn gốc |
| 15:15 | Minh lưu biên bản và mã đề xuất đã chuyển phê duyệt, lưu `v9` | Hoàn thành việc kiểm tra, muộn 5 phút; lịch chưa tự bị hủy hoặc đổi |

Tại thời điểm bàn giao được lưu, khoảng trách nhiệm của Lan kết thúc và của Minh bắt đầu. Không có giai đoạn cả hai cùng là chủ cá nhân. Nhóm Q-DC-A chịu trách nhiệm theo dõi xuyên suốt; khoảng 14:40–14:42 chưa có chủ cá nhân vẫn phải nhìn thấy trên hàng đợi.

Các phép tính đối chiếu:

- Chờ nhận ban đầu: `14:42 − 14:40 = 2 phút`, nằm trong mục tiêu 5 phút.
- Chờ nhận bàn giao: `14:53 − 14:50 = 3 phút`, nằm trong mục tiêu 5 phút của bàn giao.
- Thời gian từ tạo đến hoàn thành: `15:15 − 14:40 = 35 phút`.
- Quá hạn hoàn thành gốc: `15:15 − 15:10 = 5 phút`.
- Khoảng tạm dừng: `15:12 − 14:55 = 17 phút`; không trừ khỏi đồng hồ hạn hoàn thành theo giả định của ca.

Các chỉ số này đo những khoảng khác nhau. Không cộng thời gian chờ nhận với toàn bộ thời gian từ tạo đến hoàn thành vì khoảng chờ đã nằm trong khoảng tổng đó.

### 10.3. Các nhánh ngoại lệ để thiết kế

Các nhánh sau độc lập với luồng đã hoàn thành ở trên, không cộng vào số liệu của luồng chính:

- **Hà được đề nghị nhận:** hệ thống từ chối vì ngoài phạm vi CS-A, ghi lý do; không mở rộng quyền hồ sơ để làm cho đề nghị hợp lệ.
- **Lan chưa nhận đến 14:46:** việc quá hạn nhận, chưa có chủ cá nhân; nhóm chịu trách nhiệm và điều phối viên xử lý. Không ghi Lan là người đang làm.
- **Minh từ chối bàn giao:** HG-71 đóng với lý do; Lan vẫn là chủ. Nếu sắp hết ca và không thể tiếp tục, giám sát dùng luồng thu hồi về nhóm có giám sát hoặc tìm người nhận khác có xác nhận.
- **Lan cố hoàn thành sau khi Minh đã nhận:** không chấp nhận dù Lan từng là chủ; phải kiểm tra cả trách nhiệm hiện tại và phiên bản.
- **Minh hoàn thành trước khi nhận bàn giao được lưu:** từ chối. Việc nhìn thấy thông báo bàn giao không tạo quyền hoàn thành công việc.
- **Nguồn AP-902 đã được hủy có thẩm quyền trước khi báo cáo được lưu:** kiểm tra lại nội dung báo cáo và điều kiện hoàn thành; lưu tham chiếu thay đổi nguồn, không giữ kết luận cũ mà không đối chiếu.

### 10.4. Tiêu chí chấp nhận của phân công trong ca

1. Khi chỉ mới đề nghị Lan, hàng đợi hiển thị “chờ Lan xác nhận”, không hiển thị “Lan đã nhận”.
2. Một lần nhận hợp lệ tạo một khoảng trách nhiệm; gửi lại cùng lệnh không tạo khoảng thứ hai.
3. Trong thời gian chờ HG-71, mọi màn hình thống nhất Lan là chủ hiện tại, Minh là đích bàn giao.
4. Sau khi nhận bàn giao được lưu, chỉ Minh có thể thực hiện thao tác dành cho chủ hiện tại, nếu quyền dữ liệu và trạng thái vẫn hợp lệ.
5. Bàn giao hoặc tạm dừng không đổi hạn 15:10; hệ thống báo hoàn thành lúc 15:15 là muộn 5 phút.
6. Chưa có người được phép hủy lịch phê duyệt thì AP-901/AP-902 không bị tự hủy vì W-310 hoàn thành.
7. Nhật ký thể hiện cả thao tác thành công, yêu cầu hoàn thành bị từ chối và việc cảnh báo quá hạn; người dùng chỉ thấy phần nhật ký họ được phép xem.

### 10.5. Bộ đầu ra nghiệm thu của ca

Để không dừng ở mô tả diễn biến, chốt bộ đầu ra giả lập tại 15:15 như sau:

| Thành phần đầu ra | Giá trị đã ghi nhận trong ca | Ranh giới nghiệm thu |
|---|---|---|
| Công việc | `W-310/v9`, trạng thái hoàn thành, nhóm Q-DC-A, người hoàn thành NV-MINH | Hoàn thành việc kiểm tra và chuyển đề xuất, không phải hoàn thành việc hủy lịch |
| Biên bản | `BB-310/v1`: đã đối chiếu AP-901/AP-902, cùng HS-301, khung giờ và mã dịch vụ hành chính; ghi nhận dấu hiệu trùng cần người có thẩm quyền quyết định | Lưu hai mã lịch nguồn và dấu vết phiên bản đã đọc; không sửa hồ sơ định danh hay nội dung chuyên môn |
| Đề xuất xử lý | `DX-310/v1` liên kết BB-310/v1 và hai lịch; đã chuyển tới nơi phê duyệt tại CS-A, đang chờ duyệt | Mã đề xuất và bằng chứng chuyển là đầu ra; chưa có quyết định hủy hoặc đổi lịch |
| Trách nhiệm | Chưa có chủ cá nhân từ 14:40 đến 14:42; Lan từ 14:42 đến trước 14:53; Minh từ 14:53 đến khi hoàn thành 15:15 | Nhóm giám sát xuyên suốt; khoảng trách nhiệm không chồng lấn, không gán khoảng chờ ban đầu cho Lan |
| Hạn và kết thúc | Hạn gốc 15:10; hoàn thành 15:15, muộn 5 phút; tạm dừng 17 phút không được trừ | Cờ quá hạn của việc đang mở được thay bằng kết quả lịch sử hoàn thành muộn, không xóa dấu vết trễ |
| Lưu vết và nguồn | HG-71 đã nhận; CMD-310-ACCEPT chỉ có một kết quả nhận thành công; lần hoàn thành cũ của Lan bị từ chối | Không có hủy/đổi AP-901/AP-902, không tạo dòng phí hay chứng từ thu/hoàn từ lần hoàn thành W-310 |

Điều kiện kiểm thử mẫu: **Given** W-310/v5 còn do Lan phụ trách và HG-71 đang chờ, **When** Minh đủ quyền xác nhận bàn giao trên phiên bản hiện hành, **Then** lưu v6 với Minh là chủ, đóng khoảng trách nhiệm của Lan tại 14:53, giữ nguyên hạn 15:10 và lưu người nhận cùng mã HG-71. Nếu phiên bản đã đổi hoặc quyền của Minh không còn hợp lệ thì từ chối toàn bộ chuyển tiếp; không được chỉ đổi chủ mà bỏ sót lịch sử.

### 10.6. Vì sao chọn thiết kế này?

1. **Nhóm luôn tồn tại, chủ cá nhân có thể trống:** nhờ vậy khoảng 14:40–14:42 vẫn có nơi giám sát, nhưng không gán giả trách nhiệm đã nhận cho Lan.
2. **Nhận bàn giao là điểm chuyển trách nhiệm duy nhất:** đóng khoảng của Lan và mở khoảng của Minh cùng một mốc giúp kiểm tra ai được hoàn thành việc tại 14:54, kể cả khi thông báo đến chậm.
3. **Hạn gốc độc lập với thay ca và tạm dừng:** giữ 15:10 giúp nhận diện đúng 5 phút trễ; nếu tự đặt lại hạn khi chuyển cho Minh, báo cáo sẽ che khuất tồn đọng trước đó.
4. **Đầu ra là biên bản và đề xuất, không phải thay đổi lịch:** người có quyền kiểm tra có thể hoàn thành W-310 mà không vượt quyền hủy lịch. Mọi thay đổi nguồn hoặc tiền sau này cần quyết định và bằng chứng riêng.

## 11. Khi công việc có liên quan viện phí hoặc bảo hiểm

Phân công chỉ thay đổi **ai xử lý việc**, không thay đổi **ai phải trả khoản nào**. Việc đối soát, duyệt điều chỉnh và thực hiện chi hoàn có thể cần các quyền và công việc riêng để không gom toàn bộ thẩm quyền vào người được giao kiểm tra.

Ví dụ độc lập, không cộng vào ca W-310:

- Một dịch vụ giả lập có phí 600.000 đồng: phần người bệnh 200.000 đồng đã thu; phần bảo hiểm 400.000 đồng đang ghi nhận phải thu và chưa nhận tiền.
- Giả định đã có quyết định hủy toàn bộ hợp lệ, không có phí hủy và chính sách của ca cho phép điều chỉnh toàn bộ nghĩa vụ.
- Công việc đối soát được giao cho nhân viên có quyền lập bảng, chưa có quyền phê duyệt hoặc chi hoàn.

Bảng đầu ra cần tách rõ:

| Bên/đối tượng | Trước điều chỉnh | Nội dung đề xuất sau quyết định hủy | Điều không được tự làm khi nhận việc |
|---|---|---|---|
| Người bệnh | Đã nộp 200.000 đồng | Đề xuất hoàn 200.000 đồng theo luồng duyệt và chi hoàn riêng | Đánh dấu đã hoàn khi mới lập bảng |
| Bảo hiểm | Phải thu 400.000 đồng, chưa thu tiền | Đề xuất giảm khoản phải thu 400.000 đồng | Ghi chi hoàn 400.000 đồng khi chưa có khoản thu |
| Phí dịch vụ | Phí gốc 600.000 đồng | Đề xuất điều chỉnh giảm 600.000 đồng với chứng từ tham chiếu | Xóa dòng phí gốc hoặc sửa lịch sử thu |

Kiểm tra: `200.000 + 400.000 = 600.000 đồng`. Số cần chi hoàn theo giả định là 200.000 đồng, không phải 600.000 đồng. Khoản giảm phải thu bảo hiểm không phải tiền mặt đã chi. Việc đối soát hoàn thành cũng chưa chứng minh các bút toán điều chỉnh hay khoản hoàn đã được thực hiện.

Nếu đổi người phụ trách từ nhóm A sang nhóm B, các số tiền, đối tượng trả và liên kết chứng từ vẫn giữ nguyên cho đến khi một thao tác tài chính có thẩm quyền thay đổi chúng. Cần bàn giao cả trạng thái phê duyệt và phần tiền chưa xử lý, không chỉ bàn giao tên công việc.

## 12. Nhật ký và bằng chứng trách nhiệm

Một trường `updatedBy` cuối cùng không đủ để biết ai đã nhận và ai bàn giao. Nhật ký cần cho phép dựng lại dòng thời gian, trong phạm vi lưu trữ và truy cập được quy định:

| Nội dung | Ví dụ cần trả lời |
|---|---|
| Ai, vai trò, phạm vi tại lúc thao tác | Lan nhận dưới vai trò nào ở CS-A? |
| Thao tác và kết quả | Nhận thành công hay bị từ chối? |
| Đối tượng và phiên bản | W-310 từ v5 sang v6, tham chiếu AP-901/AP-902 nào? |
| Trước và sau | Chủ cũ là Lan, chủ mới là Minh; nhóm có đổi không? |
| Lý do, căn cứ | Vì thay ca; HG-71 được ai tạo và ai nhận? |
| Thời điểm xảy ra và thời điểm ghi nhận | Có yêu cầu gửi chậm hoặc đồng bộ lại từ thiết bị không? |
| Tương quan | Lệnh, đề nghị bàn giao, sự kiện nguồn và thông báo nào thuộc cùng một chuyển tiếp? |
| Hạn và cảnh báo | Hạn nào đang có hiệu lực; đã cảnh báo cấp nào? |

Nhật ký trách nhiệm nghiệp vụ và nhật ký an ninh có mục đích liên quan nhưng khác nhau. Nhật ký nghiệp vụ giúp dựng lại ai chịu trách nhiệm ở từng giai đoạn; nhật ký an ninh ghi nhận các sự kiện như quyết định cho phép/từ chối truy cập. HL7 mô tả `AuditEvent` cho mục đích nhật ký an ninh, với việc hạn chế sửa/xóa để bảo vệ tính toàn vẹn. Không coi bảng lịch sử phân công đơn giản là đã đáp ứng mọi yêu cầu kiểm toán. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Quyền xem nhật ký cũng phải có phạm vi. Thông báo ngoài hàng đợi và màn hình tổng hợp chỉ nên hiển thị thông tin cần thiết, không đưa nội dung kết quả, giấy tờ định danh hoặc thông tin thanh toán chi tiết vào thông báo rộng rãi. Khi phát hiện ghi nhận sai, bổ sung bản ghi đính chính có liên kết thay vì xóa dấu vết của lần thay đổi cũ.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Hướng sửa |
|---|---|---|
| Dùng tên nhóm và tên người trong cùng một trường không phân loại | Không biết đó là hàng đợi hay người đang làm | Tách trách nhiệm nhóm, ứng viên và chủ cá nhân |
| Gửi thông báo xong coi là đã nhận | Công việc có tên người nhưng chưa ai nhận trách nhiệm | Chỉ ghi nhận sau chuyển tiếp nhận thành công |
| Đổi chủ ngay khi bấm bàn giao | Có thể mất người theo dõi khi người đích chưa nhận | Bàn giao hai bước hoặc ngoại lệ có ủy quyền rõ ràng |
| Thay ca tự đặt lại mọi thời hạn | Che giấu việc trễ và làm sai báo cáo | Giữ hạn gốc; gia hạn là quyết định riêng có lưu vết |
| Quá hạn tự đổi sang thất bại | Mất trạng thái đang xử lý và không rõ ai tiếp tục | Tách cờ quá hạn khỏi trạng thái thực hiện |
| Đã từng là chủ thì luôn được sửa | Người cũ ghi đè kết quả của người mới | Kiểm tra chủ hiện tại, quyền và phiên bản mỗi lần thay đổi |
| Gán việc đồng nghĩa cấp quyền mở hồ sơ | Dữ liệu bị lộ ngoài nhu cầu công việc | Kiểm tra truy cập riêng, hiển thị tối thiểu cần thiết |
| Xử lý hai lần do gửi lại | Trùng lịch sử nhận, thông báo hoặc thao tác tiếp theo | Chống lặp theo lệnh/sự kiện; phân biệt với cạnh tranh |
| Hủy công việc kéo theo hủy dịch vụ hoặc hoàn tiền | Thay đổi sai đối tượng và sai số tiền | Tách chuyển tiếp, thẩm quyền và chứng từ từng đối tượng |
| Chỉ báo cáo theo chủ cuối cùng | Người tiếp quản gánh toàn bộ thời gian trước đó | Dùng lịch sử các khoảng trách nhiệm và hạn gốc |

## Bài thực hành

Các bài sau độc lập với nhau; mọi dữ kiện là giả lập. Đầu ra có thể là bảng trạng thái hoặc bộ tiêu chí chấp nhận, không thực hiện phân công trên hệ thống thật.

### Bài 1. Nhóm đã có người chịu trách nhiệm chưa?

Một việc tại Q-DC-A được đề nghị cho Lan lúc 09:00, hạn nhận 09:05. Đến 09:06 Lan đã mở thông báo nhưng chưa bấm nhận, hệ thống chưa lưu lần nhận nào.

Hãy ghi: nhóm chịu trách nhiệm, chủ cá nhân, tình trạng hạn nhận và người cần được cảnh báo. Giải thích vì sao thông tin “đã xem” không đủ để chuyển sang đã nhận.

### Bài 2. Bàn giao nhưng người đích chưa nhận

Lan đang là chủ một việc, hạn hoàn thành 16:00. Lan tạo đề nghị bàn giao cho Minh lúc 15:00, Minh từ chối lúc 15:03 vì không có quyền với cơ sở liên quan.

Hãy xác định ai vẫn là chủ, điều gì cần ghi lại, liệu hạn 16:00 có thay đổi không và người giám sát cần làm gì nếu Lan không thể tiếp tục. Không đề xuất tự cấp quyền hoặc gán bắt buộc khi chưa có thẩm quyền.

### Bài 3. Hai lần bấm nhận khác bản chất

Một việc `W-BT3/v1` mở nhận tại Q-DC-A, chưa có chủ; Lan và Minh đều đủ quyền. Tình huống A: Lan nhận thành công, mất phản hồi rồi gửi lại cùng `commandId` và cùng nội dung trong thời gian giữ khóa. Tình huống B: Minh gửi một lệnh khác nhằm nhận cùng phiên bản v1 mà Lan vừa nhận.

Hãy phân loại xử lý lặp an toàn và xung đột đồng thời. Nêu lịch sử trách nhiệm được phép phát sinh cho mỗi tình huống.

### Bài 4. Đối soát không phải chi hoàn

Một dịch vụ có phí 600.000 đồng, người bệnh đã nộp 200.000 đồng, bảo hiểm còn phải trả 400.000 đồng nhưng chưa nộp. Quyết định hủy toàn bộ đã hợp lệ; ca giả định không có phí hủy và cho phép điều chỉnh toàn bộ nghĩa vụ. Nhân viên chỉ có quyền đối soát đã nộp bảng đầy đủ theo tiêu chí kết thúc việc lập bảng, nhưng người duyệt chưa phê chuẩn đề xuất tài chính và chưa có chứng từ chi.

Hãy lập bảng tách: trạng thái công việc đối soát, số tiền đề xuất hoàn cho người bệnh, khoản đề xuất giảm phải thu bảo hiểm, trạng thái hoàn tiền thực tế và quyền cần có cho bước tiếp theo. Viết thêm hai tiêu chí Given–When–Then: một cho hoàn thành việc lập bảng, một cho ngăn người lập bảng tự chi hoàn. Không cộng hai khoản thành tiền đã chi.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Nhóm chịu trách nhiệm vẫn là Q-DC-A; chủ cá nhân chưa có. Lúc 09:06 đã quá hạn nhận 1 phút so với 09:05. Cảnh báo người giám sát hàng đợi và điều phối viên; nhắc người được đề nghị theo cấu hình. “Đã xem” chỉ chứng minh thông báo được mở, không phải bằng chứng Lan chấp nhận trách nhiệm hay hệ thống đã lưu lần nhận hợp lệ.
2. **Bài 2:** Lan vẫn là chủ, Minh không có khoảng trách nhiệm mới. Ghi lần đề nghị 15:00, lần từ chối 15:03, người thao tác, lý do thiếu quyền, phiên bản và trạng thái đề nghị đã đóng. Hạn hoàn thành vẫn 16:00 vì từ chối bàn giao không phải quyết định gia hạn. Nếu Lan không tiếp tục được, giám sát có quyền thu hồi về nhóm có giám sát, chốt trách nhiệm cá nhân và công khai trạng thái chưa có người nhận, hoặc đề nghị người khác đủ điều kiện và chờ xác nhận; không âm thầm cấp thêm quyền cho Minh.
3. **Bài 3:** A là gửi lặp cùng ý định: trả lại kết quả Lan đã nhận, không tăng phiên bản thêm và không mở khoảng trách nhiệm thứ hai. B là cạnh tranh từ ý định khác trên phiên bản cũ: từ chối, yêu cầu Minh tải lại, không ghi đè chủ Lan. Sau cả hai tình huống chỉ có một khoảng trách nhiệm nhận thành công của Lan; nhật ký có thể ghi các lần gửi lặp hoặc bị từ chối nhưng không đếm chúng là những lần nhận mới. Nếu cùng khóa mà đổi nội dung thì không còn là A hợp lệ.
4. **Bài 4:** Bảng kết quả phải có: công việc lập bảng đã hoàn thành theo tiêu chí đầu ra; đề xuất hoàn người bệnh 200.000 đồng; đề xuất giảm phải thu bảo hiểm 400.000 đồng; đề xuất giảm phí tổng cộng 600.000 đồng; tiền hoàn thực tế 0 đồng, trạng thái chưa thực hiện. Bước tiếp cần người có quyền duyệt điều chỉnh và người có quyền chi hoàn theo luồng tách biệt, kèm chứng từ, vì người đối soát không sở hữu các quyền này.
   - **Given** bảng đối soát đủ dòng phí, từng bên và tham chiếu quyết định hủy, **When** nhân viên đối soát nộp bảng hợp lệ, **Then** kết thúc việc lập bảng nhưng đề xuất tài chính vẫn chờ duyệt, số đã chi hoàn vẫn bằng 0.
   - **Given** người lập bảng không có quyền chi hoàn, **When** họ yêu cầu ghi đã hoàn 200.000 đồng, **Then** từ chối, không tạo chứng từ chi hay đổi số đã hoàn, ghi lý do vào nhật ký. Giảm phải thu bảo hiểm 400.000 đồng không tạo dòng tiền hoàn vì chưa thu khoản đó.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một trường “người phụ trách” không đủ để biểu diễn đồng thời nhóm nhận việc, người được đề nghị và chủ cá nhân?
2. Một công việc đang làm, đang chờ nhận bàn giao và đã quá hạn cần được biểu diễn bằng những chiều trạng thái nào?
3. Nếu hai người hỗ trợ cùng đóng góp vào một việc, có nên ghi cả hai vào trường chủ cá nhân trong mô hình của bài không? Tại sao?
4. Vì sao giờ người dùng bấm nhận trên thiết bị và giờ hệ thống lưu thành công cần được phân biệt khi dựng lại trách nhiệm?
5. `Task.groupIdentifier` trong FHIR R4 có thể dùng làm mã hàng đợi nhóm nhân sự chỉ vì tên trường chứa “group” không?
6. Nếu nhân viên được giao kiểm tra quyền cung cấp bản sao kết quả, việc nhận công việc có cho họ quyền sửa hoặc chọn tùy ý phiên bản kết quả không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Ba thành phần biểu diễn ba cam kết khác nhau: nhóm theo dõi, người đang chờ xác nhận và người đã nhận trách nhiệm. Gộp chúng làm không thể phân biệt việc chưa có ai nhận với việc đang được làm, đặc biệt khi cần cảnh báo.
2. Lưu riêng trạng thái thực hiện là đang làm, trạng thái bàn giao là chờ nhận và tình trạng thời hạn là quá hạn. Ba chiều đồng thời đúng; không được đổi sang “quá hạn” rồi mất thông tin đang làm hoặc người chịu trách nhiệm.
3. Không. Mô hình giới hạn tối đa một chủ cá nhân cho mỗi việc mở; ghi người hỗ trợ riêng hoặc tách việc con có đầu ra độc lập. Nhờ đó khi cần phản hồi hoặc bàn giao vẫn xác định được một đầu mối chịu trách nhiệm.
4. Yêu cầu có thể gửi chậm hoặc bị từ chối; giờ bấm không chứng minh hệ thống đã chuyển chủ. Mốc chuyển tiếp được lưu thành công xác lập khoảng trách nhiệm trong mô hình này; vẫn giữ giờ yêu cầu và giờ ghi nhận để giải thích độ trễ.
5. Không. Trường này liên kết các công việc/yêu cầu được tạo cùng ngữ cảnh, không định danh nhóm nhân sự thực hiện. Hàng đợi, chủ hiện tại và lịch sử nhận cần được ánh xạ có chủ đích vào mô hình tích hợp đã chốt, không suy từ tên trường. [HL7 FHIR R4 Task definitions](https://hl7.org/fhir/R4/task-definitions.html).
6. Không. Quyền công việc, quyền dữ liệu và thẩm quyền phát hành/sửa kết quả là các kiểm tra riêng. Chỉ được dùng phiên bản và phạm vi đã được phép; nguồn thay đổi phải quay lại kiểm tra theo luồng nghiệp vụ, không sửa lineage để tiếp tục cho nhanh.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi việc mở có đúng một nhóm chính; dữ liệu tách người được đề nghị khỏi chủ cá nhân đã nhận, tối đa một chủ tại một thời điểm.
- [ ] Tên việc có hành động, đối tượng nguồn và đầu ra kiểm chứng được; hồ sơ, lịch, lượt, chỉ định và kết quả không dùng chung định danh.
- [ ] Đề nghị, nhận, bắt đầu và hoàn thành có điều kiện riêng; gửi/xem thông báo không tạo bằng chứng nhận thành công.
- [ ] Mỗi thay đổi trách nhiệm kiểm tra quyền công việc, quyền dữ liệu, phạm vi cơ sở, ca làm và phiên bản hiện hành.
- [ ] Bàn giao chờ nhận vẫn giữ chủ cũ; từ chối, hết hạn hoặc hết ca có nhánh xử lý và nhóm giám sát rõ ràng.
- [ ] Chuyển chủ và cập nhật các khoảng trách nhiệm được lưu nhất quán tại một mốc, không chồng lấn hoặc gán trách nhiệm chưa xác nhận.
- [ ] Hạn nhận, hạn hoàn thành và hạn nhận bàn giao tách riêng; đổi chủ/tạm dừng không âm thầm đổi hạn gốc, gia hạn có người duyệt và lý do.
- [ ] Kiểm thử nhận đồng thời và gửi lặp chứng minh chỉ có một chủ, một kết quả nhận hợp lệ; từ chối không sinh thêm khoảng trách nhiệm.
- [ ] Thay đổi phiên bản/hủy đối tượng nguồn dẫn tới đánh giá lại việc và đầu ra; kết thúc công việc không tự hủy lịch, sửa kết quả hoặc hoàn tiền.
- [ ] Với đối soát, phân biệt khoản đã thu, giảm phải thu, đề xuất hoàn và tiền đã hoàn; bàn giao không đổi bên thanh toán hay xóa chứng từ gốc.
- [ ] Nhật ký dựng lại được người thao tác, kết quả, trước/sau, phiên bản, lý do, giờ ghi nhận và tương quan lệnh; thông báo và quyền xem log giới hạn dữ liệu cần thiết.
- [ ] Ca thử dùng dữ liệu giả lập, điều phối chỉ dựa trên tiêu chí hành chính; không giao việc thật hoặc lựa chọn nhân sự theo tình trạng lâm sàng.

## Tóm tắt

Phân công có kiểm soát cần trả lời được sáu câu hỏi: việc gì, thuộc nhóm nào, ai đang là chủ, đã nhận chưa, khi nào phải xong và bằng chứng thay đổi ở đâu. Bàn giao phải có thời điểm trách nhiệm chuyển rõ ràng; quá hạn, quyền dữ liệu và nghĩa vụ thanh toán không được suy ra chỉ từ tên người phụ trách.

Khi tích hợp chuẩn trao đổi, cần chốt phiên bản và ánh xạ riêng. FHIR R4 `Task` theo dõi một hoạt động và tiến độ thực hiện, tách khỏi chi tiết của đối tượng được xử lý. Trường `owner` có tối đa một tham chiếu; mô hình hàng đợi, ứng viên, lịch sử nhận và bàn giao của bài cần thiết kế/ánh xạ cụ thể, không thể tự coi mọi trường nội bộ là trường FHIR. `groupIdentifier` liên kết các công việc/yêu cầu cùng ngữ cảnh, không phải mã nhóm nhân sự nhận việc. [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html), [Task: Detailed Descriptions](https://hl7.org/fhir/R4/task-definitions.html).

## Tài liệu tham khảo

Các nguồn chính thức dùng để đối chiếu khái niệm và cơ chế, không quy định các thời hạn giả lập hoặc ma trận quyền của ca học tập:

- [HL7 FHIR R4 Task](https://hl7.org/fhir/R4/task.html): ranh giới công việc và đối tượng được công việc tác động.
- [HL7 FHIR R4 Task definitions](https://hl7.org/fhir/R4/task-definitions.html): ý nghĩa `owner`, `focus`, `businessStatus` và `groupIdentifier`.
- [HL7 FHIR R4 RESTful API, Managing Resource Contention](https://hl7.org/fhir/R4/http.html#concurrency): cập nhật có kiểm tra phiên bản.
- [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html): nhật ký sự kiện phục vụ kiểm soát an ninh và tính toàn vẹn dấu vết.
