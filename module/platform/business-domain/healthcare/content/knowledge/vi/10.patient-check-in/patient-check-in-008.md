# Ghi nhận thiếu giấy tờ và danh sách cần bổ sung sau tiếp nhận

> **Trọng tâm bài học:** Biến ghi nhận thiếu giấy tờ thành từng mục yêu cầu có phạm vi, trạng thái tiếp nhận, kết quả xác minh và nhiệm vụ tiếp theo rõ ràng. **Nguyên tắc cốt lõi:** Chỉ yêu cầu đúng bên thực hiện phần việc còn thiếu, giữ dữ liệu tối thiểu và không dùng tồn đọng hành chính để tự động chặn luồng chăm sóc.

## Mục tiêu học tập

- Phân biệt trạng thái áp dụng, tiếp nhận bằng chứng, xác minh và vòng đời nhiệm vụ của cùng một mục yêu cầu.
- Lập danh sách bổ sung gắn đúng hồ sơ, lượt khám hoặc hồ sơ thanh toán, có người chịu trách nhiệm, hạn kèm múi giờ và kênh hợp lệ.
- Thiết kế chuyển giao từ nhiệm vụ cung cấp sang nhiệm vụ xác minh mà không nhắc người bệnh nộp lại khi cơ sở đã nhận.
- Kiểm chứng các nhánh nhận lặp, đổi phiên bản bằng chứng, quá hạn, thu hồi quyền kênh và chuyển ca bằng kết quả quan sát được.
- Tính riêng số việc chờ người bệnh và chờ nội bộ; kiểm tra quyền truy cập, dấu vết và sự độc lập của luồng chăm sóc, thanh toán, chỉ định, kết quả.

## 1. Tiếp nhận được người bệnh không có nghĩa hồ sơ hành chính đã đủ

Tại quầy tiếp nhận, một người bệnh có thể đã được mở lượt khám nhưng chưa cung cấp đủ thông tin phục vụ một thủ tục hành chính hoặc đối chiếu bên thanh toán. Vấn đề cần quản lý không phải là một ghi chú chung “thiếu hồ sơ”, mà là từng yêu cầu cụ thể: yêu cầu nào còn áp dụng, người bệnh đã xuất trình/nộp hay chưa, bộ phận nào chưa xác minh, ai xử lý tiếp và khi nào cần xem lại.

Bài học tập trung vào thiết kế sổ theo dõi thiếu giấy tờ, danh sách bổ sung và bàn giao sau tiếp nhận trong vận hành cơ sở y tế. Không bàn về chẩn đoán, điều trị hay xác định điều kiện chuyên môn để chăm sóc người bệnh.

**Toàn bộ mã, giấy tờ, thời điểm, giá trị tiền và quy tắc trong bài đều giả lập.** Cơ sở thực hành được gọi là CS-MÔ-PHỎNG; bộ quy tắc hành chính `QT-BS-03/v1` chỉ dùng để kiểm chứng thiết kế, không đại diện yêu cầu pháp luật, chính sách bảo hiểm hoặc thủ tục thật của bất kỳ cơ sở nào.

Ba nguyên tắc xuyên suốt:

- Ghi nhận trạng thái và bằng chứng tối thiểu; không mặc định chụp, sao lưu hoặc nhập lại toàn bộ nội dung giấy tờ.
- “Chưa nộp” khác “đã nhận, chưa xác minh”. Việc nội bộ chưa làm xong không được biến thành nghĩa vụ người bệnh nộp lại.
- Hàng đợi bổ sung hành chính phải tách khỏi luồng chăm sóc. Không tự khóa lượt khám, hủy lịch, dừng chỉ định hoặc trì hoãn chuyển đến nhân viên chuyên môn chỉ vì còn một mục hành chính mở. Vấn đề cần xác nhận danh tính an toàn được chuyển người có thẩm quyền theo quy trình riêng, không được xử lý bằng cách bỏ qua kiểm tra danh tính.

## 2. Xác định đúng đối tượng mà yêu cầu bổ sung thuộc về

Một giấy tờ có thể liên quan đến nhiều hoạt động, nhưng không vì thế mà mọi hoạt động được phép dùng chung trạng thái của nó.

| Đối tượng | Vai trò trong tiếp nhận | Quan hệ với danh sách bổ sung |
|---|---|---|
| Hồ sơ người bệnh `HS-028` | Định danh người bệnh trong hệ thống giả lập | Là chủ thể liên quan; không đồng nhất với một lần đến cơ sở |
| Lịch hẹn `LH-084` | Giữ một khung thời gian hoặc nguồn lực | Có thể giúp tìm đúng lần đến; đổi lịch không tự đóng nghĩa vụ còn tồn tại |
| Lượt khám `LK-207` | Ghi nhận lần tiếp nhận và hoạt động của lần đến đó | Là phạm vi của yêu cầu hành chính phát sinh cho lượt này |
| Chỉ định dịch vụ `CD-031` | Một yêu cầu thực hiện dịch vụ riêng | Không được tạo, hủy hoặc đổi trạng thái chỉ vì nhân viên đóng nhiệm vụ bổ sung |
| Kết quả `KQ-019/v1` | Sản phẩm của hoạt động dịch vụ, có phiên bản khi điều chỉnh | Không phải “giấy tờ thiếu” để nhân viên tiếp nhận sửa trực tiếp |
| Hồ sơ đối chiếu bên thanh toán `TT-055` | Tập hợp thông tin phục vụ phân bổ, đối chiếu chi phí | Yêu cầu chứng từ của bên thanh toán có thể thuộc hồ sơ này và liên kết đến lượt khám |
| Mục yêu cầu `YC-02` | Một điều cần đáp ứng trong phạm vi xác định | Chứa loại giấy tờ, mục đích, căn cứ quy tắc giả lập và trạng thái |
| Nhiệm vụ `NV-02A` | Việc một người hoặc nhóm phải thực hiện | Có người chịu trách nhiệm, hạn xử lý, kênh và điều kiện hoàn tất |

Ví dụ, thông tin nhận diện đã được đối chiếu trong hồ sơ không tự chứng minh một chứng từ của bên thanh toán áp dụng cho `LK-207`. Ngược lại, không được yêu cầu người bệnh nộp lại giấy tờ còn dùng được chỉ vì tạo một lịch hẹn mới. Việc tái sử dụng phải kiểm tra đúng chủ thể, mục đích, phạm vi, thời hạn áp dụng và quyền truy cập.

**Đơn vị quản lý nên là một mục yêu cầu**, không phải một dòng người bệnh. Với mỗi mục, trả lời được: “Cần điều gì, cho việc gì, đang thiếu ở bước nào?”. Một nhiệm vụ bổ sung có thể yêu cầu người bệnh cung cấp; một nhiệm vụ khác của cùng mục có thể yêu cầu nhân viên nội bộ xác minh. Không gộp hai việc này thành “đang chờ người bệnh”.

## 3. Danh mục yêu cầu có phạm vi và phiên bản

Trong `QT-BS-03/v1`, mỗi loại yêu cầu được cấu hình với các thuộc tính sau:

| Thuộc tính | Câu hỏi cần làm rõ | Ví dụ hoàn toàn giả lập |
|---|---|---|
| Loại yêu cầu | Cần xác nhận thông tin gì? | Mã chương trình bên thanh toán |
| Mục đích | Cần cho quyết định nghiệp vụ nào? | Gửi hồ sơ đối chiếu `TT-055` |
| Điều kiện áp dụng | Khi nào mới cần mục này? | Chỉ khi lượt khám có đề nghị dùng chương trình `CT-A` |
| Cách đáp ứng được chấp nhận | Xuất trình là đủ hay thực sự phải lưu bản? | Nhân viên được phân quyền đối chiếu thông tin qua cổng được cấu hình |
| Bằng chứng tối thiểu | Cần giữ lại điều gì để giải trình? | Kết quả đối chiếu, người thực hiện, thời điểm và tham chiếu nội bộ |
| Người xác minh | Ai được quyết định đạt hay cần làm lại? | Chuyên viên đối chiếu thanh toán |
| Hạn và cơ chế ngoại lệ | Khi nào xem lại, ai được gia hạn? | Hạn giả lập ghi trong nhiệm vụ; trưởng ca duyệt thay đổi |
| Tác động được phép | Chỉ thủ tục nào phải chờ? | Chưa gửi hồ sơ đối chiếu cuối cùng; không khóa luồng chăm sóc |

