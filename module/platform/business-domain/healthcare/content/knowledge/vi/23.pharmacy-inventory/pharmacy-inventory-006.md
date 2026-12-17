# Chuyển kho giữa kho tổng, quầy và tủ khoa có xác nhận hai đầu

> **Trọng tâm bài học:** Thiết kế chứng từ chuyển nội bộ sao cho mỗi đầu tự xác nhận trách nhiệm trên cùng phiên bản dữ liệu và mỗi lượng chưa khớp đều truy được tới dòng sổ cụ thể. **Nguyên tắc cốt lõi:** Xác nhận gửi không thay thế xác nhận nhận; mọi lần ghi nhận phải bảo toàn tổng số dư các nút cộng sổ trung gian, còn sai sót được giải quyết bằng sự kiện liên kết thay vì sửa lịch sử.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt chứng từ được duyệt, xác nhận hai đầu, lượng giữ chỗ và bút toán đã ghi sổ trong một tình huống chuyển nội bộ.
- Lập bảng biến động số dư theo từng dòng, kiểm chứng tổng bảo toàn và tính lượng còn chờ đối soát sau mỗi xác nhận.
- Thiết kế điều kiện chuyển trạng thái cho nhận từng phần, hủy trước gửi và xử lý chênh lệch sau gửi.
- Xác định quyền theo nguồn, đích và phiên bản; viết tiêu chí từ chối khi tài khoản ký sai đầu hoặc đã bị thu hồi quyền.
- Kiểm chứng thao tác lặp, cập nhật đồng thời và điều chỉnh có tham chiếu mà không tạo thêm số lượng hoặc mất dấu vết.
- Tách kết quả đối soát sổ nội bộ khỏi nghĩa vụ viện phí của người bệnh và bên chi trả.

## 1. Phạm vi bài học

Trong chương **Kho thuốc** của module **Phân tích nghiệp vụ y tế**, bài này xem xét cách thiết kế chứng từ chuyển nội bộ giữa ba đầu mối: kho tổng, quầy và tủ khoa. Trọng tâm là quyền xác nhận, trạng thái chứng từ, ghi nhận sổ và đối soát trách nhiệm giữa hai đầu.

**Toàn bộ tình huống là mô phỏng sổ dữ liệu.** “Kho tổng”, “quầy”, “tủ khoa” bên dưới chỉ là tên ba nút sổ giả lập. “Xác nhận gửi” và “xác nhận nhận” là sự kiện do tài khoản giả lập tạo trong phần mềm, không chứng minh một hoạt động thực tế nào. Các mã hàng không đại diện cho thuốc có thật; số lượng chỉ dùng đơn vị sổ `DV-SO`. Bài không đề cập việc mua sắm, giao nhận hoặc vận chuyển thực tế, tiêu chí bảo quản hay xử lý hàng, dữ liệu lâm sàng, tên thuốc thật hoặc liều dùng. Không dùng mô hình này để quyết định chẩn đoán hay điều trị.

Một yêu cầu như “chuyển 30 đơn vị từ kho tổng sang quầy” chưa đủ để thiết kế nghiệp vụ. Cần xác định ít nhất:

- Ai đề nghị, ai duyệt và ai có quyền xác nhận thay mặt từng đầu mối?
- Thời điểm nào số dư nguồn giảm, số dư đích tăng?
- Nếu đầu gửi ghi 30 nhưng đầu nhận mới ghi 28 thì 2 đơn vị chênh lệch nằm ở đâu trên sổ?
- Nếu người dùng bấm lại hoặc hệ thống nhận lại cùng thông điệp, điều gì ngăn việc ghi sổ hai lần?
- Ai được kết luận chênh lệch đã giải quyết, và bằng chứng nào phải còn sau khi điều chỉnh?

Các lựa chọn dưới đây là **quy ước thiết kế của hệ thống học tập**, không phải quy trình chuẩn áp dụng cho mọi cơ sở y tế hoặc yêu cầu pháp lý đã được xác minh.

## 2. Các đối tượng không được đánh đồng

### 2.1. Ba đầu mối, một phạm vi sổ

| Mã giả lập | Tên hiển thị | Ý nghĩa trong bài |
|---|---|---|
| `KT-SIM` | Kho tổng | Một nút sổ nguồn hoặc đích |
| `Q-SIM` | Quầy | Một nút sổ độc lập với kho tổng |
| `TK-SIM` | Tủ khoa | Một nút sổ độc lập với quầy |

Cả ba nút thuộc cùng phạm vi sổ `CS-SIM-01`, cùng một chủ thể sở hữu giả lập. Việc chuyển giữa chúng không làm phát sinh mua bán, doanh thu hoặc khoản phải trả mới. Bài không mở rộng sang chuyển giữa các pháp nhân khác nhau.

Một nút có thể là đầu nhận trong chứng từ này nhưng là đầu gửi trong chứng từ khác. Chuyển `KT-SIM → Q-SIM` và chuyển `Q-SIM → TK-SIM` là hai chứng từ độc lập, có mã và cặp xác nhận riêng. Không dùng xác nhận của chặng trước để thay xác nhận của chặng sau.

### 2.2. Chứng từ, dòng hàng, xác nhận và bút toán

| Đối tượng | Câu hỏi nó trả lời | Không thay thế cho |
|---|---|---|
| Yêu cầu chuyển nội bộ | Muốn chuyển giữa hai nút nào, dự kiến bao nhiêu? | Xác nhận gửi hoặc nhận |
| Chứng từ đã duyệt | Nội dung nào được phép xử lý trong phiên bản này? | Bút toán đã ghi sổ |
| Dòng chứng từ | Mã hàng giả lập, đơn vị sổ, số lượng cụ thể nào? | Tổng hợp chung của cả phiếu |
| Xác nhận đầu gửi | Tài khoản phía nguồn đã cam kết số lượng sổ nào? | Xác nhận của phía đích |
| Xác nhận đầu nhận | Tài khoản phía đích đã chấp nhận thêm số lượng sổ nào? | Việc tự suy ra từ trạng thái gửi |
| Sự kiện ghi sổ | Số dư nào đã thay đổi bởi nghiệp vụ nào? | Một lần bấm nút chưa thành công |
| Hồ sơ chênh lệch | Khoảng chưa đối soát là bao nhiêu và ai xử lý? | Lý do để tự tăng số dư đích |

Chứng từ chuyển nội bộ không phải hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định dịch vụ, kết quả hoặc chứng từ thu tiền người bệnh. Không cần sao chép các dữ liệu đó vào bài toán đối soát sổ nội bộ này.

## 3. Quy ước số dư và nguyên tắc bảo toàn

### 3.1. Ba số dư cần phân biệt

Với mỗi mã hàng và mỗi nút sổ, dùng các đại lượng:

- **Số dư nút:** lượng đang được ghi nhận tại nút đó.
- **Lượng giữ chỗ:** phần số dư đã dành cho chứng từ được duyệt nhưng chưa xác nhận gửi.
- **Lượng khả dụng trên sổ:** `số dư nút − lượng giữ chỗ`.

Ngoài ba nút, hệ thống có **sổ trung gian chờ xác nhận đầu nhận**. Đây là tài khoản đối soát dữ liệu gắn với từng dòng chuyển, không phải một vị trí cất giữ hoặc trạng thái vận chuyển thực tế.

Quy ước bút toán của bài:

| Sự kiện thành công | Thay đổi tại nguồn | Sổ trung gian của dòng | Thay đổi tại đích |
|---|---:|---:|---:|
| Duyệt và giữ chỗ 30 | Giữ chỗ +30; số dư không đổi | Không đổi | Không đổi |
| Xác nhận gửi 30 | Số dư −30; giữ chỗ −30 | +30 | Không đổi |
| Xác nhận nhận thêm 28 | Không đổi | −28 | Số dư +28 |
| Xác nhận nhận thêm 2 | Không đổi | −2 | Số dư +2 |

Mỗi hàng của bảng là một thao tác ghi sổ nguyên tử: hoặc toàn bộ thay đổi trong hàng thành công, hoặc không có thay đổi nào được coi là hoàn thành. Trạng thái chứng từ, bản ghi xác nhận và bút toán phải nhất quán sau khi thao tác hoàn tất.

### 3.2. Các công thức đối soát

Với một dòng chuyển không có điều chỉnh:

```text
Chờ đối soát = Tổng đã xác nhận gửi − Tổng đã xác nhận nhận
0 ≤ Tổng đã xác nhận nhận ≤ Tổng đã xác nhận gửi
```

Nếu có điều chỉnh được duyệt để hoàn lại một phần số đã ghi gửi về nguồn:

```text
Chờ đối soát = Đã xác nhận gửi gốc
              − Tổng đã xác nhận nhận
              − Tổng điều chỉnh hoàn sổ về nguồn
```

Trong phạm vi dữ liệu mô phỏng không có nghiệp vụ tăng giảm khác:

```text
Tổng đầu kỳ = Số dư KT-SIM + Số dư Q-SIM + Số dư TK-SIM
              + Tổng số dư trung gian còn mở
```

Không cộng thêm lượng giữ chỗ vào công thức bảo toàn. Giữ chỗ là phần hạn chế khả dụng của số dư nguồn, không phải một lượng mới.

Các công thức phải được kiểm tra theo **mã hàng + đơn vị sổ + phạm vi sổ**. Không bù chênh lệch của mã này bằng số dư mã khác; không cộng những dòng khác đơn vị. Bài này không thực hiện quy đổi đơn vị hay làm tròn số lượng: mọi lượng là số nguyên không âm theo `DV-SO`.

## 4. Quy trình dữ liệu có xác nhận hai đầu

### 4.1. Lập và duyệt

Người lập chọn hai nút khác nhau, nhập dòng hàng giả lập và lượng đề nghị. Hệ thống lưu người lập và phiên bản chứng từ. Trước khi duyệt, người lập có thể sửa theo quyền; mỗi thay đổi quan trọng làm tăng phiên bản.

Người duyệt kiểm tra phạm vi hai đầu, quyền của tài khoản, mã hàng, đơn vị và lượng khả dụng. Duyệt thành công đồng thời giữ chỗ lượng đã duyệt. Nếu có hai chứng từ cạnh tranh cùng số dư, hệ thống phải kiểm tra lại lượng khả dụng tại thời điểm ghi nhận giữ chỗ, không chỉ dựa trên số hiển thị lúc mở màn hình.

Sau duyệt, các trường ảnh hưởng ghi sổ như nguồn, đích, mã hàng, đơn vị, số lượng phải khóa. Nếu cần đổi trước xác nhận gửi, thu hồi duyệt và giải phóng giữ chỗ bằng một sự kiện có lưu vết, sau đó tạo phiên bản mới để duyệt lại. Không để đầu gửi xác nhận một phiên bản khác phiên bản người duyệt đã chấp thuận.

### 4.2. Xác nhận đầu gửi

Tài khoản có quyền tại nguồn xác nhận trên đúng phiên bản được duyệt. Trong mô hình đơn giản của bài, mỗi dòng có **một xác nhận gửi cho toàn bộ lượng đã duyệt**; không có gửi từng phần. Muốn thay đổi lượng trước gửi phải quay lại luồng sửa và duyệt lại.

Xác nhận gửi thành công tạo đồng thời:

1. Bản ghi xác nhận của tài khoản giả lập phía nguồn.
2. Bút toán giảm nguồn và tăng sổ trung gian.
3. Giải phóng phần giữ chỗ tương ứng.
4. Trạng thái chờ xác nhận đầu nhận.

Một thông điệp “đã gửi yêu cầu xử lý” không đủ để giao diện khẳng định “đã xác nhận gửi”. Nếu chưa biết thao tác đã hoàn tất, giao diện hiển thị đang kiểm tra và truy vấn lại kết quả theo mã thao tác.

### 4.3. Xác nhận đầu nhận

Tài khoản có quyền tại đích mở chứng từ và xem nội dung đầu gửi đã xác nhận. Người nhận nhập lượng **nhận thêm trong lần này**, không ghi đè tổng lũy kế trước đó.

Mỗi xác nhận nhận có mã riêng, người xác nhận và thời điểm hệ thống ghi nhận. Lượng nhận thêm phải dương, đúng dòng, đúng đơn vị và không vượt số dư trung gian còn lại tại thời điểm ghi sổ. Chấp nhận từng phần là lựa chọn thiết kế của bài, nên một dòng có thể có nhiều xác nhận đầu nhận.

Sau mỗi lần thành công, hệ thống giảm sổ trung gian và tăng số dư đích bằng cùng một lượng. Khi toàn bộ các dòng có số dư trung gian bằng 0 và không còn hồ sơ chênh lệch mở, chứng từ mới đủ điều kiện đối soát hoàn tất.

### 4.4. Đối soát và đóng

“Có người nhận đã bấm xác nhận” chưa đồng nghĩa “hai đầu đã khớp”. Đóng chứng từ cần kiểm tra theo từng dòng:

- Xác nhận gửi còn hiệu lực và gắn đúng phiên bản.
- Tổng nhận và các điều chỉnh hợp lệ giải thích hết lượng gửi gốc.
- Các bút toán liên quan cân bằng, không ghi lặp.
- Không còn hồ sơ chênh lệch chưa giải quyết.
- Nếu có điều chỉnh, đủ xác nhận rà soát hai đầu theo chính sách giả lập.

Báo cáo tổng phiếu phải giữ được chi tiết từng dòng. Phiếu có hai dòng chênh `+2` và `−2` không được coi là khớp chỉ vì tổng đại số bằng 0.

## 5. Trạng thái và điều kiện chuyển

| Trạng thái | Ý nghĩa | Chuyển tiếp hợp lệ trong mô hình |
|---|---|---|
| `DRAFT` | Chưa duyệt; chưa giữ chỗ | Duyệt và giữ chỗ, hoặc hủy |
| `RESERVED` | Đã duyệt, đã giữ chỗ | Xác nhận gửi; thu hồi duyệt; hủy trước gửi |
| `WAITING_RECEIVER` | Đã ghi gửi, chưa có xác nhận nhận | Nhận từng phần; nhận đủ; mở chênh lệch |
| `PARTIAL_RECEIVED` | Đã nhận một phần, còn lượng trung gian | Nhận bổ sung; mở chênh lệch |
| `EXCEPTION_OPEN` | Có vấn đề cần hai đầu rà soát | Nhận bổ sung hoặc điều chỉnh được duyệt để giải quyết |
| `RECONCILED` | Các dòng đã cân bằng và không còn việc đối soát mở | Chỉ xử lý sai sót bằng chứng từ điều chỉnh liên kết |
| `CANCELLED` | Hủy trước khi có xác nhận gửi | Kết thúc, không được ghi nhận thêm |

```mermaid
flowchart TD
    A[Nháp] --> B[Duyệt và giữ chỗ trên sổ]
    B --> C[Xác nhận đầu gửi giả lập]
    B --> X[Hủy trước gửi và giải phóng giữ chỗ]
    C --> D[Chờ đầu nhận]
    D --> E[Nhận một phần]
    D --> F[Nhận đủ]
    E --> E
    E --> F
    D --> G[Mở hồ sơ chênh lệch]
    E --> G
    G --> H[Nhận bổ sung hoặc điều chỉnh đã duyệt]
    H --> I[Kiểm tra các dòng và dấu vết]
    F --> I
    I --> J[Đối soát hoàn tất]
```