Mỗi mục phát sinh lưu mã và phiên bản quy tắc đã áp dụng. Không chỉ lưu chữ “bắt buộc”: một yêu cầu có thể bắt buộc cho việc gửi hồ sơ thanh toán nhưng không phải điều kiện để người bệnh được tiếp nhận chăm sóc.

Nếu chưa xác định được điều kiện áp dụng, dùng trạng thái **cần làm rõ áp dụng** và giao nhiệm vụ cho người phụ trách nội bộ. Không tự suy ra rằng “chưa biết” đồng nghĩa “người bệnh phải nộp tất cả”. Nếu phát hiện yêu cầu không áp dụng, kết thúc mục bằng quyết định có người, thời điểm và lý do; không đánh dấu “đã nhận” một giấy tờ chưa từng được cung cấp.

Thay đổi quy tắc không được âm thầm sửa lịch sử. Khi chuyển từ `v1` sang `v2`, người có thẩm quyền quyết định có áp dụng lại cho các mục đang mở hay không; hệ thống ghi nhận quyết định, không tự tạo hàng loạt tin yêu cầu nộp thêm.

## 4. Tách ba lớp trạng thái

### 4.1. Trạng thái áp dụng

- `CAN_LAM_RO`: chưa đủ thông tin để kết luận yêu cầu có áp dụng.
- `AP_DUNG`: đã xác định mục đích và phạm vi cần đáp ứng.
- `KHONG_AP_DUNG`: có quyết định xác nhận không thuộc trường hợp cần yêu cầu.
- `DUOC_MIEN`: có quyết định ngoại lệ theo quy tắc mô phỏng, kèm người có thẩm quyền và phạm vi. Được miễn không có nghĩa đã nộp.

### 4.2. Trạng thái tiếp nhận bằng chứng

- `CHUA_CUNG_CAP`: chưa ghi nhận xuất trình hoặc tiếp nhận bằng chứng đáp ứng mục này.
- `DA_XUAT_TRINH`: đã xuất trình để đối chiếu tại quầy; có thể không giữ bản sao.
- `DA_NHAN`: đã tiếp nhận bằng chứng theo phương thức được phép, ví dụ tham chiếu hồ sơ điện tử hoặc tệp trong kho được kiểm soát.

“Có tệp tải lên” không tự chứng minh tệp thuộc đúng người bệnh, đúng loại yêu cầu hoặc đọc được. Đây mới là sự kiện tiếp nhận. Ngược lại, `DA_XUAT_TRINH` có thể đủ để hoàn tất nếu quy tắc giả lập chỉ yêu cầu đối chiếu tại quầy và người có quyền đã xác minh đạt. Không ép lưu ảnh để chuyển sang `DA_NHAN` cho đẹp số liệu.

### 4.3. Trạng thái xác minh

- `CHUA_BAT_DAU`: chưa được người có thẩm quyền kiểm tra.
- `CHO_XAC_MINH`: đã vào hàng đợi xác minh nội bộ.
- `DAT`: bằng chứng đáp ứng đúng yêu cầu và phạm vi đã ghi nhận.
- `CAN_BO_SUNG_LAI`: bằng chứng đã nhận nhưng thiếu hoặc không đáp ứng điểm kiểm tra cụ thể.
- `CAN_LAM_RO`: chưa thể kết luận; giao người xử lý nội bộ trước khi yêu cầu người bệnh làm thêm.

Chỉ dùng `DAT` khi có bằng chứng theo cách được chấp nhận và đã được người có quyền xác minh. Với `KHONG_AP_DUNG` hoặc `DUOC_MIEN`, kết thúc mục theo quyết định tương ứng, không chuyển xác minh sang `DAT` và không tạo bằng chứng giả.

| Tình huống tại quầy | Tiếp nhận bằng chứng | Xác minh | Việc tiếp theo |
|---|---|---|---|
| Người bệnh chưa cung cấp mã cần cho chương trình giả lập | `CHUA_CUNG_CAP` | `CHUA_BAT_DAU` | Tạo nhiệm vụ cung cấp, có người nội bộ theo dõi |
| Đã nộp chứng từ đúng kênh nhưng nhân viên chưa xem | `DA_NHAN` | `CHO_XAC_MINH` | Giao hàng đợi nội bộ; không nhắc nộp lại |
| Đã xuất trình; người có quyền xác nhận đạt và không cần giữ bản | `DA_XUAT_TRINH` | `DAT` | Kết thúc yêu cầu, lưu dấu đối chiếu tối thiểu |
| Đã nhận tệp nhưng không đọc được phần thông tin cần kiểm tra | `DA_NHAN` | `CAN_BO_SUNG_LAI` | Nêu đúng phần cần thay thế và kênh gửi an toàn |
| Đã nhận nhưng chưa rõ có áp dụng cho lượt này | `DA_NHAN` | `CAN_LAM_RO` | Kiểm tra nội bộ; không kết luận người bệnh thiếu giấy tờ |

### 4.4. Nhiệm vụ và thời hạn không phải trạng thái giấy tờ

Nhiệm vụ có vòng đời riêng: mở, đang xử lý, hoàn tất, hủy có lý do. `QUA_HAN` là cờ tính từ hạn hiện tại và thời điểm xem xét của nhiệm vụ chưa kết thúc, không phải bằng chứng giấy tờ vô hiệu. Một mục đã nhận có thể quá hạn xác minh vì bộ phận nội bộ chậm; báo cáo phải thể hiện đúng điều đó.

Nút “hoàn tất nhiệm vụ liên hệ” chỉ xác nhận việc liên hệ đã xong, không tự đổi yêu cầu sang `DAT`. Chỉ đóng mục yêu cầu khi kết quả xác minh đạt, hoặc có quyết định không áp dụng/miễn hợp lệ. Nếu hết hạn mà chưa giải quyết, chuyển cấp xử lý; không tự biến thành “người bệnh tự trả toàn bộ” hoặc “không được chăm sóc”.

## 5. Dữ liệu cần ghi và dữ liệu không nên thu thêm

### 5.1. Mô hình ghi nhận tối thiểu

| Nhóm | Dữ liệu cần thiết | Lưu ý giới hạn |
|---|---|---|
| Liên kết | Mã mục, mã hồ sơ người bệnh, phạm vi lượt khám hoặc hồ sơ thanh toán | Dùng tham chiếu; không sao chép cả hồ sơ vào mục bổ sung |
| Yêu cầu | Mã loại, mục đích, phiên bản quy tắc, trạng thái áp dụng | Không nhập yêu cầu mơ hồ “nộp đủ hồ sơ” |
| Bằng chứng | Trạng thái tiếp nhận, thời điểm, phương thức, người nhận, tham chiếu phiên bản nếu có | Không bắt buộc có tệp khi chỉ cần xuất trình |
| Xác minh | Kết quả, mã lý do, người xác minh, thời điểm, bằng chứng được kiểm tra | Kết quả luôn gắn với đúng phiên bản bằng chứng |
| Nhiệm vụ | Loại việc, người/nhóm chịu trách nhiệm, người cần hành động, hạn, kênh hợp lệ, điều kiện hoàn tất | Không giao chung cho “bệnh nhân” rồi bỏ trống người nội bộ theo dõi |
| Dấu vết | Sự kiện tạo, sửa, đổi hạn, chuyển người, xác minh, đóng/mở lại | Ghi ai, lúc nào, thay đổi gì, vì sao; không chép toàn bộ giấy tờ vào nhật ký |

Không cần lưu toàn bộ số giấy tờ, địa chỉ, ảnh hai mặt hoặc nội dung ngoài mục đích chỉ để chứng minh đã kiểm tra. Nếu nghiệp vụ thực sự yêu cầu lưu bản, phải được người phụ trách xác định mục đích, quyền xem, phạm vi, cách bảo quản và thời hạn lưu thích hợp trước khi triển khai. Bài này không quy định một thời hạn pháp lý chung.