Sơ đồ mô tả sự kiện phần mềm, không mô tả di chuyển hàng. `EXCEPTION_OPEN` không tạo bút toán tự động. Nếu một phần nhận vẫn được phép tiếp tục trong trạng thái này, thao tác phải tham chiếu hồ sơ đang mở và không tự đóng hồ sơ đó chỉ vì số dư vừa về 0.

Sau gửi, không có thao tác “hủy phiếu” đơn giản để xóa lịch sử và hoàn nguyên mọi số dư. Một phần có thể đã được đầu nhận ghi nhận; việc đảo bút toán phải căn cứ phần chưa đối soát hoặc một luồng điều chỉnh riêng cho phần đã ghi tại đích.

## 6. Dữ liệu tối thiểu và dấu vết trách nhiệm

### 6.1. Cấu trúc đề xuất cho bài tập

| Nhóm dữ liệu | Trường tiêu biểu | Ràng buộc cần thể hiện |
|---|---|---|
| Chứng từ | `transferId`, `scopeId`, `sourceId`, `destinationId`, `status`, `version` | Nguồn khác đích; cùng phạm vi sổ được phép |
| Dòng | `lineId`, `mockItemId`, `ledgerUnit`, `approvedQty` | Định danh dòng ổn định; lượng nguyên dương |
| Giữ chỗ | `reservationId`, `lineId`, `reservedQty`, `state` | Một lượng giữ chỗ đang có hiệu lực cho dòng |
| Xác nhận gửi | `senderAckId`, `lineId`, `sentQty`, `actorId`, `expectedVersion` | Chỉ một lần gửi gốc cho dòng trong mô hình này |
| Xác nhận nhận | `receiverAckId`, `lineId`, `receivedDelta`, `actorId` | Không sửa một xác nhận đã ghi sổ |
| Bút toán | `journalId`, `eventId`, `accountId`, `quantityDelta` | Mỗi sự kiện có các dòng cân bằng |
| Chênh lệch | `caseId`, `lineId`, `openQty`, `ownerId`, `resolution` | Không đóng khi còn khoản chưa giải thích |
| Điều chỉnh | `adjustmentId`, `originalEventId`, `reasonCode`, `approvalId` | Tham chiếu lịch sử gốc, không ghi đè |

Ngoài các trường trên, cần lưu thời điểm hệ thống ghi nhận, mã yêu cầu chống lặp và phiên bản trước/sau thao tác. Nếu lưu thời điểm do người dùng khai báo, phân biệt nó với thời điểm hệ thống ghi sổ. Không dùng đồng hồ trên máy người dùng để quyết định thứ tự các bút toán cạnh tranh.

Một ví dụ dữ liệu hoàn toàn giả lập:

```json
{
  "transferId": "CK-SIM-001",
  "scopeId": "CS-SIM-01",
  "sourceId": "KT-SIM",
  "destinationId": "Q-SIM",
  "version": 3,
  "line": {
    "lineId": "L1",
    "mockItemId": "MH-SIM-01",
    "ledgerUnit": "DV-SO",
    "approvedQty": 30
  },
  "senderAck": {
    "senderAckId": "ACK-G-SIM-001",
    "sentQty": 30,
    "actorId": "ND-GUI-SIM"
  },
  "receiverAcks": [
    {
      "receiverAckId": "ACK-N-SIM-001",
      "receivedDelta": 28,
      "actorId": "ND-NHAN-SIM"
    }
  ],
  "unreconciledQty": 2,
  "status": "PARTIAL_RECEIVED"
}
```

`unreconciledQty` là giá trị suy ra từ các sự kiện hợp lệ. Nếu hệ thống lưu sẵn để truy vấn nhanh, phải có cách kiểm tra nó khớp với sổ sự kiện. Không cho người dùng gõ trực tiếp số này thành 0 để kết thúc phiếu.

### 6.2. Quyền truy cập hai đầu

| Vai trò giả lập | Được thực hiện | Không được tự thực hiện |
|---|---|---|
| Người lập | Tạo nháp, sửa nháp trong phạm vi được giao | Thay đổi nội dung sau ghi sổ |
| Người duyệt | Duyệt, thu hồi duyệt trước gửi theo quyền | Đóng chênh lệch bằng việc sửa số gốc |
| Tài khoản đầu gửi | Xem và xác nhận phía nguồn được phân công | Xác nhận nhận thay phía đích |
| Tài khoản đầu nhận | Xem và xác nhận phía đích được phân công | Sửa lượng gửi hoặc số dư nguồn |
| Người rà soát | Xem hai đầu, mở hồ sơ, đề xuất xử lý | Tự ghi nhận một xác nhận còn thiếu |
| Người phê duyệt điều chỉnh | Duyệt phương án trong phạm vi quyền | Xóa sự kiện gốc hoặc tự sửa nhật ký |
| Người kiểm tra | Đọc chuỗi chứng từ và bút toán theo phân quyền | Ghi nhận nghiệp vụ thay các bên |

Trong mô hình học tập, hai xác nhận cùng chứng từ phải đến từ hai tài khoản khác nhau, được phân công lần lượt cho nguồn và đích. Quyền quản trị hệ thống không mặc nhiên là quyền nghiệp vụ để ký cả hai đầu. Nếu một người thay ca cho người khác, ghi nhận người thực hiện thật và căn cứ ủy quyền giả lập, không dùng chung tài khoản.

Kiểm tra quyền tại thời điểm ghi sự kiện, không chỉ tại lúc mở màn hình. Tài khoản đã bị thu hồi quyền không được tiếp tục xác nhận từ một cửa sổ cũ. Nhật ký vẫn giữ nguyên danh tính người đã xác nhận hợp lệ trước khi quyền bị thu hồi.

Phạm vi dữ liệu màn hình chỉ cần chứng từ, dòng hàng và thông tin sổ cần đối soát. Không mở quyền đọc hồ sơ người bệnh hoặc kết quả chỉ vì người dùng có quyền xem chuyển kho.

## 7. Ví dụ hoàn chỉnh: đối soát hai chứng từ giữa ba nút sổ

### 7.1. Dữ kiện đầu kỳ

Dùng duy nhất mã hàng giả lập `MH-SIM-01`, đơn vị `DV-SO`, không có nghiệp vụ khác ngoài những sự kiện được liệt kê.

| Nút sổ | Số dư đầu kỳ | Giữ chỗ đầu kỳ |
|---|---:|---:|
| `KT-SIM` | 120 | 0 |
| `Q-SIM` | 20 | 0 |
| `TK-SIM` | 10 | 0 |
| Trung gian | 0 | Không áp dụng |

Tổng đầu kỳ là `120 + 20 + 10 = 150 DV-SO`.

### 7.2. Chứng từ `CK-SIM-001`: nguồn `KT-SIM`, đích `Q-SIM`

Lượng duyệt là 30. Tài khoản gửi và nhận là hai tài khoản giả lập riêng biệt.

| Mốc sự kiện đã hoàn tất | KT-SIM | Giữ chỗ tại KT-SIM | Khả dụng KT-SIM | Q-SIM | TK-SIM | Trung gian CK-SIM-001 |
|---|---:|---:|---:|---:|---:|---:|
| Đầu kỳ | 120 | 0 | 120 | 20 | 10 | 0 |
| Duyệt, giữ chỗ 30 | 120 | 30 | 90 | 20 | 10 | 0 |
| Đầu gửi xác nhận 30 | 90 | 0 | 90 | 20 | 10 | 30 |
| Đầu nhận xác nhận thêm 28 | 90 | 0 | 90 | 48 | 10 | 2 |
| Đầu nhận xác nhận thêm 2 | 90 | 0 | 90 | 50 | 10 | 0 |