Một tham chiếu tài liệu cũng là dữ liệu cần bảo vệ: không đưa đường dẫn công khai hoặc liên kết tải không kiểm soát vào bảng công việc. Người mở tham chiếu vẫn phải được kiểm tra quyền tại thời điểm truy cập. Danh sách công việc chỉ hiện loại yêu cầu và trạng thái cần xử lý, không mặc định hiện bản giấy tờ.

### 5.2. Ví dụ bản ghi nghiệp vụ, không phải tài nguyên FHIR

```json
{
  "requirementId": "YC-02",
  "personRef": "HS-028",
  "scopeRef": "TT-055",
  "encounterRef": "LK-207",
  "requirementType": "MA_CHUONG_TRINH_THANH_TOAN",
  "ruleVersion": "QT-BS-03/v1",
  "applicability": "AP_DUNG",
  "submissionState": "CHUA_CUNG_CAP",
  "verificationState": "CHUA_BAT_DAU",
  "evidenceRef": null,
  "followUp": {
    "taskId": "NV-02A",
    "ownerStaffRef": "NV-TN-04",
    "requiredActorRef": "HS-028",
    "dueAt": "2027-04-16T16:00:00+07:00",
    "channelRef": "KENH-CONG-028",
    "contactPermissionRef": "QUYEN-LH-028/v1",
    "completionRule": "GHI_NHAN_CUNG_CAP_VA_CHUYEN_CHO_XAC_MINH"
  },
  "revision": 1
}
```

Các mã trên không chứa thông tin thật. `KENH-CONG-028` là tham chiếu đến kênh cổng người bệnh đã được xác nhận trong tình huống mô phỏng; không phải số điện thoại hoặc liên kết công khai. Không sao chép danh sách người nhận, mật khẩu hay mã truy cập vào ghi chú nhiệm vụ.

## 6. Từ phát hiện thiếu đến danh sách có thể hành động

### Bước 1. Tìm đúng người bệnh và đúng lần tiếp nhận

Tra cứu theo quy trình định danh đã được cơ sở phê duyệt; liên kết lịch hẹn và lượt khám hiện hữu. Nếu cùng `LH-084` xuất hiện hai lần do bấm lại thao tác, không tạo thêm `LK-208` chỉ để có một nơi ghi giấy tờ thiếu. Nếu nghi hai hồ sơ là một người, gửi quy trình rà soát hồ sơ trùng có người phê duyệt và lưu vết, không tự gộp để đóng danh sách.

### Bước 2. Đối chiếu từng yêu cầu đang áp dụng

Kiểm tra bằng chứng đang có trong phạm vi được phép trước khi hỏi lại. Ghi đúng “chưa cung cấp”, “đã nhận, chờ xác minh” hay “cần làm rõ”. Một mục không có bằng chứng vì không áp dụng không được tính vào số giấy tờ người bệnh còn nợ.

### Bước 3. Tạo đúng loại nhiệm vụ

- Chưa cung cấp: nhiệm vụ đề nghị bổ sung, có nhân viên theo dõi nội bộ.
- Đã nhận, chưa xác minh: nhiệm vụ kiểm tra cho bộ phận có quyền.
- Cần bổ sung lại: nhiệm vụ có lý do cụ thể, liên kết phiên bản đã kiểm tra; không yêu cầu nộp lại toàn bộ khi chỉ thiếu một thông tin có thể bổ sung riêng.
- Chưa rõ áp dụng hoặc nghi liên kết sai người: nhiệm vụ làm rõ nội bộ, hạn chế xem bằng chứng và chuyển người có thẩm quyền.

Mỗi nhiệm vụ phải có người hoặc nhóm nhận trách nhiệm thực tế, hạn có múi giờ, kênh phù hợp và kết quả mong đợi. Nếu giao cho nhóm, phải xác định người trực chịu trách nhiệm nhận việc và cơ chế chuyển người khi hết ca.

### Bước 4. Kiểm tra kênh trước khi giao việc ra ngoài

Kênh hợp lệ trong tình huống mô phỏng phải đáp ứng: đã xác nhận người nhận hoặc người đại diện trong đúng phạm vi, có quyền sử dụng kênh cho mục đích này, phù hợp loại nội dung và cho phép phản hồi/nộp qua cách được kiểm soát. Một số điện thoại có trong hồ sơ không tự đủ để gửi mọi giấy tờ nhạy cảm.

Nếu chưa có kênh hợp lệ, vẫn ghi nhận mục và tạo nhiệm vụ nội bộ “xác nhận phương thức bổ sung”, có người phụ trách và hạn. Không tự gửi qua số của người đi cùng, tài khoản nhắn tin cá nhân của nhân viên hoặc hộp thư không được duyệt. Không đánh dấu “đã thông báo” khi chưa có bằng chứng giao tiếp tương ứng.

### Bước 5. Bàn giao rõ với người bệnh và giữa các bộ phận

Danh sách người bệnh được xem chỉ gồm mục thuộc phạm vi họ được phép biết: cần bổ sung điều gì, vì sao ở mức hành chính phù hợp, thời hạn đã thống nhất, cách bổ sung và đầu mối hỗ trợ. Những mục đang chờ nội bộ xác minh nên ghi rõ “đã nhận, cơ sở đang kiểm tra; hiện chưa cần nộp lại”.

Bàn giao nội bộ phải chỉ ra ai đang giữ trách nhiệm, nhiệm vụ nào gần hạn, kênh nào dùng được và điều gì đang chờ. Không chỉ chuyển một ảnh chụp màn hình chứa toàn bộ giấy tờ cho ca sau.

### Bước 6. Tiếp nhận bổ sung, xác minh và kết thúc đúng lớp

Khi có bằng chứng mới, ghi nhận phiên bản, nguồn và thời điểm; hoàn tất nhiệm vụ cung cấp nếu đáp ứng điều kiện tiếp nhận, rồi mở hoặc cập nhật nhiệm vụ xác minh. Sau xác minh, người có quyền quyết định đạt, cần bổ sung lại hay cần làm rõ. Chỉ những nhiệm vụ còn liên quan mới được tiếp tục nhắc.

```mermaid
flowchart TD
    A[Phát hiện mục cần đối chiếu] --> B{Đã rõ phạm vi áp dụng?}
    B -->|Chưa| C[Giao người nội bộ làm rõ]
    B -->|Có| D{Đã xuất trình hoặc nhận?}
    D -->|Chưa| E[Lập nhiệm vụ bổ sung có người, hạn, kênh hợp lệ]
    D -->|Có| F[Chuyển nhiệm vụ xác minh nội bộ]
    E --> G[Ghi nhận bằng chứng theo cách được phép]
    G --> F
    F --> H{Kết quả xác minh}
    H -->|Đạt| I[Kết thúc mục và dừng nhắc liên quan]
    H -->|Cần bổ sung lại| E
    H -->|Chưa rõ| C
    C --> J{Quyết định áp dụng}
    J -->|Áp dụng| D
    J -->|Không áp dụng hoặc được miễn| K[Kết thúc có quyết định, không giả lập đã nộp]
    A -. Theo luồng độc lập .-> L[Tiếp nhận và bàn giao chăm sóc theo quy trình có thẩm quyền]
```

Sơ đồ thể hiện xử lý hành chính, không mô tả phân loại tình trạng sức khỏe. Mũi tên đến luồng chăm sóc nhắc rằng một việc bổ sung còn mở không phải lệnh chặn chăm sóc.

## 7. Sản phẩm mẫu: danh sách bổ sung đầu-cuối tại CS-MÔ-PHỎNG

### 7.1. Dữ kiện đầu vào và quy tắc giả lập

Ngày 16/04/2027, múi giờ `+07:00`, hồ sơ `HS-028` có lịch hẹn `LH-084`; nhân viên mở lượt khám duy nhất `LK-207`. Hồ sơ thanh toán liên quan là `TT-055`. Không có dữ liệu người thật hoặc yêu cầu pháp lý thật.

`QT-BS-03/v1` quy định cho tình huống này:

- `YC-01`: đối chiếu thông tin nhận diện tại quầy. Người có quyền được ghi nhận đạt mà không giữ ảnh.
- `YC-02`: mã chương trình thanh toán giả lập `CT-A` còn thiếu. Mục này chỉ phục vụ đối chiếu `TT-055`.
- `YC-03`: một xác nhận hành chính của chương trình đã nhận qua kênh được phép; cần chuyên viên kiểm tra. Đây không phải giấy tờ y khoa.
- Hạn cung cấp `YC-02` được thống nhất là 16:00 ngày 16/04/2027. Hạn kiểm tra `YC-03` của bộ phận nội bộ là 11:00 cùng ngày. Đây là cam kết vận hành giả lập, không phải hạn chung của ngành y tế.
- Người bệnh đã xác nhận kênh cổng `KENH-CONG-028` cho việc bổ sung hành chính; quyền sử dụng còn hiệu lực. Không gửi ảnh chứng từ trong thông báo nhắc.

### 7.2. Danh sách lúc 08:40

| Mục | Tiếp nhận và xác minh | Nhiệm vụ | Người chịu trách nhiệm nội bộ | Hạn và kênh |
|---|---|---|---|---|
| `YC-01` | Đã xuất trình, `DAT` bởi `NV-TN-04` | Không có nhiệm vụ mở | Người đối chiếu được ghi trong lịch sử | Không tạo hạn bổ sung, không lưu ảnh |
| `YC-02` | `CHUA_CUNG_CAP`, `CHUA_BAT_DAU` | `NV-02A`: nhận mã chương trình | `NV-TN-04`; người bệnh là bên cần cung cấp | 16:00 ngày 16/04, `KENH-CONG-028` |
| `YC-03` | `DA_NHAN`, `CHO_XAC_MINH` | `NV-03A`: kiểm tra xác nhận đã nhận | `NV-DC-02` thuộc nhóm đối chiếu | 11:00 ngày 16/04, hàng đợi nội bộ được phân quyền |

Danh sách hành động gửi cho người bệnh chỉ yêu cầu `YC-02`. Với `YC-03`, thông tin hiển thị là “đã nhận, đang kiểm tra”, không phải “còn thiếu một giấy tờ”. Bộ phận tiếp nhận bàn giao `LK-207` theo luồng chăm sóc đang áp dụng, không chờ hai nhiệm vụ này hoàn tất.

### 7.3. Nhật ký diễn tiến

| Thời điểm giả lập | Sự kiện | Cập nhật đúng |
|---|---|---|
| 08:40 | Nhân viên hoàn tất ghi nhận ba mục | Một lượt khám, hai nhiệm vụ mở nhưng chỉ một việc người bệnh cần cung cấp |
| 09:20 | Người bệnh bổ sung mã cho `YC-02` qua cổng hợp lệ | Chuyển `DA_NHAN/CHO_XAC_MINH`, hoàn tất `NV-02A`, mở `NV-02B` cho `NV-DC-02`, hạn nội bộ 12:00 cùng ngày |
| 09:21 | Cổng gửi lặp sự kiện 09:20 do thử lại kết nối | Nhận diện cùng mã sự kiện, không tạo bằng chứng hoặc nhiệm vụ thứ hai |
| 09:30 | Chuyên viên xác minh `YC-02` đạt | Lưu người, lúc kiểm tra, tham chiếu bằng chứng; đóng `NV-02B`; dừng nhắc cung cấp mã |
| 10:10 | Chuyên viên thấy `YC-03` đã đủ thông tin cần kiểm tra | Ghi `DAT`, đóng `NV-03A`; không yêu cầu người bệnh tải lại bản cũ |
| 10:15 | Làm mới bảng công việc | Không còn mục phải bổ sung trong phạm vi ba yêu cầu; không tự thay đổi chỉ định hoặc kết quả |

Tại 09:25, hệ thống phải hiển thị **0 việc đang chờ người bệnh cung cấp, 2 việc đang chờ nội bộ xác minh**. Nếu hệ thống chỉ đếm hai mục chưa `DAT` rồi nhắn “bạn còn thiếu hai giấy tờ”, thiết kế đã gán sai trách nhiệm.

### 7.4. Phân biệt quyền lợi dự kiến và trách nhiệm thanh toán cuối cùng

Giả sử riêng hồ sơ `TT-055` có tổng chi phí dự kiến 1.000.000 đồng. Theo dữ kiện mô phỏng, phần dự kiến người bệnh chịu là 300.000 đồng và phần đề nghị chương trình chịu là 700.000 đồng. Hai số cộng đúng tổng dự kiến, nhưng phần 700.000 đồng vẫn là **chờ đối chiếu**, không phải đã được bên thanh toán chấp nhận hoặc đã thu tiền.

Thiếu `YC-02` không tự đổi 700.000 đồng sang khoản người bệnh phải trả. Khi `YC-02` đạt, hệ thống chỉ cho phép bước đối chiếu tiếp theo theo quy tắc mô phỏng; không tự ghi nhận đã thu 700.000 đồng. Đơn vị có quyền xử lý thanh toán phải ghi quyết định phân bổ cuối cùng và thông tin đã trao đổi theo quy trình được duyệt. Mọi khoản đã thu, hoàn hoặc điều chỉnh được quản lý bằng chứng từ riêng.

Nếu một dịch vụ đã thu tiền sau đó bị hủy, nhiệm vụ bổ sung giấy tờ không thay thế yêu cầu hủy dịch vụ và hoàn tiền; không sửa tổng thu để làm hồ sơ trông như đã đủ. Nếu xuất hiện kết quả điều chỉnh `KQ-019/v2`, nhân viên tiếp nhận không ghi đè `v1` hoặc đưa bản kết quả vào hồ sơ hành chính không cần thiết. Chỉ liên kết phiên bản khi thực sự cần cho mục đích được phép và giữ chuỗi điều chỉnh trong quy trình kết quả.

### 7.5. Ba quyết định thiết kế và lý do

1. **Tách mục yêu cầu khỏi nhiệm vụ:** `YC-02` tồn tại xuyên suốt, còn `NV-02A` và `NV-02B` có chủ, hạn và điều kiện đóng khác nhau. Nhờ vậy mốc 09:20 chuyển trách nhiệm sang nội bộ mà không làm mất dấu người bệnh đã cung cấp.
2. **Tách bằng chứng khỏi quyết định xác minh:** `YC-01` được đối chiếu đạt mà không lưu ảnh; `YC-03` có bằng chứng nhưng còn chờ kiểm tra. Thiết kế không ép thu thập thêm dữ liệu và không suy từ việc tải tệp thành đáp ứng yêu cầu.
3. **Tách ảnh hưởng hành chính khỏi đối tượng khác:** yêu cầu của `TT-055` chỉ chi phối bước đối chiếu được quy định. Quyết định thanh toán, bàn giao chăm sóc của `LK-207`, chỉ định và phiên bản kết quả giữ vòng đời riêng để tránh tác động dây chuyền ngoài thẩm quyền.

### 7.6. Bộ tiêu chí nghiệm thu của sản phẩm mẫu

Bảng sau cùng bản ghi mục 5.2, danh sách 08:40 và nhật ký mục 7.3 tạo thành bộ đầu ra kiểm chứng được; không phải cấu hình bắt buộc cho cơ sở thật.

| Mã | Given: điều kiện đầu vào | When: thao tác | Then: đầu ra phải quan sát được |
|---|---|---|---|
| AC-01 | Đúng `HS-028/LH-084/LK-207`, ba mục như bảng 08:40 | Lập danh sách cần cung cấp | Chỉ `YC-02` yêu cầu người bệnh hành động; `YC-03` ở hàng đợi của `NV-DC-02`; không tạo lượt khám thứ hai |
| AC-02 | `YC-02` đang chờ cung cấp, kênh và quyền còn hiệu lực | Ghi nhận sự kiện bổ sung lúc 09:20 | Lưu tham chiếu bằng chứng đúng mục; đóng `NV-02A`; mở `NV-02B` cho `NV-DC-02`, hạn 12:00 `+07:00`; hiện `DA_NHAN/CHO_XAC_MINH` |
| AC-03 | Sự kiện 09:20 đã xử lý, `NV-02B` còn mở | Nhận lại cùng mã sự kiện lúc 09:21 | Không nhân đôi bằng chứng, mục hoặc nhiệm vụ; thông báo “chưa cung cấp” đã xếp lịch phải bị chặn khi kiểm tra lại trước gửi |
| AC-04 | Hai nhiệm vụ xác minh có kết quả đạt của đúng người có quyền lúc 09:30 và 10:10 | Làm mới lúc 10:15 | Không còn nhiệm vụ mở trong ba yêu cầu; còn đủ lịch sử tiếp nhận và xác minh; không tự ghi nhận đã thu 700.000 đồng |
| AC-05 | Nhánh độc lập: quyền `KENH-CONG-028` bị rút lúc 09:00, `YC-02` vẫn chưa cung cấp | Tác vụ nhắc lúc 09:05 kiểm tra lại quyền | Không gửi ra kênh cũ; tạo việc xác nhận kênh cho `NV-TN-04`, hạn giả lập 10:00 cùng ngày; vẫn bàn giao chăm sóc theo quy trình có thẩm quyền |