Ở mốc nhận 28, tổng bảo toàn là `90 + 48 + 10 + 2 = 150`. Chứng từ chưa hoàn tất; không được tăng số dư quầy thêm 2 chỉ để làm báo cáo hết lệch. Hai đơn vị còn lại là **khoản sổ chưa đối soát**, không phải kết luận về nguyên nhân hoặc tình trạng thực tế của hàng.

Ở nhánh chính, đầu nhận tạo xác nhận mới `ACK-N-SIM-002` với lượng nhận thêm 2. Hệ thống giữ nguyên xác nhận nhận 28 trước đó. Tổng nhận lũy kế bằng 30, trung gian bằng 0; sau kiểm tra hồ sơ chênh lệch không còn mở, phiếu được đánh dấu `RECONCILED`.

### 7.3. Chứng từ `CK-SIM-002`: nguồn `Q-SIM`, đích `TK-SIM`

Chỉ tiếp tục nhánh chính đã nhận đủ ở trên. Lập chứng từ riêng cho lượng 12. Sau duyệt, đầu gửi tại `Q-SIM` xác nhận 12; đầu nhận tại `TK-SIM` xác nhận 12 bằng tài khoản khác.

| Mốc sự kiện | KT-SIM | Q-SIM | TK-SIM | Tổng trung gian |
|---|---:|---:|---:|---:|
| Trước CK-SIM-002 | 90 | 50 | 10 | 0 |
| Xác nhận gửi 12 | 90 | 38 | 10 | 12 |
| Xác nhận nhận 12 | 90 | 38 | 22 | 0 |

Tổng cuối kỳ là `90 + 38 + 22 = 150`. Hai phiếu hoàn tất độc lập. Nếu phiếu thứ hai chưa có xác nhận nhận, phiếu thứ nhất vẫn giữ trạng thái đã đối soát, không bị “mở lại” chỉ vì có chứng từ tiếp theo từ quầy.

### 7.4. Nhánh thay thế: sai dữ liệu xác nhận gửi

Nhánh này quay lại mốc `CK-SIM-001` đã nhận 28, còn 2 trên sổ trung gian. **Không cộng dồn với nhánh chính và không chạy tiếp CK-SIM-002.**

Giả sử hai đầu rà soát trên dữ liệu giả lập và thống nhất rằng số gửi gốc 30 đã được nhập sai; lượng sổ hợp lệ phải là 28. Người xử lý lập điều chỉnh liên kết xác nhận gửi gốc cho 2 đơn vị còn trên trung gian. Chỉ sau khi đủ phê duyệt và xác nhận rà soát hai đầu theo quy ước, hệ thống ghi:

```text
KT-SIM:                +2
Trung gian CK-SIM-001:  −2
Q-SIM:                  0
```

Khi đó:

- Số gửi gốc vẫn là 30 trong lịch sử.
- Điều chỉnh hoàn sổ về nguồn là 2.
- Số nhận vẫn là 28, không có xác nhận nhận bổ sung 2.
- Chờ đối soát: `30 − 28 − 2 = 0`.
- Số dư: `KT-SIM = 92`, `Q-SIM = 48`, `TK-SIM = 10`; tổng vẫn là 150.

Hồ sơ chênh lệch ghi rõ cách giải quyết bằng điều chỉnh, người duyệt và liên kết bút toán. Không sửa số gửi gốc từ 30 thành 28. Nếu nhận bổ sung 2 đã thành công trước đó thì trung gian không còn đủ 2 để hoàn nguồn; phương án điều chỉnh này phải bị chặn và yêu cầu rà soát lại, không được tự áp dụng đồng thời cả hai nhánh.

### 7.5. Bộ đầu ra nghiệm thu và lý do thiết kế

Bộ sản phẩm phân tích cho ca này gồm bảng số dư theo sự kiện ở mục 7.2–7.3, dữ liệu chi tiết ở mục 6.1 và các tiêu chí dưới đây. Mẫu JSON ở mục 6.1 là mô hình riêng của bài học, không phải tài nguyên FHIR đã được kiểm định. Báo cáo kết thúc **nhánh chính** phải thể hiện đủ:

| Chứng từ | Nguồn → đích | Gửi gốc | Các lần nhận thêm | Hoàn sổ về nguồn | Còn mở | Kết quả |
|---|---|---:|---|---:|---:|---|
| `CK-SIM-001` | `KT-SIM → Q-SIM` | 30 | 28 và 2 | 0 | 0 | `RECONCILED` sau kiểm tra hồ sơ |
| `CK-SIM-002` | `Q-SIM → TK-SIM` | 12 | 12 | 0 | 0 | `RECONCILED` sau kiểm tra hồ sơ |

Với từng chứng từ, chi tiết phải dẫn được tới mã xác nhận gửi, từng mã xác nhận nhận, tài khoản đúng đầu, phiên bản được duyệt và các bút toán liên kết. Số dư cuối là `KT-SIM 90 / Q-SIM 38 / TK-SIM 22 / trung gian 0`; giữ chỗ đã giải phóng hết. Nhánh thay thế chỉ xuất báo cáo `CK-SIM-001` với `gửi gốc 30 / nhận 28 / điều chỉnh 2 / còn mở 0`, giữ riêng kết quả `92 / 48 / 10`, không ghép với báo cáo nhánh chính.

**Tiêu chí chấp nhận Given–When–Then:**

| Mã | Given: điều kiện đầu vào | When: sự kiện | Then: kết quả kiểm chứng |
|---|---|---|---|
| `AC-01` | `CK-SIM-001` đã duyệt 30, giữ chỗ 30, đúng phiên bản; tài khoản có quyền nguồn | Xác nhận gửi thành công | KT giảm 30, giữ chỗ giảm 30, trung gian tăng 30; Q chưa tăng; một xác nhận gửi và bút toán cân bằng cùng được lưu |
| `AC-02` | Trung gian 30; tài khoản nhận thuộc Q, khác tài khoản gửi | Nhận thêm 28 thành công | Q tăng từ 20 lên 48, trung gian còn 2, nhận lũy kế 28; không được đóng phiếu |
| `AC-03` | Lần nhận 28 đã ghi sổ nhưng màn hình mất phản hồi | Gửi lại cùng mã thao tác và cùng nội dung | Trả kết quả cũ; Q vẫn 48, trung gian vẫn 2; không thêm xác nhận hoặc bút toán nhận |
| `AC-04` | Trung gian còn 2; hồ sơ rà soát đủ điều kiện kết thúc | Nhận thêm 2 ở nhánh chính | Nhận lũy kế 30, Q bằng 50, trung gian bằng 0; đóng hồ sơ theo quyền rồi mới đánh dấu đối soát hoàn tất |
| `AC-05` | Quay lại mốc nhận 28; điều chỉnh 2 đã đủ phê duyệt và xác nhận rà soát hai đầu | Ghi điều chỉnh hoàn nguồn ở nhánh thay thế | KT bằng 92, Q bằng 48, trung gian 0; gửi gốc vẫn 30, nhận vẫn 28; tổng 150 và lịch sử gốc không đổi |
| `AC-06` | Nhận bổ sung 2 đã ghi thành công trước yêu cầu điều chỉnh cùng 2 | Yêu cầu điều chỉnh đến sau | Từ chối do phần trung gian không còn; không hoàn nguồn thêm 2; ghi nhận kết quả từ chối và yêu cầu rà soát lại |
| `AC-07` | Tài khoản chỉ có quyền nguồn, hoặc quyền đích vừa bị thu hồi | Yêu cầu xác nhận nhận từ cửa sổ cũ | Từ chối tại thời điểm ghi sự kiện; không thay số dư, không coi là xác nhận nhận hợp lệ |