AC-05 là nhánh thay thế để kiểm thử, không cộng vào nhật ký hoàn tất của luồng chính. Khi kiểm thử quyền xem, tài khoản chỉ quản lý hàng đợi nhìn thấy loại việc, hạn và chủ nhiệm vụ nhưng không mở được nội dung bằng chứng; việc từ chối được ghi nhận theo cơ chế kiểm soát truy cập.

## 8. Xử lý các nhánh dễ gây sai trách nhiệm

### 8.1. Bằng chứng mới không tự thừa kế kết quả cũ

Nếu bằng chứng `BC-03/v1` bị thay thế bằng `BC-03/v2`, quyết định xác minh `v1` vẫn nằm trong lịch sử. Phiên bản mới phải được đánh giá theo phạm vi thay đổi; không sao chép tự động dấu đạt. Nếu `v1` bị xác định không còn dùng được, trạng thái hiện tại phải thể hiện cần xác minh lại, không tiếp tục dùng dấu đạt của bản bị rút. Hệ thống chỉ nhắc bổ sung sau khi người có thẩm quyền xác định thực sự cần người bệnh hành động.

### 8.2. Đã nộp nhưng danh sách chưa cập nhật

Người bệnh báo đã gửi không nên bị yêu cầu gửi lại ngay. Nhân viên kiểm tra kênh tiếp nhận được phép, thời điểm, mã tiếp nhận và phạm vi liên kết. Nếu tìm thấy, cập nhật đúng mục; nếu chưa tìm thấy, ghi “đang tra soát việc tiếp nhận” và giao nội bộ, không gán chắc chắn người bệnh chưa nộp. Nếu có khả năng gắn nhầm người, giới hạn truy cập và chuyển quy trình xử lý sai liên kết, không sao chép tài liệu từ hồ sơ khác để đối phó.

### 8.3. Quá hạn hoặc chưa có kênh hợp lệ

Đến hạn mà mục chưa xong, chuyển người phụ trách xem xét lý do, điều chỉnh kế hoạch hoặc xin quyết định ngoại lệ. Đổi hạn phải giữ hạn cũ, hạn mới, người duyệt và lý do; không xóa lịch sử quá hạn bằng cách sửa lùi ngày tạo.

Khi kênh lỗi, ghi kết quả “không giao được”, không coi là người bệnh đã được thông báo. Khi quyền dùng kênh bị rút hoặc đại diện không còn được phép, dừng gửi tiếp và giao nhiệm vụ nội bộ xác nhận phương thức phù hợp. Không đổi sang kênh rộng hơn chỉ để đạt chỉ tiêu gửi thành công.

### 8.4. Chuyển ca và thiếu người nhận việc

Không để nhiệm vụ hết ca rơi vào danh sách không có người quản lý. Người bàn giao xác định người trực nhận, thời điểm nhận và các hạn gần nhất. Nếu nhóm nhận chưa có người nhận trách nhiệm, chuyển trưởng ca xử lý phân công; không hiện “đã bàn giao” chỉ vì đổi tên phòng ban.

### 8.5. Đổi lịch, hủy lượt hoặc gộp hồ sơ

Đổi lịch chỉ thay đổi đối tượng lịch hẹn theo quy trình riêng. Yêu cầu bổ sung cho hồ sơ thanh toán còn tồn tại có thể vẫn cần xử lý; yêu cầu chỉ phục vụ lượt đã hủy có thể được quyết định không còn áp dụng. Phải đánh giá từng mục, không đóng hàng loạt theo một nút “hủy lịch”.

Sau quyết định gộp hồ sơ trùng được người có quyền phê duyệt, giữ tham chiếu hồ sơ nguồn, đích và lịch sử của từng mục. Rà soát các yêu cầu tương đương để tránh nhắc hai lần; không xóa bằng chứng hoặc nhiệm vụ lịch sử. Kết quả nhận diện trùng từ hệ thống chỉ là đề xuất rà soát, không phải quyền gộp tự động.

## 9. Quyền truy cập và kiểm soát thay đổi

| Vai trò giả lập | Có thể làm | Không tự làm |
|---|---|---|
| Nhân viên tiếp nhận | Ghi nhận thiếu, ghi sự kiện xuất trình/nhận, lập nhiệm vụ đúng phạm vi | Xác nhận quyền lợi thanh toán ngoài thẩm quyền; sửa kết quả dịch vụ |
| Chuyên viên đối chiếu | Xem bằng chứng cần cho nhiệm vụ được giao, ghi kết quả xác minh | Mở mọi tài liệu của người bệnh không liên quan; sửa thời điểm nộp gốc |
| Trưởng ca | Phân công lại, duyệt ngoại lệ theo quyền, xem mục tồn cần xử lý | Ghi “đã nhận” thay cho quyết định miễn |
| Bộ phận chăm sóc có quyền | Xem thông tin hành chính tối thiểu cần cho bàn giao | Tự động được quyền xem mọi ảnh giấy tờ thanh toán |
| Người bệnh/đại diện hợp lệ | Xem và bổ sung mục thuộc phạm vi được cho phép | Thấy hồ sơ người khác, ghi chú nội bộ hạn chế hoặc quyết định vượt phạm vi đại diện |
| Bộ phận kiểm soát được cấp quyền | Tra cứu lịch sử phục vụ kiểm tra đúng nhiệm vụ | Xuất toàn bộ tài liệu chỉ vì cần đếm số mục quá hạn |

Các thao tác thay đổi hiện trạng phải giữ dấu vết: nhận bằng chứng, xác minh, yêu cầu làm lại, miễn/không áp dụng, đổi hạn, đổi người phụ trách, dừng liên hệ và mở lại. Với truy cập/tải bằng chứng, ghi sự kiện truy cập theo cơ chế kiểm soát của hệ thống; nhật ký không được trở thành bản sao đầy đủ của giấy tờ.

Khi hai người sửa cùng lúc, yêu cầu kiểm tra phiên bản bản ghi. Ví dụ, người A vừa đánh dấu đã nhận trong khi người B đang chuẩn bị nhắc “chưa nộp”; trước khi gửi, B phải đọc lại trạng thái, kênh hợp lệ và quyền liên hệ. Nếu dữ liệu đã thay đổi, dừng hoặc tạo lại nội dung phù hợp. Không chỉ kiểm tra điều kiện lúc đưa thông báo vào hàng đợi.

Khóa chống trùng nghiệp vụ có thể dựa trên phạm vi yêu cầu, loại yêu cầu và phiên bản quy tắc đang áp dụng; việc nhận một sự kiện lặp còn cần mã sự kiện nguồn. Bằng chứng mới thực sự phải tạo phiên bản/sự kiện mới có liên kết, không bị xóa nhầm vì có cùng loại giấy tờ. Đây là quy tắc thiết kế mô phỏng, không phải một chuẩn mã hóa bắt buộc.

## 10. Quy tắc cần thể hiện trong đặc tả và kiểm thử

| Mã | Quy tắc nghiệp vụ | Kết quả quan sát được |
|---|---|---|
| BS-01 | Chưa rõ áp dụng thì làm rõ nội bộ trước | Không phát sinh yêu cầu người bệnh nộp hàng loạt |
| BS-02 | Tiếp nhận và xác minh là hai thao tác khác nhau | Nhận tệp không tự chuyển `DAT` |
| BS-03 | Có thể ghi nhận xuất trình đạt mà không giữ bản nếu đúng cấu hình mô phỏng | Hoàn tất `YC-01` với `evidenceRef` rỗng và dấu đối chiếu có người/thời điểm |
| BS-04 | Mỗi nhiệm vụ mở có trách nhiệm và hạn rõ | Không thể bàn giao hoàn tất khi chưa xác định người/nhóm nhận trách nhiệm |
| BS-05 | Nhắc bổ sung phải kiểm tra trạng thái hiện tại và kênh được phép | Không gửi lại yêu cầu sau khi đã nhận; dừng khi quyền kênh hết hiệu lực |
| BS-06 | Đóng việc liên hệ không đồng nghĩa đóng yêu cầu | Mục vẫn chờ cung cấp hoặc xác minh theo dữ kiện thật |
| BS-07 | Miễn/không áp dụng phải có quyết định riêng | Không tạo sự kiện nộp giả hoặc dấu xác minh giả |
| BS-08 | Quá hạn chỉ kích hoạt xử lý hành chính trong phạm vi được phép | Không tự khóa chăm sóc, hủy chỉ định hoặc chuyển phần chờ thanh toán sang người bệnh |
| BS-09 | Hủy lịch, dịch vụ, hoàn tiền và sửa kết quả có quy trình riêng | Không làm mất liên kết và lịch sử khi đóng mục bổ sung |
| BS-10 | Thống kê và màn hình danh sách dùng dữ liệu tối thiểu | Người chỉ có quyền quản lý hàng đợi không xem được nội dung giấy tờ |

Ví dụ kiểm thử quan trọng:

1. **Đã nhận nhưng chưa xác minh:** với `YC-03 = DA_NHAN/CHO_XAC_MINH`, chạy tác vụ lập danh sách người bệnh cần bổ sung. Kết quả không chứa `YC-03`; hàng đợi của chuyên viên vẫn chứa `NV-03A`.
2. **Sự kiện đến sát giờ nhắc:** thông báo `YC-02` đã được xếp lịch trước 09:20, nhưng bằng chứng tới lúc 09:20. Khi thực hiện gửi, hệ thống đọc lại hiện trạng, hủy thông báo “chưa cung cấp”, không gửi theo bản chụp trạng thái cũ.
3. **Kênh không còn được phép:** quyền kênh bị rút khi nhiệm vụ còn mở. Hệ thống không gửi thêm, không tự tìm người thân khác; tạo việc nội bộ xác nhận phương thức phù hợp.
4. **Nhận lặp:** cùng mã sự kiện bổ sung tới hai lần. Chỉ một sự kiện tiếp nhận hiệu lực và một nhiệm vụ xác minh tương ứng; lịch sử kỹ thuật có thể ghi việc bỏ qua bản lặp nhưng không nhân đôi yêu cầu.
5. **Chưa đủ hành chính:** `YC-02` còn mở nhưng `LK-207` đã được bàn giao theo quy trình. Hệ thống không đổi trạng thái chỉ định, kết quả hoặc hàng đợi chăm sóc vì thiếu giấy tờ hành chính.
6. **Sai liên kết được phát hiện sau xác minh:** bằng chứng có dấu hiệu thuộc hồ sơ khác. Hạn chế sử dụng theo quy trình có thẩm quyền, mở nhiệm vụ rà soát liên kết và ghi dấu điều chỉnh; không tự gộp hai hồ sơ, không công khai nội dung cho người không có quyền.

## 11. Đo tồn đọng mà không khuyến khích thu thập thừa

Các chỉ số nên tách theo trách nhiệm và phạm vi:

- Số mục đang chờ người bệnh cung cấp; không cộng các mục đã nhận chờ xác minh.
- Số nhiệm vụ xác minh nội bộ đang mở và số đã quá hạn theo hạn cam kết của nhiệm vụ.
- Thời gian từ lúc nhận bằng chứng đến quyết định xác minh, tách khỏi thời gian chờ cung cấp.
- Tỷ lệ yêu cầu bổ sung lại do lý do cụ thể; tách lỗi hướng dẫn, lỗi kênh, sai phạm vi và vấn đề khác.
- Số nhiệm vụ thiếu người nhận trách nhiệm, thông báo không giao được và trường hợp kênh không hợp lệ.
- Số lần nhắc sai sau khi đã nhận; số trường hợp nhân bản yêu cầu khi đổi lịch/gộp hồ sơ.

Đơn vị đếm phải ghi rõ: mục yêu cầu, nhiệm vụ hay lượt khám. Một lượt có hai yêu cầu không được báo thành hai người bệnh. Không cộng các phiên bản của cùng bằng chứng thành nhiều giấy tờ đã nhận để tăng chỉ tiêu.

Không dùng “tỷ lệ lưu đủ bản scan” làm thước đo hoàn tất, vì mục xuất trình tại quầy có thể được đáp ứng mà không cần giữ bản. Không đặt mục tiêu đóng thật nhanh khiến nhân viên đánh dấu đã nộp thay cho miễn hoặc xóa các trường hợp quá hạn. Báo cáo tổng hợp nên tránh xuất tên, số giấy tờ và nội dung tài liệu khi chỉ cần xem năng suất hàng đợi.

## 12. Giới hạn áp dụng

Các quy tắc và mã trạng thái trong bài là thiết kế nghiệp vụ mô phỏng. Khi triển khai thật, cần người phụ trách nghiệp vụ, bảo vệ dữ liệu và tích hợp xác nhận phạm vi, thẩm quyền, kênh liên hệ, điều kiện thanh toán và chính sách lưu phù hợp; không coi bộ quy tắc mô phỏng là văn bản pháp lý.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gộp mọi mục chưa `DAT` thành “người bệnh chưa nộp” | Dùng một trạng thái cho cả tiếp nhận và xác minh, làm phát sinh nhắc sai và che giấu việc nội bộ chậm | Tách ba lớp trạng thái; `DA_NHAN/CHO_XAC_MINH` → nhiệm vụ xác minh nội bộ, không đưa vào danh sách cần cung cấp |
| Ép nhân viên tải ảnh để đóng mục đã xuất trình đạt | Đồng nhất bằng chứng với tệp, dẫn đến lưu dữ liệu thừa và báo cáo sai | Theo cách đáp ứng của quy tắc mô phỏng: `DA_XUAT_TRINH/DAT` với người, thời điểm đối chiếu; cho phép `evidenceRef = null` khi không cần giữ bản |
| Giao việc cho “phòng đối chiếu”, bỏ hạn và người nhận ca | Chỉ định nơi xử lý nhưng chưa xác lập trách nhiệm, khiến nhiệm vụ rơi giữa hai ca | Ghi nhóm, người trực nhận, thời điểm nhận và hạn có múi giờ; nếu chưa có người nhận thì trưởng ca xử lý phân công, không báo bàn giao xong |
| Ghi “đã nộp” để đóng trường hợp được miễn | Muốn giảm tồn nhanh nên sửa sai sự kiện, làm mất cơ sở giải trình | Dùng `DUOC_MIEN` kèm người duyệt, phạm vi, lúc và lý do; không tạo bằng chứng hoặc dấu `DAT` giả |
| Gửi nhắc theo danh sách đã chụp trước khi bằng chứng tới hoặc quyền kênh bị rút | Không kiểm tra lại ngay trước gửi, gây yêu cầu trùng hoặc tiết lộ sai người | Đọc lại trạng thái, phiên bản và quyền kênh; dừng tin cũ, chuyển việc sang nội bộ khi chưa có kênh thay thế được xác nhận |
| Tự chuyển 700.000 đồng chờ đối chiếu sang người bệnh hoặc khóa `LK-207` khi quá hạn | Gán quá quyền ảnh hưởng của yêu cầu hành chính sang thanh toán và chăm sóc | Chỉ chuyển cấp nhiệm vụ quá hạn; quyết định tài chính và bàn giao chăm sóc do quy trình có thẩm quyền xử lý riêng, lưu vết riêng |

## Bài thực hành

Bốn ca dưới đây độc lập, không cộng số mục hay tiền với nhau hoặc với sản phẩm mẫu. Mọi mã, hạn và quyền trong đề là giả lập.

### Bài 1. Phân loại việc cần làm