Bốn quyết định thiết kế làm cho bộ đầu ra kiểm chứng được:

1. **Tách hai chứng từ và hai đầu xác nhận:** mỗi quan hệ nguồn–đích có trách nhiệm độc lập, nên xác nhận của Q trên phiếu thứ nhất không ký thay TK trên phiếu thứ hai.
2. **Dùng sổ trung gian theo dòng:** giữ được 2 đơn vị chưa khớp mà không tự ghi tăng đích hoặc suy đoán nguyên nhân thực tế. Giữ chỗ không được cộng vào tổng vì vẫn nằm trong số dư nguồn.
3. **Nhận theo lượng tăng thêm và chống lặp:** giữ nguyên lần 28, thêm lần 2 bằng sự kiện mới; mã thao tác lặp không tạo lượng mới, còn phiên bản và giới hạn trung gian ngăn hai thao tác cạnh tranh cùng thành công.
4. **Điều chỉnh có liên kết, không ghi đè:** báo cáo phân biệt được 30 gửi gốc với 2 hoàn sổ, thay vì làm mất trách nhiệm ban đầu bằng việc sửa 30 thành 28. Lượng đã được ghi nhận tại đích không thuộc nhánh hoàn phần còn ở trung gian.

## 8. Ngoại lệ mà yêu cầu nghiệp vụ phải nói rõ

### 8.1. Bấm lại hoặc mất phản hồi

Ví dụ đầu nhận xác nhận thêm 28, hệ thống đã ghi sổ nhưng phản hồi không tới màn hình. Người dùng bấm thử lại cùng mã thao tác:

- Hệ thống trả lại kết quả đã có cho cùng mã, không tạo bút toán mới.
- Cùng mã nhưng khác số lượng hoặc dòng phải bị từ chối là yêu cầu không nhất quán.
- Đổi sang mã thao tác mới không được xem là cách khắc phục mặc định khi chưa biết lần trước có thành công hay không.

Khóa chống lặp nên gắn với phạm vi nghiệp vụ cụ thể, chẳng hạn `scopeId + transferId + lineId + action + requestId`. Đồng thời, thao tác gửi phải có ràng buộc chỉ một xác nhận gửi gốc cho dòng. Chống lặp thông điệp không thay thế kiểm tra ràng buộc nghiệp vụ.

### 8.2. Hai người nhận cùng lúc

Giả sử trung gian còn 2 và hai phiên cùng nhập nhận thêm 2. Chỉ một phiên được ghi thành công; phiên còn lại phải nhận lại số dư mới và thông báo xung đột. Nếu cả hai chỉ kiểm tra trên ảnh chụp dữ liệu cũ, số nhận có thể vượt số gửi.

Một phiên bản chứng từ hoặc dòng được dùng để phát hiện thay đổi đồng thời. Kiểm tra phiên bản, giới hạn lượng nhận và cập nhật sổ phải nằm trong cùng thao tác nhất quán. Không dựa vào việc “đã ẩn nút trên giao diện” để ngăn ghi nhận trùng.

### 8.3. Hủy trước xác nhận gửi

Nếu phiếu còn nháp, hủy không có bút toán số lượng. Nếu đã giữ chỗ nhưng chưa gửi, hủy giải phóng giữ chỗ đúng một lần; số dư nguồn không tăng thêm vì trước đó chưa hề giảm. Phiếu hủy không thể tiếp nhận một xác nhận gửi tới muộn từ cửa sổ cũ.

### 8.4. Đầu nhận từ chối hoặc chưa thống nhất

Đầu nhận có thể ghi nhận ý kiến chưa chấp nhận trên chứng từ. Ý kiến này mở hồ sơ chênh lệch và phân công người rà soát, không tự ghi lượng nhận bằng 0 để kết thúc phiếu, cũng không tự hoàn tất một bút toán đảo.

Hồ sơ cần thể hiện lượng đang mở, hai ý kiến xác nhận, người chịu trách nhiệm xử lý và kết quả giải quyết. Việc qua thời hạn rà soát nội bộ chỉ tạo cảnh báo cho người được phân công, không tự tạo xác nhận thay họ.

### 8.5. Đã đối soát nhưng phát hiện sai

Không sửa hoặc xóa xác nhận đã tạo số dư. Tạo chứng từ điều chỉnh riêng tham chiếu sự kiện gốc, có lý do và phê duyệt theo phạm vi quyền. Nếu liên quan đến phần đã ghi nhận tại đích, phải xác định số dư đích và các chứng từ tiếp theo bị ảnh hưởng trước khi cho phép bút toán mới.

Bài không quy định một thao tác đảo chung cho mọi trường hợp. Riêng nhánh hoàn nguồn ở mục 7.4 chỉ dùng phần **còn trên sổ trung gian**, không dùng để đảo phần đã được đầu nhận xác nhận. Ranh giới này ngăn một chức năng “hủy chuyển” làm tăng tổng sổ ngoài ý muốn.

## 9. Phần giá trị nội bộ và viện phí: tách ranh giới

Trong bài tập, mỗi `DV-SO` được gán **10 điểm giá trị sổ giả lập**, không phải giá mua, giá bán, tiền thật hay đơn giá thuốc. Đây chỉ là cách kiểm tra bảo toàn một đại lượng phân tích bổ sung, không phải hướng dẫn kế toán hoặc định giá.

Với nhánh chính:

| Mốc | Giá trị tại các nút | Giá trị trung gian | Tổng điểm |
|---|---|---:|---:|
| Đầu kỳ | KT 1.200; Q 200; TK 100 | 0 | 1.500 |
| CK-SIM-001 đã gửi 30, chưa nhận | KT 900; Q 200; TK 100 | 300 | 1.500 |
| CK-SIM-001 nhận 28 | KT 900; Q 480; TK 100 | 20 | 1.500 |
| Hoàn tất hai chứng từ của nhánh chính | KT 900; Q 380; TK 220 | 0 | 1.500 |

Sổ trung gian về số lượng phải đối soát cùng dấu vết giá trị giả lập tương ứng. Không xóa phần giá trị trung gian khi số lượng vẫn chưa giải quyết.

Một lần chuyển nội bộ giữa ba nút thuộc cùng chủ thể giả lập **không phân bổ viện phí cho người bệnh hoặc bên bảo hiểm**. Phần người bệnh chịu, phần bên chi trả chịu và khoản cơ sở tự chịu thuộc chứng từ nghiệp vụ khác, có căn cứ riêng. Hệ thống không được tự tạo hóa đơn, khoản phải thu hoặc yêu cầu quyền lợi bảo hiểm chỉ từ việc một tủ khoa đã xác nhận nhận trên sổ.

Nếu sau này tích hợp với phân hệ chi phí, cần xác định rõ sự kiện nào chỉ chuyển nơi ghi nhận nội bộ và sự kiện nào thực sự đủ điều kiện phát sinh nghĩa vụ tài chính trong mô hình của cơ sở. Không suy ra nghĩa vụ thanh toán từ nhãn “đã nhận” của chứng từ chuyển kho.

## 10. Màn hình và báo cáo phục vụ đối soát

### 10.1. Màn hình chi tiết chứng từ

Nên tách rõ ba nhóm thông tin:

1. **Nội dung được duyệt:** nguồn, đích, dòng, lượng và phiên bản.
2. **Hai đầu xác nhận:** người gửi, số gửi gốc; từng lần nhận thêm; thời điểm và mã sự kiện.
3. **Kết quả sổ:** lượng giữ chỗ, lượng trung gian còn mở, các điều chỉnh và trạng thái đối soát.

Không dùng một cột “số lượng chuyển” cho cả lượng đề nghị, lượng gửi và lượng nhận. Người đọc phải thấy ngay `đã gửi 30 / đã nhận 28 / điều chỉnh 0 / còn mở 2` mà không cần cộng thủ công từ ghi chú tự do.

Nút thao tác cần phụ thuộc cả trạng thái, phạm vi quyền và phiên bản hiện tại. Thông báo lỗi phải giữ nguyên dữ liệu người dùng vừa nhập để họ đối chiếu, đồng thời cho biết sự kiện nào đã được ghi nhận hoặc vì sao chưa ghi.

### 10.2. Báo cáo hàng chờ đối soát

Các cột tối thiểu gồm mã phiếu, nguồn, đích, dòng hàng giả lập, số gửi gốc, tổng nhận, tổng điều chỉnh, lượng còn mở, tài khoản phụ trách, trạng thái hồ sơ và mốc ghi sổ gần nhất.

Hai chỉ số cần tách biệt:

- **Phiếu chưa có xác nhận đầu nhận:** chưa có bản ghi nhận thành công nào.
- **Phiếu còn lượng chưa đối soát:** số dư trung gian lớn hơn 0, kể cả khi đã nhận một phần.

Ngoài ra, báo cáo kiểm tra dữ liệu phải phát hiện được trường hợp số dư trung gian bằng 0 nhưng hồ sơ chênh lệch vẫn mở, hoặc tổng số dư không còn bằng 150 trong bộ tình huống. Một trạng thái đẹp trên màn hình không thay thế việc đối chiếu sự kiện và bút toán.

## 11. Những quyết định BA cần chốt với bên đặt bài toán

Trước khi coi yêu cầu đã đủ rõ để phát triển, cần có câu trả lời được ghi nhận cho các điểm sau:

- Những cặp nút nào được phép lập chứng từ và ai quản lý danh sách phạm vi quyền?
- Duyệt có tạo giữ chỗ ngay hay không? Nếu không, quy tắc cạnh tranh số dư tại thời điểm gửi là gì?
- Xác nhận gửi là một lần cho toàn dòng như bài này hay có mô hình chia nhiều lần riêng?
- Có nhận từng phần không? Giới hạn và cách tổng hợp các lần nhận được trình bày thế nào?
- Hai tài khoản xác nhận có bắt buộc khác nhau không, và xử lý thay ca hoặc ủy quyền ra sao?
- Trạng thái nào cho sửa; trạng thái nào chỉ cho điều chỉnh bằng chứng từ mới?
- Ai quyết định phương án xử lý chênh lệch; điều kiện nào cho phép đóng hồ sơ?
- Bút toán nào xảy ra cùng lúc với sự kiện nào, và bằng chứng nào cho biết thao tác đã thành công?
- Phần giá trị có chỉ phục vụ đối soát nội bộ hay còn kết nối phân hệ khác? Ranh giới viện phí được bảo vệ bằng điều kiện nào?

Các câu trả lời phải nhất quán với các công thức bảo toàn, phân quyền hai đầu và lịch sử không bị ghi đè. Bài toán hoàn chỉnh không dừng ở hai nút “gửi” và “nhận”: nó phải giải thích được từng lượng đang nằm ở sổ nào, ai đã xác nhận, sự kiện nào tạo ra số dư và vì sao một khoản chênh lệch được coi là đã giải quyết.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đầu gửi xác nhận 30 thì tự tăng Q thêm 30 | Gộp hai trách nhiệm thành một; báo cáo che mất việc đầu nhận chưa xác nhận | Sai: tăng thẳng Q. Đúng: giảm KT, tăng trung gian 30; chỉ tăng Q theo từng xác nhận nhận hợp lệ |
| Cộng cả giữ chỗ 30 vào tổng 150 | Nhầm hạn chế khả dụng với lượng sổ mới, làm tổng báo cáo thành 180 | Giữ số dư nguồn 120 khi duyệt; tính khả dụng 90 và giữ tổng bảo toàn vẫn 150 |
| Sau khi nhận 28, nhập lần sau là 30 để thể hiện tổng lũy kế | Màn hình không phân biệt tổng với lượng nhận thêm; yêu cầu mới vượt phần trung gian còn 2 | Gắn nhãn “nhận thêm lần này”, hiển thị riêng tổng 28 và giới hạn còn 2; lần sau chỉ nhập 2 |
| Mất phản hồi thì đổi mã thao tác và gửi lại ngay | Không biết lần trước đã ghi sổ; dễ có hai sự kiện hợp lệ về kỹ thuật nhưng trùng ý định | Tra lại hoặc gửi lại đúng mã và nội dung; trả kết quả đã có, đồng thời kiểm tra ràng buộc số lượng hiện tại |
| Hai phiên đều dựa trên số dư trung gian 2 cũ để nhận thêm 2 | Chỉ kiểm tra ở giao diện; có thể nhận thành 4 và làm trung gian âm | Kiểm tra phiên bản, lượng còn lại và quyền trong cùng lần ghi nhất quán; chỉ một phiên thành công, phiên kia phải đọc lại |
| Sửa gửi gốc 30 thành 28 hoặc bấm hủy sau khi đã nhận 28 | Xóa nguyên nhân tạo số dư; dễ hoàn nguồn cả 30 trong khi Q đã tăng 28 | Giữ xác nhận gốc; nếu đủ phê duyệt, chỉ hoàn 2 còn ở trung gian bằng điều chỉnh liên kết; phần đã tại đích cần luồng riêng |
| Cho tài khoản quản trị ký cả hai đầu và tự đóng hồ sơ khi trung gian bằng 0 | Đồng nhất quyền kỹ thuật với quyền nghiệp vụ và đồng nhất cân số với xong rà soát | Kiểm tra tài khoản khác nhau, đúng đầu; chặn đóng nếu còn hồ sơ mở, dù trung gian bằng 0; lưu quyết định kết thúc theo quyền |

## Bài thực hành

Tất cả bài dưới đây dùng dữ liệu giả lập độc lập, cùng phạm vi sổ của từng bài và đơn vị `DV-SO`. Không ghép số dư giữa các bài hoặc cộng các nhánh lựa chọn. Chỉ phân tích sự kiện phần mềm, không suy luận hoạt động thực tế của hàng.

### Bài 1. Lập bảng số dư từ chuỗi xác nhận

Mã `MH-BT-01` có đầu kỳ `KT-SIM 80 / Q-SIM 15 / TK-SIM 5`, trung gian và giữ chỗ đều 0. Phiếu `CK-BT-01` chuyển sổ 25 từ KT sang Q. Chuỗi sự kiện thành công là duyệt giữ chỗ 25, xác nhận gửi 25, nhận thêm 20, rồi nhận thêm 5. Hai đầu do hai tài khoản được phân quyền khác nhau xác nhận; không có hồ sơ chênh lệch mở hoặc điều chỉnh.

**Đầu ra:** bảng từng mốc gồm số dư ba nút, giữ chỗ và khả dụng tại KT, trung gian; tính tổng bảo toàn tại mọi mốc và chỉ rõ mốc sớm nhất đủ điều kiện đối soát hoàn tất.

### Bài 2. Phản hồi thất lạc và yêu cầu không nhất quán