Lúc 08:30 ngày 05/05/2027 `+07:00`, lượt `LK-301` có bốn mục trong sổ theo dõi: `R1` đang áp dụng, chưa cung cấp, chưa xác minh; `R2` đang áp dụng, đã nhận, chờ xác minh; `R3` đang áp dụng, đã xuất trình và người có quyền xác minh đạt, không cần giữ ảnh; `R4` được trưởng ca duyệt miễn có lý do. Nhiệm vụ của `R1` do `TN-01` theo dõi, người bệnh cung cấp qua cổng đã xác nhận, hạn 15:00. Nhiệm vụ `R2` giao `DC-01`, hạn 10:00; hai hạn cùng ngày, cùng múi giờ.

**Đầu ra:** Lập bảng bốn dòng gồm trạng thái phù hợp, việc tiếp theo, chủ và hạn của nhiệm vụ còn mở; tính số mục chờ người bệnh, số mục chờ nội bộ và số nhiệm vụ mở. Nêu dữ liệu không cần giữ ở `R3`.

### Bài 2. Nhận lặp và xác minh không đạt

Mục `R5` thuộc `TT-302`, đang chờ người bệnh cung cấp. `TN-02` nhận bằng chứng `BC-05/v1` qua kênh hợp lệ lúc 09:00 ngày 06/05/2027 `+07:00`, sự kiện `EV-91`; cổng gửi lại đúng `EV-91` lúc 09:01. Quy tắc của ca: sau nhận, giao `DC-02` kiểm tra trước 10:00 cùng ngày. Lúc 09:20, `DC-02` kết luận chỉ phần mã chương trình không đọc được và có quyền yêu cầu thay thế phần đó; kênh vẫn hợp lệ. `TN-02` theo dõi bổ sung lại, hạn đã thống nhất 14:00 cùng ngày.

**Đầu ra:** Viết bốn dòng nhật ký đầu ra cho các mốc 09:00, 09:01, 09:20 và thời điểm sau khi ghi yêu cầu bổ sung lại. Thể hiện số bằng chứng thực nhận, thay đổi nhiệm vụ, trạng thái hiện tại, phạm vi phải bổ sung và lịch sử không được xóa.

### Bài 3. Quá hạn trong lúc chuyển ca và mất quyền kênh

Mục `R6` chưa cung cấp, nhiệm vụ `T6` do `TN-03` theo dõi, hạn 11:00 ngày 07/05/2027 `+07:00`. Quyền dùng cổng bị rút lúc 10:50, tin nhắc dự kiến gửi lúc 11:05. Ca của `TN-03` kết thúc lúc 11:00; nhóm tiếp theo chưa có người nhận. Quy tắc giả lập giao trưởng ca `TC-01` xử lý phân công và xác nhận phương thức liên hệ, hạn xử lý ngoại lệ 11:30 cùng ngày. Chưa có quyết định gia hạn `T6` và chưa có kênh thay thế được xác nhận. Lượt khám đã được bàn giao theo quy trình riêng.

**Đầu ra:** Mô tả trạng thái lúc 11:05, quyết định đối với tin nhắc, trách nhiệm và hạn xử lý ngoại lệ; liệt kê ít nhất bốn trường lịch sử cần giữ và điều không được tự thay đổi ở luồng chăm sóc.

### Bài 4. Thiết kế bảng công việc và nghiệm thu tổng hợp

Lúc 13:30 ngày 08/05/2027 `+07:00`, `LK-304/TT-304` có ba mục đang áp dụng. `R7`: chưa cung cấp, do `TN-04` theo dõi, người bệnh cung cấp qua cổng hợp lệ trước 16:00. `R8`: đã nhận `BC-08/v2`, chờ `DC-04` xác minh trước 14:00; phiên bản `v1` từng đạt nhưng đã bị thay thế. `R9`: đã nhận, chờ `DC-05` xác minh trước 13:00. Các hạn cùng ngày. Nhân viên chỉ có quyền quản lý hàng đợi không có quyền mở bằng chứng. Tổng chi phí dự kiến 1.200.000 đồng, phần dự kiến người bệnh 400.000 đồng và phần đề nghị chương trình 800.000 đồng chờ đối chiếu; chưa có quyết định cuối cùng và chưa có chứng từ thu. Không có nhiệm vụ hành chính nào được phép tự chặn chăm sóc.

**Đầu ra:** Thiết kế bảng ba dòng với trách nhiệm, hạn, cờ quá hạn và nội dung được hiển thị; tính ba chỉ số: chờ người bệnh, chờ nội bộ, nhiệm vụ nội bộ quá hạn. Viết bốn tiêu chí Given–When–Then kiểm tra phiên bản mới, quyền xem, tác động tài chính và độc lập luồng chăm sóc.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng cần giữ riêng tiếp nhận và xác minh để quy trách nhiệm đúng:

| Mục | Trạng thái / quyết định | Việc tiếp theo và chủ | Hạn `+07:00` |
|---|---|---|---|
| R1 | `AP_DUNG/CHUA_CUNG_CAP/CHUA_BAT_DAU` | Cung cấp qua cổng; `TN-01` theo dõi | 05/05/2027 15:00 |
| R2 | `AP_DUNG/DA_NHAN/CHO_XAC_MINH` | `DC-01` kiểm tra bằng chứng đã nhận | 05/05/2027 10:00 |
| R3 | `AP_DUNG/DA_XUAT_TRINH/DAT` | Kết thúc, không mở thêm nhiệm vụ | Không tạo hạn mới |
| R4 | `DUOC_MIEN` kèm quyết định | Kết thúc theo quyết định, không giả lập tiếp nhận hay xác minh đạt | Không tạo hạn mới |

Có **1 mục chờ người bệnh, 1 mục chờ nội bộ, 2 nhiệm vụ mở**. `R3` không cần lưu ảnh giấy tờ; vẫn giữ người và thời điểm đối chiếu. `R4` không được tính là đã nộp vì miễn là quyết định áp dụng, không phải bằng chứng.

**Bài 2.** Nhật ký tối thiểu thể hiện:

| Mốc | Đầu ra |
|---|---|
| 09:00 | Ghi một bằng chứng `BC-05/v1` từ `EV-91`, `DA_NHAN/CHO_XAC_MINH`; đóng nhiệm vụ cung cấp, mở nhiệm vụ cho `DC-02`, hạn 06/05/2027 10:00 `+07:00` |
| 09:01 | Phát hiện cùng `EV-91`, không tạo bằng chứng hoặc nhiệm vụ thứ hai; có thể ghi nhận kỹ thuật đã bỏ qua bản lặp |
| 09:20 | `DC-02` ghi `CAN_BO_SUNG_LAI` gắn đúng `BC-05/v1`, lý do phần mã không đọc được; hoàn tất việc kiểm tra đã có kết luận |
| Sau ghi yêu cầu | Mở nhiệm vụ bổ sung lại cho `TN-02` theo dõi, người bệnh chỉ thay thế phần mã qua kênh hợp lệ trước 06/05/2027 14:00 `+07:00`; không yêu cầu gửi lại toàn bộ |

Chỉ có **1 bằng chứng thực nhận** tại các mốc đề bài; chưa có bản mới thì không tự tạo `v2`. Giữ sự kiện nhận, tham chiếu bản đã kiểm tra, người/thời điểm/kết luận và lịch sử đóng/mở nhiệm vụ, vì “không đạt” không có nghĩa chưa từng nhận.

**Bài 3.** Lúc 11:05, `R6` vẫn chưa cung cấp; `T6` đang mở và có cờ quá hạn. Không gửi tin nhắc vì quyền kênh đã bị rút; không coi thất bại này là người bệnh không hợp tác. `TC-01` chịu trách nhiệm ngoại lệ đến 07/05/2027 11:30 `+07:00`, xử lý người nhận ca và phương thức liên hệ trước khi có gửi tiếp. Trách nhiệm theo dõi chưa được bàn giao thành công thì không ghi hoàn tất bàn giao; lịch sử vẫn ghi `TN-03` là người phụ trách trước đó và `TC-01` đang chịu trách nhiệm xử lý khoảng trống. Giữ hạn gốc 11:00, sự kiện rút quyền 10:50, kết quả chặn gửi 11:05, người/thời điểm chuyển cấp và sau đó người nhận/thời điểm nhận thực tế. Hạn 11:30 của việc ngoại lệ **không tự gia hạn `T6`**. Không đảo trạng thái bàn giao chăm sóc hoặc hủy lượt/chỉ định chỉ để phản ánh quá hạn hành chính.