Mã `MH-BT-02` đầu kỳ `KT 0 / Q 30 / TK 0`, không giữ chỗ. Phiếu `CK-BT-02` từ Q sang TK đã gửi 10 và nhận thêm 4 thành công với mã thao tác `REQ-N-01`. Phản hồi của lần nhận bị thất lạc. Ở mốc hiện tại `Q 20 / TK 4 / trung gian 6`:

1. Gửi lại `REQ-N-01` với cùng nội dung nhận thêm 4.
2. Sau đó gửi `REQ-N-01` nhưng sửa lượng thành 5.
3. Sau đó gửi mã mới `REQ-N-02` xin nhận thêm 7.

Các yêu cầu cùng dòng và đúng quyền, không có sự kiện nào khác.

**Đầu ra:** quyết định cho cả ba yêu cầu, số xác nhận nhận đã ghi sổ sau cùng, số dư cuối và lý do phiếu đã hoặc chưa được đóng. Phân biệt việc trả lại kết quả cũ với việc ghi nhận mới.

### Bài 3. Nhận bổ sung cạnh tranh với điều chỉnh

Mã `MH-BT-03` đầu kỳ `KT 40 / Q 17 / TK 3`. Phiếu `CK-BT-03` từ KT sang Q đã gửi 6, nhận 4; hiện tại `KT 34 / Q 21 / TK 3 / trung gian 2`. Hồ sơ `EX-BT-03` đang mở. Hai yêu cầu cạnh tranh cùng xuất phát từ phiên bản hiện tại:

- `N-BT-03`: đầu nhận có quyền xin nhận thêm 2.
- `DC-BT-03`: đề nghị hoàn 2 về nguồn đã đủ phê duyệt và xác nhận rà soát hai đầu trên phiên bản đó.

**Đầu ra:** mô tả riêng hai khả năng yêu cầu nào ghi thành công trước, số dư cuối mỗi khả năng, lịch sử gửi/nhận/điều chỉnh và kết quả từ chối của yêu cầu đến sau. Nêu điều kiện để đóng `EX-BT-03` rồi đóng phiếu; không gộp hai phương án thành một chuỗi thành công.

### Bài 4. Thiết kế kiểm thử quyền và hủy trước gửi

Mã `MH-BT-04` có `KT 0 / Q 2 / TK 18`. Phiếu `CK-BT-04` chuyển sổ 8 từ TK sang Q, đang `RESERVED`, phiên bản 2, giữ chỗ tại TK là 8. `U-G` là tài khoản đầu gửi được phân công tại TK; `U-N` là tài khoản đầu nhận được phân công tại Q. Hai tài khoản khác nhau; tài khoản `U-H` có quyền hủy trước gửi. **Mỗi ca kiểm thử độc lập đều khôi phục đúng mốc trên** trước khi thực hiện.

**Đầu ra:** viết năm tiêu chí Given–When–Then: (1) `U-G` vừa bị thu hồi quyền nhưng gửi từ cửa sổ cũ; (2) `U-N` thử ký đầu gửi; (3) `U-G` gửi thành công rồi thử ký đầu nhận; (4) `U-H` hủy trước gửi rồi gửi lại cùng mã yêu cầu hủy; (5) `U-H` hủy thành công trước khi yêu cầu gửi phiên bản 2 tới muộn. Với mỗi ca, ghi tác động tới số dư, giữ chỗ và dấu vết cần kiểm tra.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng kết quả:

| Mốc | KT | Giữ chỗ KT | Khả dụng KT | Q | TK | Trung gian | Tổng bảo toàn |
|---|---:|---:|---:|---:|---:|---:|---:|
| Đầu kỳ | 80 | 0 | 80 | 15 | 5 | 0 | 100 |
| Duyệt 25 | 80 | 25 | 55 | 15 | 5 | 0 | 100 |
| Gửi 25 | 55 | 0 | 55 | 15 | 5 | 25 | 100 |
| Nhận thêm 20 | 55 | 0 | 55 | 35 | 5 | 5 | 100 |
| Nhận thêm 5 | 55 | 0 | 55 | 40 | 5 | 0 | 100 |

Giữ chỗ không làm tăng tổng. Chỉ sau lần nhận thêm 5 và kiểm tra xác nhận, bút toán, hồ sơ mới đủ điều kiện đối soát hoàn tất: trước đó còn 5 trên trung gian.

**Bài 2.** Yêu cầu 1 trả lại kết quả thành công cũ, không thêm bản ghi nhận hoặc bút toán. Yêu cầu 2 bị từ chối vì cùng mã nhưng khác nội dung; không được diễn giải là sửa xác nhận cũ. Yêu cầu 3 bị từ chối vì 7 vượt phần còn lại 6 dù mã mới. Cuối cùng vẫn chỉ có **một** xác nhận nhận đã ghi sổ với lượng 4; `KT 0 / Q 20 / TK 4 / trung gian 6`, tổng 30. Phiếu chưa đóng vì còn 6 chưa đối soát; việc thử lại không phải bằng chứng rằng đầu nhận đã chấp nhận đủ 10.

**Bài 3.** Hai kết quả loại trừ nhau:

| Yêu cầu thành công trước | Số dư sau khi xử lý | Lịch sử hợp lệ | Yêu cầu còn lại |
|---|---|---|---|
| `N-BT-03` nhận thêm 2 | `KT 34 / Q 23 / TK 3 / trung gian 0` | Gửi gốc 6, hai lần nhận 4 và 2, điều chỉnh 0 | `DC-BT-03` bị chặn vì phiên bản đã đổi và không còn trung gian để hoàn; không ghi điều chỉnh |
| `DC-BT-03` hoàn nguồn 2 | `KT 36 / Q 21 / TK 3 / trung gian 0` | Gửi gốc 6, nhận 4, điều chỉnh hoàn nguồn 2 | `N-BT-03` bị chặn vì phiên bản đã đổi và lượng còn lại bằng 0; không ghi xác nhận nhận thêm |

Cả hai tổng đều là 60. Kiểm tra phiên bản và phần trung gian phải gắn với lần ghi để không có kết quả kép. Giữ lịch sử yêu cầu từ chối, không sửa gửi gốc 6 thành 4. Trung gian bằng 0 chưa tự đóng `EX-BT-03`: người được giao phải rà soát kết quả thắng, hủy hiệu lực phương án lỗi thời, ghi cách giải quyết và hoàn tất xác nhận theo quyền rồi mới đóng hồ sơ và đánh dấu phiếu `RECONCILED`.

**Bài 4.** Mỗi hàng sau là một ca độc lập từ mốc `RESERVED` đã nêu:

| Ca | Given–When–Then và tác động | Dấu vết kiểm tra |
|---|---|---|
| 1 | Given `U-G` bị thu hồi quyền; When gửi phiên bản 2; Then từ chối, giữ `TK 18 / Q 2 / trung gian 0 / giữ chỗ 8` | Danh tính, quyền tại thời điểm xử lý, lý do từ chối; không có xác nhận gửi hoặc bút toán thành công |
| 2 | Given `U-N` chỉ được phân công đầu nhận Q; When ký đầu gửi TK; Then từ chối, số dư và giữ chỗ không đổi | Phạm vi quyền không khớp nguồn; một quyền tại đích không ký thay nguồn |
| 3 | Given `U-G` còn quyền nguồn; When gửi 8 thành công rồi thử nhận; Then sau gửi `TK 10 / Q 2 / trung gian 8 / giữ chỗ 0`, lần nhận bị từ chối | Có một xác nhận gửi; không có xác nhận nhận của `U-G`, vì sai đầu và trùng tài khoản gửi |
| 4 | Given chưa gửi; When `U-H` hủy rồi lặp cùng mã và nội dung; Then `CANCELLED`, giữ chỗ 0, `TK 18 / Q 2 / trung gian 0` sau cả hai lần | Chỉ một lần giải phóng giữ chỗ; lần lặp trả kết quả cũ, không tăng TK thêm 8 |
| 5 | Given hủy đã thành công; When gửi phiên bản 2 tới muộn; Then từ chối do trạng thái/phiên bản không còn hợp lệ, giữ `TK 18 / Q 2 / trung gian 0 / giữ chỗ 0` | Liên kết kết quả hủy và yêu cầu gửi bị từ chối; không tạo xác nhận gửi sau hủy |

Các ca luôn giữ tổng số dư cộng trung gian bằng 20. Ghi nhận một yêu cầu bị từ chối trong nhật ký không đồng nghĩa đã tạo xác nhận nghiệp vụ thành công.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có xác nhận đầu gửi chưa đủ để tăng số dư đích và kết luận hai đầu đã khớp?
2. Trung gian bằng 0 nhưng hồ sơ chênh lệch còn mở có đủ để đặt trạng thái `RECONCILED` không? Vì sao?
3. Vì sao điều chỉnh hoàn nguồn phải giữ số gửi gốc và tham chiếu sự kiện cũ thay vì sửa trực tiếp số đó?
4. Lượng giữ chỗ khác số dư trung gian thế nào, và đại lượng nào xuất hiện trong công thức bảo toàn?
5. Quyền xem chuyển nội bộ có tự cấp quyền xem hồ sơ người bệnh hoặc tự tạo khoản người bệnh/bảo hiểm phải trả không?
6. Một báo cáo ghi “nhận 30” có thể gây hiểu nhầm nào nếu không nói rõ đó là lượng nhận thêm hay tổng lũy kế? Nên trình bày thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Xác nhận gửi chỉ thể hiện cam kết dữ liệu phía nguồn. Đích chỉ tăng theo xác nhận nhận hợp lệ của phía đích; trung gian giữ lượng chưa được đối soát để không tự suy diễn một xác nhận còn thiếu.
2. Không. Cân số lượng chỉ là một điều kiện; hồ sơ mở có thể còn việc giải trình, phê duyệt hoặc quyết định xử lý. Phải hoàn tất rà soát và dấu vết theo quyền trước khi đóng phiếu.
3. Số gửi gốc giải thích bút toán đã tạo số dư và trách nhiệm ban đầu. Điều chỉnh liên kết giữ được chuỗi gốc–lý do–phê duyệt–bút toán mới; sửa đè làm mất khả năng tái dựng và dễ áp dụng hoàn nguồn hai lần.
4. Giữ chỗ vẫn nằm trong số dư nguồn và chỉ giảm khả dụng; trung gian là số dư riêng phát sinh sau xác nhận gửi. Công thức cộng số dư các nút với trung gian, không cộng thêm giữ chỗ để tránh đếm hai lần.
5. Không. Chứng từ chuyển nội bộ chỉ cần dữ liệu sổ theo quyền hai đầu; quyền hồ sơ người bệnh và căn cứ tài chính nằm ngoài phạm vi này. Nhãn “đã nhận” không đủ để sinh hóa đơn hay yêu cầu bảo hiểm.
6. Người dùng có thể nhập 30 sau lần nhận 28 dù chỉ còn 2, dẫn tới yêu cầu vượt lượng. Hiển thị tách `gửi gốc / nhận từng lần / nhận lũy kế / điều chỉnh / còn mở`; ô nhập phải ghi rõ “nhận thêm lần này”.

</details>

## Checklist nghiệm thu

- [ ] Dữ liệu chỉ gồm mã hàng, tài khoản và nút sổ giả lập; không có thông tin người bệnh, thuốc thật, liều dùng hoặc chỉ dẫn tác nghiệp thực tế.
- [ ] Mỗi chứng từ có nguồn khác đích trong cùng phạm vi sổ; chứng từ nối tiếp có mã và cặp xác nhận riêng.
- [ ] Nội dung ảnh hưởng ghi sổ khóa theo phiên bản được duyệt; sửa trước gửi phải giải phóng giữ chỗ và duyệt lại phiên bản mới.
- [ ] Hai tài khoản xác nhận khác nhau, đúng quyền từng đầu tại thời điểm ghi; ca thu hồi quyền và ký sai đầu đều bị chặn.
- [ ] Bảng thử giữ chỗ không cộng lượng giữ chỗ vào tổng và không tăng số dư khi giải phóng giữ chỗ.
- [ ] Mỗi xác nhận gửi/nhận tạo bút toán cân bằng và trạng thái nhất quán; không có trường hợp chỉ cập nhật một phía rồi báo thành công.
- [ ] Màn hình tách nhận thêm với tổng nhận; mọi dòng thỏa `gửi gốc − nhận − hoàn nguồn = trung gian ≥ 0` trong mô hình này.
- [ ] Lặp cùng mã và nội dung trả đúng kết quả cũ; cùng mã khác nội dung bị từ chối, không ghi thêm xác nhận/bút toán.
- [ ] Hai yêu cầu cạnh tranh không cùng tiêu dùng một lượng trung gian; ca nhận–điều chỉnh cạnh tranh chỉ cho một phương án thành công.
- [ ] Hủy trước gửi giải phóng giữ chỗ đúng một lần và chặn gửi tới muộn; sau gửi không có hủy xóa lịch sử.
- [ ] Điều chỉnh tham chiếu sự kiện gốc, đủ phê duyệt và rà soát hai đầu; không đóng phiếu khi hồ sơ chênh lệch còn mở hoặc dòng còn lệch.
- [ ] Báo cáo nhánh chính giữ tổng 150 DV-SO và 1.500 điểm; nhánh thay thế được tách riêng, không tự sinh nghĩa vụ viện phí hoặc yêu cầu bảo hiểm.

## Tài liệu tham khảo

Các nguồn được dùng để tra cứu mô hình thông tin và kiểm soát truy vết, không phải chỉ dẫn thực hiện chuyển hàng ngoài đời. Quy ước hai đầu xác nhận, giữ chỗ, trung gian và trạng thái riêng trong bài là thiết kế học tập; không khẳng định các nguồn bắt buộc đúng quy trình này hoặc đủ căn cứ triển khai tại một cơ sở cụ thể.

1. [HL7 FHIR R5 — SupplyDelivery](https://hl7.org/fhir/R5/supplydelivery.html). Tra cứu cấu trúc sự kiện, định danh, số lượng và các bên liên quan; dùng để đối chiếu ranh giới giữa sự kiện dữ liệu và các đối tượng nghiệp vụ khác, không mặc định là cơ chế hai xác nhận của bài.
2. [HL7 FHIR R5 — InventoryReport](https://hl7.org/fhir/R5/inventoryreport.html). Tra cứu phân biệt báo cáo ảnh chụp số dư (`snapshot`) với báo cáo phần thay đổi (`difference`); hữu ích khi tách số dư hiện tại và lượng biến động, không thay thế đối soát lịch sử.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html). Tra cứu liên kết hoạt động, tác nhân và phiên bản tài nguyên để phân tích dấu vết xác nhận hoặc điều chỉnh. Đây là tài liệu R4 riêng, không phải cam kết mẫu JSON của bài tương thích FHIR R4/R5.
4. [NIST SP 800-53 Rev. 5 — Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final). Tra cứu nhóm kiểm soát truy cập và kiểm toán, đặc biệt phân tách nhiệm vụ, quyền tối thiểu và bảo vệ thông tin nhật ký, để rà soát phân quyền hai đầu và quyền điều chỉnh.