**Bài 4.** Bảng của tài khoản hàng đợi dùng dữ liệu tối thiểu, không có ảnh, mã nội dung giấy tờ hay đường dẫn tải công khai:

| Mục | Hiện trạng | Trách nhiệm và hạn 08/05/2027 `+07:00` | Quá hạn lúc 13:30 |
|---|---|---|---|
| R7 | Chờ cung cấp | `TN-04` theo dõi; người bệnh hành động qua cổng hợp lệ trước 16:00 | Không |
| R8 | Đã nhận, chờ xác minh bản mới | `DC-04`, 14:00 | Không |
| R9 | Đã nhận, chờ xác minh | `DC-05`, 13:00 | Có, thuộc nội bộ |

Chỉ số: **1 chờ người bệnh, 2 chờ nội bộ, 1 nhiệm vụ nội bộ quá hạn**. Bốn tiêu chí mẫu:

1. Given `BC-08/v1` từng đạt nhưng bị thay thế, When nhận `v2`, Then `R8` vẫn chờ xác minh `v2`, giữ kết luận `v1` trong lịch sử, không tự thừa kế `DAT`.
2. Given tài khoản chỉ quản lý hàng đợi, When mở nội dung bằng chứng, Then từ chối truy cập và ghi sự kiện theo cơ chế kiểm soát, dù được xem loại việc và hạn.
3. Given 800.000 đồng còn chờ đối chiếu, When `R7` chưa cung cấp, Then không đổi phần người bệnh từ 400.000 lên 1.200.000 đồng và không ghi nhận đã thu; thiếu giấy tờ không thay quyết định tài chính.
4. Given `R9` quá hạn nội bộ, When đánh dấu cờ quá hạn, Then tạo xử lý hành chính phù hợp mà không tự khóa hoặc sửa trạng thái chăm sóc, chỉ định hay kết quả.

</details>

## Câu hỏi tự kiểm tra

1. Một lượt khám có ba mục yêu cầu có nhất thiết tương ứng ba việc người bệnh cần làm không? Vì sao?
2. Tại sao `DUOC_MIEN` không nên được thể hiện bằng `DA_NHAN/DAT`?
3. Nếu không lưu ảnh, làm sao giải trình việc đã xuất trình và đối chiếu đạt?
4. Vì sao kiểm tra quyền kênh khi xếp lịch nhắc chưa đủ?
5. Hủy lịch hẹn có tự làm mọi yêu cầu của hồ sơ thanh toán không còn áp dụng không?
6. Tại sao cần tách thời gian chờ cung cấp khỏi thời gian chờ xác minh khi đo tồn đọng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Một số mục đã đạt, không áp dụng/được miễn hoặc đang chờ nội bộ xác minh. Đơn vị đếm mục và nhiệm vụ phải tách khỏi đơn vị lượt khám để không gán sai trách nhiệm.
2. **Vì miễn là quyết định về áp dụng, không phải sự kiện nộp hay xác minh.** Ghi người duyệt, lý do, thời điểm và phạm vi miễn giúp giải trình mà không tạo bằng chứng giả.
3. **Lưu dấu đối chiếu tối thiểu theo quy tắc được duyệt:** mục/phạm vi, `DA_XUAT_TRINH`, kết quả `DAT`, người có quyền và thời điểm. Bằng chứng nghiệp vụ không nhất thiết là bản sao giấy tờ; bài không đặt nghĩa vụ pháp lý phải lưu ảnh.
4. **Vì hiện trạng hoặc quyền có thể đổi trước lúc gửi.** Bằng chứng có thể đã đến, đại diện có thể hết quyền hoặc kênh bị rút; kiểm tra lại tại thời điểm gửi ngăn nhắc sai và tiết lộ ngoài phạm vi.
5. **Không.** Yêu cầu thuộc hồ sơ thanh toán còn hiệu lực có thể vẫn cần giải quyết; người có thẩm quyền đánh giá từng mục và ghi quyết định. Trạng thái lịch hẹn không thay thế trạng thái lượt khám, đối chiếu hay hoàn tiền.
6. **Để thấy đúng nơi phát sinh chậm trễ.** Gộp hai khoảng sẽ quy việc nội bộ chưa làm cho người bệnh, làm sai chỉ tiêu và khuyến khích yêu cầu nộp lại dù đã nhận.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi mục có loại yêu cầu, mục đích, phạm vi và phiên bản quy tắc mô phỏng; không ghi chung “thiếu hồ sơ”.
- [ ] Trạng thái áp dụng, tiếp nhận và xác minh được kiểm thử riêng; miễn/không áp dụng không tạo dấu nộp giả.
- [ ] Mỗi nhiệm vụ mở có người hoặc nhóm nhận trách nhiệm thực tế, người trực theo dõi, hạn có múi giờ và điều kiện kết thúc.
- [ ] Danh sách người bệnh chỉ chứa phần việc họ cần làm; việc đã nhận chờ kiểm tra nằm trong hàng đợi nội bộ.
- [ ] Cách đáp ứng bằng xuất trình không bị ép lưu bản ảnh; tài khoản hàng đợi không mở được bằng chứng nếu thiếu quyền.
- [ ] Nhận lặp cùng mã sự kiện không nhân đôi; bằng chứng mới có phiên bản riêng, không tự thừa kế kết luận của bản cũ.
- [ ] Tác vụ gửi kiểm tra lại trạng thái, phiên bản, người nhận và quyền kênh; kênh lỗi/rút quyền tạo xử lý nội bộ, không gửi qua kênh tùy ý.
- [ ] Quá hạn và chuyển ca giữ người/hạn cũ, người nhận thực tế, người duyệt thay đổi cùng lý do; không sửa lịch sử để xóa quá hạn.
- [ ] Tồn đọng hành chính không tự khóa chăm sóc, đổi chỉ định/kết quả hay chuyển phần chi phí chờ đối chiếu sang người bệnh.
- [ ] Đổi lịch, gộp hồ sơ có phê duyệt, hủy dịch vụ/hoàn tiền và điều chỉnh kết quả giữ liên kết, phiên bản và quy trình quyết định riêng.
- [ ] Báo cáo nêu rõ đơn vị đếm, tách chờ người bệnh/chờ nội bộ; kiểm thử lại số đếm và phần tiền dự kiến, không nhầm với đã thu.
- [ ] Ví dụ chỉ dùng dữ liệu giả lập, không chứa giấy tờ thật; tài liệu tham khảo phân biệt chuẩn dữ liệu với chính sách hành chính của ca.

## Tài liệu tham khảo

Có thể tham khảo các tài liệu gốc sau để phân biệt các thành phần dữ liệu, không phải để suy ra danh sách giấy tờ bắt buộc:

- [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html) mô tả công việc và theo dõi vòng đời thực hiện. Bài vận dụng ý tưởng tách nhiệm vụ cung cấp khỏi nhiệm vụ xác minh; đây là lựa chọn thiết kế, không phải các mã FHIR chuẩn.
- [HL7 FHIR R4: DocumentReference](https://hl7.org/fhir/R4/documentreference.html) mô tả tham chiếu và metadata của tài liệu. Trạng thái `current`, `superseded`, `entered-in-error` của tài nguyên không đồng nghĩa các trạng thái đủ/thiếu/xác minh trong bài; không ánh xạ trực tiếp các ý nghĩa khác nhau vào cùng một trường.
- [HL7 FHIR R4: Communication](https://hl7.org/fhir/R4/communication.html) giúp tham khảo việc ghi nhận trao đổi. Việc có bản ghi thông báo không tự chứng minh yêu cầu bổ sung đã được đáp ứng, người nhận đã đọc hoặc bằng chứng đã xác minh đạt.

Các liên kết trên được đối chiếu ở bản R4 4.0.1. Chúng hỗ trợ cách phân biệt nhiệm vụ, tài liệu và giao tiếp, không xác lập nghĩa vụ pháp lý hoặc quyền lợi bảo hiểm cho tình huống giả lập.
