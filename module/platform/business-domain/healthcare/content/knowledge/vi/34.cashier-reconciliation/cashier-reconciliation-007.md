# Bàn giao các giao dịch đang chờ xác nhận khi kết thúc ca

> **Trọng tâm bài học:** Thiết kế việc bàn giao đúng tập mục công việc đang mở, đúng phiên bản và có nhóm theo dõi liên tục. **Nguyên tắc cốt lõi:** Chỉ sự kiện nhận hợp lệ mới chuyển trách nhiệm theo dõi; việc nhận gói không xác nhận hoàn tất nội dung nghiệp vụ của từng mục.

> **Phạm vi bài học:** Phân tích việc chuyển trách nhiệm theo dõi một hàng đợi nội bộ giả lập giữa hai nhóm làm việc. Trong bài này, “giao dịch” chỉ là **mục công việc trong mô hình**, không phải lệnh thực hiện giao dịch thực tế. Mã định danh đều mờ nghĩa; điểm chỉ dùng để kiểm tra độ đầy đủ của tập mục, không quy đổi thành tiền, quyền lợi hay giá trị khác. Bài không đề cập hệ thống thanh toán, thao tác với tiền, tài khoản hoặc hướng dẫn tài chính, pháp lý, chẩn đoán hay điều trị.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt trạng thái chờ xác nhận của một mục với trạng thái đã nhận bàn giao mục đó.
- Xác định tập mục cần chuyển trách nhiệm tại một mốc chốt logic, bao gồm cả những mục đã tồn tại qua nhiều ca mô phỏng.
- Mô tả gói bàn giao có phiên bản, người chịu trách nhiệm logic, bước tiếp theo và điều kiện kết thúc rõ ràng.
- Xử lý trong mô hình các tình huống nhận lặp, thay đổi sau khi chốt, xác nhận đến muộn và không nhận được phản hồi bàn giao.
- Đối chiếu từng mã và phiên bản thay vì chỉ so sánh số lượng hoặc tổng điểm.
- Giữ nguyên ranh giới giữa hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả khi chuyển một công việc chưa hoàn tất.

## 1. Vì sao mục đang chờ dễ bị bỏ sót ở ranh giới ca?

Một mục đã hoàn tất thường có dấu hiệu kết thúc tương đối rõ. Mục đang chờ lại phụ thuộc vào một sự kiện chưa có: phản hồi nghiệp vụ, kết luận rà soát hoặc bằng chứng đã được kiểm tra. Khi đổi nhóm theo dõi, rủi ro chính là **mất tính liên tục của trách nhiệm**.

Ví dụ, nhóm A đã gửi đề nghị bàn giao nên coi mình hết trách nhiệm; nhóm B mới xem danh sách nên cho rằng chưa chính thức nhận. Trong khoảng trống đó, một phản hồi giả lập đến nhưng không nhóm nào gắn nó với mục cần xử lý. Tình huống ngược lại cũng có thể xảy ra: cả hai nhóm đều cho rằng mình đang phụ trách và tạo hai yêu cầu rà soát cho cùng một mục.

Vì vậy, phân tích bàn giao cần trả lời đồng thời bốn câu hỏi:

1. **Đang chờ điều gì?** Ghi rõ loại bằng chứng hoặc kết luận còn thiếu, không dùng mô tả chung “chờ xử lý”.
2. **Ai đang chịu trách nhiệm theo dõi?** Luôn có một nhóm chịu trách nhiệm logic ở mỗi thời điểm của mô phỏng.
3. **Nhóm nhận cần làm gì tiếp theo?** Bàn giao phải chuyển được ngữ cảnh, không chỉ chuyển mã.
4. **Khi nào việc chuyển trách nhiệm có hiệu lực?** Phải có sự kiện nhận hợp lệ, không suy từ việc đã gửi hoặc đã xem.

“Đã nhận bàn giao” chỉ trả lời câu hỏi thứ tư. Nó không chứng minh nội dung nghiệp vụ của mục đã được xác nhận.

## 2. Các đối tượng cần tách biệt

### 2.1. Đối tượng nghiệp vụ và mục hàng đợi

Trong mô hình vận hành cơ sở y tế, một mục hàng đợi có thể tham chiếu đến các loại đối tượng khác nhau. Không dùng một mã chung để đánh đồng chúng.

| Đối tượng | Ý nghĩa trong bài | Điều cần giữ khi bàn giao |
|---|---|---|
| Hồ sơ người bệnh | Bản ghi định danh giả lập của một người | Mã tham chiếu mờ nghĩa; nếu nghi trùng thì giữ cả hai mã và trạng thái rà soát |
| Lịch hẹn | Một đề nghị hoặc cam kết bố trí thời gian giả lập | Mã lịch hẹn, quan hệ với các lịch liên quan và cờ xung đột đã được ghi nhận |
| Lượt khám | Một đơn vị vận hành cho một lần tiếp nhận giả lập | Mã lượt, không thay bằng mã lịch hẹn hoặc mã hồ sơ |
| Chỉ định dịch vụ | Một yêu cầu dịch vụ trong mô hình | Mã yêu cầu, liên kết đến lượt và trạng thái nghiệp vụ cần được xác minh |
| Kết quả | Một bản ghi đầu ra có thể có nhiều phiên bản | Mã kết quả, phiên bản đang tham chiếu và quan hệ thay thế phiên bản |
| Mục hàng đợi | Đơn vị theo dõi một việc chưa đủ điều kiện kết thúc | Mã mục riêng, lý do chờ, trách nhiệm và bước tiếp theo |
| Gói bàn giao | Ảnh chụp có phiên bản của tập mục dự kiến chuyển trách nhiệm | Tập mã, phiên bản từng mục và kết quả đối chiếu trước khi nhận |

Một lượt có thể có nhiều mục hàng đợi vì mỗi mục chờ một loại xác nhận khác nhau. Ngược lại, một mục rà soát trùng hồ sơ có thể tham chiếu hai hồ sơ giả lập. Số đối tượng được tham chiếu không phải số mục bàn giao.

### 2.2. Ba loại xác nhận độc lập

| Loại xác nhận | Câu hỏi được trả lời | Không được suy ra |
|---|---|---|
| Xác nhận nghiệp vụ của mục | Bằng chứng còn thiếu đã được kiểm tra và ghi nhận chưa? | Không tự xác định nhóm đang theo dõi |
| Xác nhận nhận bàn giao | Nhóm nhận đã nhận đúng tập mục, phiên bản và trách nhiệm chưa? | Không làm mục nghiệp vụ tự hoàn tất |
| Xác nhận đã đọc thông báo | Một thông báo đã được xem chưa? | Không thay thế hai loại xác nhận trên |

Tên hiển thị nên đủ khác nhau, chẳng hạn “Đang chờ bằng chứng”, “Đã nhận trách nhiệm” và “Thông báo đã xem”. Tránh dùng ba nút cùng tên “Xác nhận”.

## 3. Mô hình trạng thái hai lớp

### 3.1. Trạng thái của mục công việc

Đây là quy ước riêng của tình huống học tập, không phải bộ trạng thái bắt buộc cho mọi cơ sở.

- `WAITING_EVIDENCE`: chưa có đủ bằng chứng giả lập để kết luận.
- `NEEDS_REVIEW`: có vấn đề cần một vai trò rà soát trong mô hình.
- `READY_FOR_CHECK`: bằng chứng đã được gắn vào mục nhưng chưa hoàn tất việc kiểm tra.
- `CLOSED_CONFIRMED`: mục đã kết thúc theo kết luận giả lập được ghi nhận.
- `CLOSED_REJECTED`: mục đã kết thúc với kết luận không chấp nhận và có lý do.

Ba trạng thái đầu là trạng thái mở. Hai trạng thái cuối là trạng thái kết thúc. Không được đóng mục chỉ để làm sạch danh sách cuối ca mô phỏng.

### 3.2. Trạng thái của gói bàn giao

- `DRAFT`: tập mục đang được lập, chưa có đề nghị nhận.
- `OFFERED`: đã đưa ra một phiên bản gói cụ thể để nhóm B kiểm tra.
- `ACCEPTED`: nhóm B nhận hợp lệ đúng phiên bản được đối chiếu.
- `RETURNED`: gói cần nhóm A bổ sung hoặc lập lại; phải có lý do.

Một gói đã `ACCEPTED` được giữ nguyên để truy vết. Nếu phát hiện thiếu mục sau đó, tạo gói bổ sung có liên kết đến gói trước; không âm thầm sửa lịch sử nhận.

```mermaid
flowchart TD
    A["Nhóm A lập ảnh chụp tập mục mở"] --> B["Gói DRAFT"]
    B --> C["Gửi phiên bản OFFERED"]
    C --> D{"Đủ ngữ cảnh và khớp phiên bản?"}
    D -->|Không| E["RETURNED kèm lý do"]
    E --> B
    D -->|Có| F{"Có thay đổi kể từ khi đối chiếu?"}
    F -->|Có| G["Lập lại tập chênh lệch và đề nghị mới"]
    G --> C
    F -->|Không| H["ACCEPTED"]
    H --> I["Nhóm B chịu trách nhiệm theo dõi mục còn mở"]
    I --> J["Mục vẫn giữ trạng thái nghiệp vụ riêng"]
```

Quy tắc cốt lõi: nhóm A còn chịu trách nhiệm đối với mục mở cho đến khi sự kiện nhận hợp lệ có hiệu lực. Nếu gói bị trả lại hoặc chưa có phản hồi, trách nhiệm không tự chuyển. Nếu mục đã kết thúc hợp lệ trước khi nhận, mục đó được giải trình là đã kết thúc, không được trình bày như một mục mở đã chuyển.

## 4. Gói bàn giao cần mang theo những gì?

### 4.1. Thông tin cấp gói

| Trường | Mục đích |
|---|---|
| `handover_id` | Nhận diện gói bằng mã mờ nghĩa |
| `offer_revision` | Phân biệt các phiên bản đề nghị của cùng gói |
| `from_group`, `to_group` | Nhóm theo dõi hiện tại và nhóm dự kiến nhận trong mô hình |
| `snapshot_cursor` | Mốc thứ tự sự kiện logic dùng để chốt ảnh chụp |
| `item_refs` | Tập mã mục kèm phiên bản dự kiến nhận |
| `snapshot_count`, `snapshot_points` | Chỉ dấu kiểm tra độ đầy đủ của ảnh chụp |
| `delta_refs` | Các thay đổi có giải trình sau mốc chốt |
| `acceptance_event_ref` | Tham chiếu sự kiện nhận hợp lệ nếu có |
| `return_reason` | Lý do chưa thể nhận, nếu gói bị trả lại |

`cursor` là vị trí trong chuỗi sự kiện giả lập, không phải thời gian thực. Trường này giúp xác định “đã tính đến sự kiện nào”, tránh câu mô tả mơ hồ “dữ liệu mới nhất”.

### 4.2. Thông tin cấp mục

Mỗi mục tối thiểu cần có:

- Mã mục và phiên bản hiện tại.
- Loại đối tượng được tham chiếu cùng các mã mờ nghĩa cần thiết.
- Trạng thái nghiệp vụ đang mở và lý do chờ cụ thể.
- Bằng chứng đã có, bằng chứng còn thiếu và tham chiếu phiên bản của chúng.
- Nhóm đang chịu trách nhiệm logic.
- Hành động theo dõi tiếp theo trong mô hình, chẳng hạn “kiểm tra sự kiện phản hồi được gắn đúng phiên bản”.
- Điều kiện kết thúc được mô tả bằng sự kiện hoặc kết luận có lưu vết.
- Điểm mô phỏng cố định của mục trong bài tập.
- Quan hệ với mục khác nếu có phụ thuộc hoặc nguy cơ trùng lặp.

Không sao chép thông tin nhận dạng, nội dung sức khỏe hay dữ liệu nhạy cảm vào ghi chú bàn giao. Ở đây người học chỉ sử dụng tham chiếu giả lập và mô tả trạng thái công việc. Nếu một nhóm không được phép xem ngữ cảnh cần thiết trong mô hình, ghi nhận vướng mắc phân công; không giải quyết bằng cách mở rộng dữ liệu hiển thị cho mọi nhóm.

## 5. Quy trình bàn giao có thể kiểm chứng

### Bước 1: Xác định phạm vi chốt

Chọn nhóm đang phụ trách, tập trạng thái mở và mốc thứ tự sự kiện. Tập ứng viên phải gồm cả các mục cũ chưa hoàn tất; không chỉ lấy mục được tạo trong ca mô phỏng hiện tại.

Phân biệt hai trường hợp:

- Mục mở đã thuộc trách nhiệm nhóm A: xem xét đưa vào gói.
- Mục có liên quan nhưng thuộc nhóm khác: chỉ giữ quan hệ tham chiếu nếu cần, không nhận vơ rồi chuyển tiếp.

### Bước 2: Chốt ảnh chụp có phiên bản

Ảnh chụp ghi tập cặp `(mã mục, phiên bản)`, số mục và tổng điểm. Sau khi đề nghị được phát hành, ảnh chụp đó không bị thay đổi âm thầm. Các sự kiện mới được đưa vào tập chênh lệch.

Điểm giúp phát hiện một số sai khác nhưng không chứng minh hai tập mục giống nhau. Hai mục cùng có 5 điểm vẫn là hai mục khác nhau. Đối chiếu mã và phiên bản là kiểm tra quyết định.

### Bước 3: Bổ sung ngữ cảnh còn thiếu

Với mỗi mục, kiểm tra lý do chờ, bước theo dõi và điều kiện kết thúc. “Nhóm sau xem tiếp” không đủ để nhận trách nhiệm.

Ví dụ tốt hơn: “Chờ kết luận rà soát quan hệ hai mã hồ sơ giả lập; giữ nguyên hai tham chiếu; khi có kết luận, kiểm tra người ghi nhận logic, phiên bản và lý do trước khi cập nhật trạng thái mục”. Nội dung này mô tả việc theo dõi, không thực hiện gộp hồ sơ.

### Bước 4: Nhóm nhận đối chiếu

Nhóm B kiểm tra:

1. Đúng gói, đúng nhóm đích và đúng phiên bản đề nghị.
2. Không có mã mục trùng trong tập nhận.
3. Từng mục còn mở có phiên bản khớp dữ liệu hiện tại của mô hình.
4. Mọi khác biệt so với ảnh chụp đều có lý do và sự kiện tham chiếu.
5. Có thể biết mục đang chờ gì và điều kiện nào cho phép kết thúc.

Nếu chưa khớp, trả lại đề nghị với các mã cần làm rõ. Trả lại không xóa mục và không xóa trách nhiệm hiện tại.

### Bước 5: Ghi nhận nhận bàn giao

Mô hình dùng quy tắc **nhận toàn bộ tập mục mở của phiên bản đề nghị hoặc không nhận mục nào**. Đây là lựa chọn đơn giản hóa cho bài học. Nếu cần tách tập vì ngữ cảnh thiếu ở một số mục, lập các gói riêng có tập mã không giao nhau trước khi đề nghị nhận.

Điều kiện nhận bao gồm việc kiểm tra lại phiên bản ngay tại điểm ghi nhận sự kiện nhận. Nếu phát hiện đã có thay đổi sau lúc kiểm tra, chưa chuyển trách nhiệm; lập đề nghị mới rồi đối chiếu lại.

### Bước 6: Kiểm tra kết quả nhận

Sau sự kiện nhận hợp lệ:

- Tất cả mục mở của tập được nhận có cùng nhóm theo dõi mới là B.
- Không mục nào tự chuyển trạng thái nghiệp vụ chỉ vì được bàn giao.
- Mục đã kết thúc trước khi nhận có sự kiện giải trình riêng và không xuất hiện trong tập mở nhận mới.
- Lần gửi lại cùng sự kiện nhận không tạo thêm lần chuyển trách nhiệm.
- Nhóm A và B cùng tham chiếu một kết quả nhận, không duy trì hai danh sách riêng khác nhau.

## 6. Sản phẩm mẫu: năm mục chờ, một phản hồi đến muộn

### 6.1. Dữ kiện tại mốc chốt

Nhóm `G-A` đang theo dõi năm mục dưới đây. `G-B` là nhóm dự kiến nhận. Các mã chỉ nhận diện dữ liệu giả lập; điểm không có giá trị trao đổi hay ý nghĩa số tiền.

| Mã mục | Phiên bản | Ngữ cảnh cần giữ | Trạng thái mở | Điểm |
|---|---:|---|---|---:|
| `Q-7FK` | 2 | Một bằng chứng giả lập đã được yêu cầu nhưng chưa được gắn vào mục | `WAITING_EVIDENCE` | 4 |
| `Q-2MV` | 1 | Cờ nghi trùng hai lịch hẹn; giữ riêng hai mã lịch và mã lượt nếu có | `NEEDS_REVIEW` | 6 |
| `Q-8RC` | 3 | Cờ nghi trùng hai hồ sơ; chưa có kết luận rà soát được phê duyệt trong mô hình | `NEEDS_REVIEW` | 3 |
| `Q-5NX` | 3 | Yêu cầu có nhãn tình huống “hủy dịch vụ đã thu tiền”; đang chờ kết luận nghiệp vụ giả lập, không thực hiện bất kỳ thao tác tiền nào | `WAITING_EVIDENCE` | 5 |
| `Q-9LP` | 2 | Yêu cầu điều chỉnh bản ghi kết quả `R-8VJ`; đang theo dõi quan hệ phiên bản `v2` thay thế `v1`, chưa có kết luận kiểm tra | `READY_FOR_CHECK` | 7 |

Ảnh chụp của gói `B-H2P`, đề nghị số 1, tại cursor `K-40`:

```text
Tập ảnh chụp = {
  Q-7FK@2,
  Q-2MV@1,
  Q-8RC@3,
  Q-5NX@3,
  Q-9LP@2
}
Số mục ảnh chụp = 5
Tổng điểm ảnh chụp = 4 + 6 + 3 + 5 + 7 = 25 điểm
Nhóm đang chịu trách nhiệm = G-A
Trạng thái gói = OFFERED
```

Đây là năm công việc độc lập trong cùng một lần bàn giao giả lập. Không cộng các điểm này thành viện phí, khoản phải thu hoặc nghĩa vụ của người bệnh, đơn vị bảo hiểm hay bất kỳ bên nào. Trách nhiệm được chuyển ở đây chỉ là trách nhiệm theo dõi mục hàng đợi.

### 6.2. Sự kiện sau ảnh chụp

Trước khi nhận bàn giao có hai thay đổi:

1. Tại cursor `K-41`, bằng chứng của `Q-7FK` được kiểm tra trong mô hình và một kết luận giả lập hợp lệ đóng mục. Mục chuyển sang phiên bản 3, `CLOSED_CONFIRMED`.
2. Tại cursor `K-42`, `Q-5NX` được bổ sung một tham chiếu bằng chứng, tăng từ phiên bản 3 lên 4 nhưng vẫn `WAITING_EVIDENCE` vì chưa đủ điều kiện kết thúc.

Ảnh chụp tại `K-40` vẫn được giữ. Hai thay đổi được ghi trong phần chênh lệch. Nếu nhóm B thử nhận đề nghị số 1, mô hình phải từ chối do tập và phiên bản hiện tại không còn khớp, **trước khi** ghi chuyển trách nhiệm.

Nhóm A lập đề nghị số 2:

```text
Mục kết thúc trước khi nhận:
  Q-7FK@3, tham chiếu sự kiện K-41, 4 điểm

Tập mục mở đề nghị nhận:
  Q-2MV@1, Q-8RC@3, Q-5NX@4, Q-9LP@2

Số mục mở = 4
Tổng điểm mở = 6 + 3 + 5 + 7 = 21 điểm
Điểm đối chiếu = 21 + 4 = 25 điểm của ảnh chụp ban đầu
```

Phép cộng chỉ kiểm tra độ đầy đủ. Đề nghị số 2 còn phải chứng minh bốn mã mở và một mã đã kết thúc phân hoạch đúng tập năm mã ban đầu, không giao nhau và không thiếu mã.

### 6.3. Kết quả nhận hợp lệ

Giả sử không có thay đổi mới trước bước nhận, nhóm B nhận đề nghị số 2. Sự kiện nhận `E-C6W` ghi tham chiếu đến đúng phiên bản đề nghị, bốn mã mục cùng phiên bản và mốc đối chiếu.

| Mã mục | Kết quả đối chiếu | Trách nhiệm sau nhận |
|---|---|---|
| `Q-7FK` | Đã kết thúc trước khi nhận, có sự kiện giải trình | Không đưa vào tập theo dõi mở của B; giữ lịch sử A trước khi kết thúc |
| `Q-2MV` | Được nhận ở phiên bản 1 | `G-B`, tiếp tục chờ rà soát cờ trùng lịch |
| `Q-8RC` | Được nhận ở phiên bản 3 | `G-B`, tiếp tục chờ kết luận rà soát hồ sơ |
| `Q-5NX` | Được nhận ở phiên bản 4 | `G-B`, giữ nguyên trạng thái chờ và ngữ cảnh còn thiếu |
| `Q-9LP` | Được nhận ở phiên bản 2 | `G-B`, giữ quan hệ phiên bản kết quả, không tự công bố hay thay thế nội dung kết quả |

Không có mục nào được xác nhận nghiệp vụ chỉ vì có sự kiện `E-C6W`. Không có hành động đặt lịch, gộp hồ sơ, hủy dịch vụ, điều chỉnh kết quả hay xử lý tiền thực tế nào được thực hiện bởi mô hình bàn giao.

### 6.4. Những quyết định phân tích quan trọng

- **Giữ hai lớp trạng thái:** gói đã nhận nhưng bốn mục vẫn mở.
- **Giữ phiên bản:** nhận `Q-5NX@3` là không hợp lệ dù mã mục vẫn đúng.
- **Không xóa lịch sử:** `Q-7FK` còn trong ảnh chụp ban đầu và được giải trình bằng sự kiện kết thúc.
- **Không suy diễn hành động:** cờ nghi trùng không phải quyết định gộp; yêu cầu điều chỉnh không phải kết quả đã được thay thế.
- **Không suy diễn quyền lợi:** điểm và nhóm theo dõi không cho biết phần viện phí bên nào chịu; nội dung đó nằm ngoài mô hình giả lập này.

### 6.5. Bộ tiêu chí nghiệm thu đầu-cuối cho ca mẫu

Bộ sản phẩm của ca gồm ảnh chụp đề nghị số 1, hai sự kiện chênh lệch, đề nghị số 2, kết quả nhận và các tiêu chí dưới đây. Các tiêu chí chỉ kiểm tra chuyển trách nhiệm theo dõi trong mô hình.

| Mã | Given: dữ kiện đã có | When: sự kiện được thử | Then: đầu ra phải đọc lại được |
|---|---|---|---|
| CT-01 | `B-H2P` đề nghị số 1 chứa năm mục tại `K-40`; A đang theo dõi | Phát hành đề nghị cho B, chưa có nhận hợp lệ | Gói là `OFFERED`; A vẫn theo dõi; không đổi trạng thái của năm mục |
| CT-02 | Đã có `K-41` đóng `Q-7FK@3` và `K-42` tạo `Q-5NX@4` | B thử nhận đề nghị số 1 | Không chuyển mục nào; kết quả đối chiếu chỉ rõ mục đã kết thúc và phiên bản đã cũ; ảnh chụp `K-40` giữ nguyên |
| CT-03 | Đề nghị số 2 đã giải trình một mục kết thúc; bốn mục mở khớp phiên bản; B có phạm vi xem ngữ cảnh cần thiết | B nhận đúng đề nghị số 2, không có thay đổi xen vào | Ghi `E-C6W` tham chiếu `B-H2P` và đề nghị số 2; bốn mục mở, 21 điểm do B theo dõi; `Q-7FK` vẫn được giải trình bằng `K-41` |
| CT-04 | Kết quả `E-C6W` của đề nghị số 2 đã tồn tại | Cùng yêu cầu nhận được gửi lại | Trả lại kết quả `E-C6W`; không tăng số mục, điểm hoặc tạo hiệu ứng chuyển trách nhiệm lần hai |
| CT-05 | B đã nhận bốn mục mở theo CT-03 | Đọc lại trạng thái từng mục | `Q-2MV`, `Q-8RC` vẫn `NEEDS_REVIEW`; `Q-5NX` vẫn `WAITING_EVIDENCE`; `Q-9LP` vẫn `READY_FOR_CHECK`; không có xác nhận nghiệp vụ ngầm |

Thiết kế giữ ảnh chụp để giải thích chênh lệch, dùng cặp mã–phiên bản để loại đề nghị cũ và giữ kết quả nhận để xử lý yêu cầu lặp. Việc nhận toàn bộ hoặc không mục nào làm cho CT-02 có một kết quả rõ ràng, không để B nhận ngầm một phần ngoài tập đã đối chiếu. Đây là lựa chọn của bài tập, không phải khẳng định một chuẩn ngành bắt buộc dùng cách này.

## 7. Các nhánh ngoại lệ phải mô tả rõ

### 7.1. Nhận cùng một đề nghị hai lần

Đề nghị số 2 đã được nhận bằng `E-C6W`. Khi cùng yêu cầu nhận được gửi lại, mô hình trả kết quả nhận đã có, không tạo lần chuyển trách nhiệm thứ hai và không tăng số mục hay tổng điểm.

Khóa phân biệt lần nhận có thể là cặp `(handover_id, offer_revision)` trong mô hình học tập. Điều cần kiểm chứng là hiệu ứng nghiệp vụ chỉ xảy ra một lần, không phải thông báo chỉ xuất hiện một lần.

### 7.2. Phản hồi cũ đến sau phản hồi mới

Một sự kiện tham chiếu `Q-5NX@3` đến khi mục đã ở phiên bản 4 không được ghi đè ngữ cảnh phiên bản 4. Ghi nhận sự kiện là đã đến, giữ phiên bản nó tham chiếu và đưa khác biệt vào diện cần rà soát nếu có ảnh hưởng. Không đánh dấu xác nhận thành công chỉ dựa trên thứ tự nhận thông báo.

### 7.3. Chưa có người nhận hợp lệ

Gói ở `OFFERED` nhưng chưa được nhận vẫn thuộc trách nhiệm theo dõi của nhóm A. Ghi lý do vướng mắc và tuyến điều phối logic trong mô hình. Việc một ca mô phỏng kết thúc không tự tạo người nhận và không tự đổi gói thành `ACCEPTED`.

Không cần bổ sung thao tác xử lý nghiệp vụ thật để giải quyết nhánh này. Bài chỉ yêu cầu mô hình có đường đi rõ ràng cho công việc chưa chuyển được trách nhiệm.

### 7.4. Phát hiện thiếu mục sau khi đã nhận

Giả sử một mục mở của A không nằm trong ảnh chụp. Không thêm lén vào gói đã nhận. Tạo gói bổ sung liên kết gói gốc, giải thích vì sao mục bị thiếu và nhận theo cùng quy tắc phiên bản. Trước khi gói bổ sung được nhận, mục thiếu vẫn do A theo dõi.

### 7.5. Cùng mã nhưng ngữ cảnh đối tượng không khớp

Nếu phần mô tả nói về lịch hẹn nhưng tham chiếu lại là một kết quả, không sửa đoán theo tên. Trả mục để làm rõ loại đối tượng và phiên bản. Mã mờ nghĩa không chứa đủ thông tin để suy ra loại đối tượng; loại phải là trường riêng.

### 7.6. Nhóm nhận thiếu phạm vi xem ngữ cảnh

Bàn giao trách nhiệm theo dõi không tự cấp quyền xem mọi hồ sơ được tham chiếu. Nếu ngữ cảnh bắt buộc nằm ngoài phạm vi vai trò giả lập của B, mô hình ghi vướng mắc phân công và chưa cho nhận gói đó. Không đưa dữ liệu nhạy cảm vào ghi chú để đi vòng giới hạn hiển thị.

## 8. Nhật ký và ranh giới trách nhiệm

Nhật ký mô hình cần cho phép dựng lại thứ tự:

1. Ai ở vai trò nào đã lập đề nghị.
2. Đề nghị chứa những mã và phiên bản nào.
3. Sự kiện nào làm thay đổi một mục sau khi chốt.
4. Vì sao một đề nghị bị trả lại hoặc lỗi phiên bản.
5. Đề nghị nào được nhận, bởi nhóm nào và với tập mục nào.
6. Một sự kiện được nhận lại là bản lặp hay sự kiện mới.

Mỗi sự kiện nên có mã riêng, mã gói hoặc mã mục liên quan, loại sự kiện, phiên bản trước/sau nếu có, vai trò thực hiện, thứ tự logic và lý do. Các sự kiện giải thích lịch sử; không thay thế điều kiện kiểm tra trước khi chuyển trạng thái.

Tách ba loại trách nhiệm khi viết yêu cầu:

- **Trách nhiệm theo dõi:** nhóm hiện tại phải biết bước tiếp theo của mục mở.
- **Trách nhiệm rà soát:** vai trò được giao kiểm tra loại bằng chứng cụ thể trong mô hình.
- **Trách nhiệm ghi nhận bàn giao:** vai trò xác nhận đúng tập mục và phiên bản được nhận.

Một vai trò nhận bàn giao không mặc nhiên có quyền ra kết luận cho mọi loại mục. Đặc biệt, không gán cho thao tác nhận gói quyền gộp hồ sơ, thay lịch, sửa kết quả hoặc thực hiện một hành động bên ngoài hàng đợi.

## 9. Tiêu chí chấp nhận cho mô hình

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| AC-01 | Lập gói khi có mục cũ còn mở thuộc A | Mục cũ vẫn thuộc tập ứng viên; không lọc chỉ theo thời điểm tạo |
| AC-02 | Gửi đề nghị nhưng chưa nhận | Nhóm theo dõi chưa đổi; mục nghiệp vụ chưa đổi trạng thái |
| AC-03 | Nhận đề nghị chứa phiên bản cũ | Không mục nào của đề nghị được chuyển trách nhiệm; có lý do khác biệt |
| AC-04 | Có một mục kết thúc sau ảnh chụp | Giữ mục trong ảnh chụp, giải trình chênh lệch bằng sự kiện, loại khỏi tập mở nhận mới |
| AC-05 | Nhận hợp lệ đề nghị số 2 của ca ví dụ | Bốn mục, 21 điểm, đúng phiên bản, cùng chuyển trách nhiệm logic sang B |
| AC-06 | Gửi lại yêu cầu nhận đã thành công | Trả kết quả đã có; không tạo hiệu ứng nhận mới |
| AC-07 | Số mục và điểm bằng nhau nhưng sai một mã | Đối chiếu không đạt vì tập mã khác nhau |
| AC-08 | Cờ nghi trùng hồ sơ vẫn chờ rà soát | Không gộp hồ sơ và không đóng mục chỉ vì đã nhận bàn giao |
| AC-09 | Mục điều chỉnh kết quả được nhận | Giữ tham chiếu phiên bản và quan hệ thay thế; không tự công bố nội dung |
| AC-10 | Phát hiện mục thiếu sau khi gói đã nhận | Gói cũ bất biến; mục thiếu đi theo gói bổ sung và giữ trách nhiệm cũ đến khi được nhận |

Các tiêu chí này kiểm tra hành vi của mô hình hàng đợi nội bộ, không phải hướng dẫn vận hành giao dịch thật.

## Lỗi thường gặp và cách sửa

### Chỉ bàn giao số lượng và tổng điểm

**Biểu hiện sai:** cho nhận khi số mục và điểm bằng nhau. **Hệ quả:** hai danh sách có thể cùng năm mục, cùng 25 điểm nhưng khác một mã, dẫn đến giao nhầm hoặc bỏ sót công việc. **Cách sửa:** đối chiếu tập mã, phiên bản và phân loại từng mục, sau đó mới dùng số lượng và tổng điểm như kiểm tra bổ trợ.

### Dùng “đã gửi” thay cho “đã nhận”

**Biểu hiện sai:** đổi nhóm theo dõi ngay khi gửi thông báo. **Hệ quả:** thông báo có thể chưa được đọc hoặc bị gửi lại, tạo khoảng trống trách nhiệm hay hiệu ứng nhận lặp. **Cách sửa:** mô tả sự kiện nhận riêng, điều kiện hợp lệ và kết quả có thể đọc lại; trước khi có nhận hợp lệ, nhóm cũ vẫn theo dõi.

### Xóa mục khỏi ảnh chụp khi nó kết thúc

**Biểu hiện sai:** xóa mục khỏi ảnh chụp đã phát hành sau khi mục kết thúc. **Hệ quả:** mất khả năng giải thích vì sao số mục giảm. **Cách sửa:** giữ ảnh chụp, thêm chênh lệch có sự kiện, phân biệt tập ban đầu với tập mở thực nhận; như `Q-7FK` vẫn thuộc ảnh chụp và được giải trình bằng `K-41`.

### Cho phép vừa nhận vừa âm thầm sửa phạm vi

**Biểu hiện sai:** sửa tập mục của đề nghị trong lúc nhóm nhận đang đối chiếu. **Hệ quả:** nhóm nhận có thể đang xem một tập trong khi kết quả lưu là tập khác. **Cách sửa:** nhận đúng phiên bản đề nghị; thay đổi phải tạo phiên bản đề nghị mới trước khi nhận và kiểm tra lại tại điểm ghi sự kiện nhận.

### Đưa yêu cầu nghiệp vụ vào nút nhận bàn giao

**Biểu hiện sai:** nhận gói đồng thời làm mục có nhãn “hủy” hay “điều chỉnh” thành công. **Nguyên nhân và hệ quả:** hai loại xác nhận bị nhập làm một, dẫn đến đóng mục khi bằng chứng chưa được kiểm tra. **Cách sửa:** giữ bàn giao chỉ thay trách nhiệm theo dõi; trạng thái nghiệp vụ đi theo sự kiện và vai trò độc lập.

### Mặc định nhóm mới có mọi quyền của nhóm cũ

**Biểu hiện sai:** cho nhóm mới xem tất cả tham chiếu chỉ vì đã được chọn nhận gói. **Nguyên nhân và hệ quả:** đánh đồng chuyển trách nhiệm với mở rộng phạm vi dữ liệu, làm lộ ngữ cảnh ngoài vai trò. **Cách sửa:** mô tả điều kiện vai trò nhận được ngữ cảnh cần thiết và có nhánh vướng mắc phân công, không sao chép thêm dữ liệu nhạy cảm vào ghi chú.

## Bài thực hành

Bốn bài dưới đây là các tình huống độc lập. Chỉ dùng mã mờ nghĩa và điểm giả lập không quy đổi; không cộng dữ kiện giữa các bài.

### Bài 1: Cùng điểm có đủ để nhận?

Một gói giả lập có tập ảnh chụp `{Q-4BX@1, Q-6TP@2, Q-1ZN@1}` với điểm lần lượt `2, 5, 5`. Đề nghị nhận ghi `{Q-4BX@1, Q-6TP@2, Q-3HD@1}`, cũng có điểm `2, 5, 5`.

1. Xác định số mục và tổng điểm của hai tập.
2. Chỉ ra vì sao đề nghị vẫn không đạt.
3. Nêu thông tin khác biệt cần trả về, không tự chọn mã nào là đúng.

### Bài 2: Đến muộn nhưng không mất trách nhiệm

Tại cursor `K-70`, nhóm A đề nghị chuyển hai mục `Q-6DN@2` và `Q-8SF@1` cho B. Trước khi B nhận, `Q-6DN` tăng lên phiên bản 3 nhưng vẫn mở. B gửi nhận đúng phiên bản đề nghị cũ.

1. Ai còn chịu trách nhiệm với từng mục nếu mô hình nhận theo nguyên tắc toàn bộ hoặc không mục nào?
2. Mô tả phản hồi cho lần nhận đó.
3. Nêu bước lập đề nghị mới và dữ kiện cần kiểm tra lại.
4. Giải thích vì sao không được tự chuyển riêng mục `Q-8SF` trong lần nhận thất bại.

### Bài 3: Giữ ngữ cảnh kết quả

Một mục chờ kiểm tra điều chỉnh tham chiếu kết quả giả lập `R-5LM:v3`, thay thế `v2`. Gói nhận chỉ ghi `R-5LM`, không có phiên bản và không nêu điều đang chờ.

1. Liệt kê ba thông tin cần bổ sung trước khi nhận.
2. Phân biệt nhận trách nhiệm theo dõi với việc công bố phiên bản kết quả.
3. Nêu một sự kiện nhật ký giúp giải thích việc trả lại đề nghị mà không đưa nội dung kết quả vào ghi chú.

### Bài 4: Thiết kế gói nhận khi có vướng mắc phân công

Tại cursor `K-83`, A theo dõi ba mục mở: `Q-4GD@2` có 2 điểm, `Q-7VT@1` có 4 điểm và `Q-9JR@3` có 6 điểm. Cả ba mục đã có lý do chờ, bước tiếp theo và điều kiện kết thúc. B chỉ có phạm vi xem ngữ cảnh cần thiết của hai mục đầu; mục `Q-9JR@3` chưa có nhóm nhận phù hợp. Chưa có gói nào được nhận và chưa có thay đổi mới.

1. Thiết kế hai gói không giao nhau trước khi đề nghị nhận, nêu tập mã–phiên bản và số điểm mỗi gói.
2. Nêu điều kiện để B nhận gói phù hợp và nhóm tiếp tục theo dõi mục còn vướng.
3. Viết ba tiêu chí Given–When–Then cho nhận hợp lệ, nhận gói thiếu phạm vi và gửi lại yêu cầu đã nhận.
4. Nêu tối thiểu năm trường nhật ký đủ để dựng lại kết quả mà không sao chép nội dung tham chiếu vào ghi chú.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bốn bài thực hành</summary>

- **Bài 1:** Cả hai tập có 3 mục, 12 điểm. Mã `Q-1ZN` bị thiếu, mã `Q-3HD` xuất hiện thay thế; điểm bằng nhau không sửa được khác biệt này. Phản hồi cần chỉ rõ thiếu/thừa và yêu cầu làm rõ nguồn ảnh chụp, không tự đổi mã.
- **Bài 2:** Cả hai mục vẫn do A theo dõi. Lần nhận bị từ chối vì `Q-6DN@2` không còn khớp phiên bản 3; không có hiệu ứng chuyển trách nhiệm một phần. Đề nghị mới cần ghi phiên bản hiện tại, đối chiếu lại cả hai mục và mọi sự kiện sau mốc chốt. Muốn chia tập phải lập gói riêng rõ ràng trước khi nhận, không biến một lần nhận lỗi thành nhận ngầm một phần.
- **Bài 3:** Cần bổ sung phiên bản `v3`, quan hệ thay thế `v2` và lý do/điều kiện còn chờ của mục. Nhận trách nhiệm chỉ đổi nhóm theo dõi; không công bố hay sửa kết quả. Nhật ký trả lại ghi mã gói, phiên bản đề nghị, mã mục và lý do thiếu tham chiếu phiên bản, không cần chứa nội dung kết quả.
- **Bài 4:** Một phương án là gói `B-3QX` chứa `{Q-4GD@2, Q-7VT@1}`, 2 mục, 6 điểm, đích nhận B; gói `B-8NL` chứa `{Q-9JR@3}`, 1 mục, 6 điểm, còn `DRAFT` và chưa có nhóm nhận phù hợp. Hai tập không giao nhau, hợp lại đúng ba mã và 12 điểm ban đầu; điểm bằng nhau giữa hai gói không khiến chúng tương đương. Chỉ phát hành và nhận `B-3QX` sau khi kiểm tra đúng nhóm, ngữ cảnh, trạng thái mở và phiên bản ngay tại điểm nhận. A vẫn theo dõi `Q-9JR` vì chưa có nhận hợp lệ; không mở rộng phạm vi của B để ép nhận.
  - **Given** `B-3QX` đã `OFFERED`, đủ ngữ cảnh và không đổi phiên bản, **When** B nhận hợp lệ, **Then** chỉ hai mục của gói chuyển trách nhiệm theo dõi sang B, trạng thái nghiệp vụ giữ nguyên.
  - **Given** `Q-9JR` nằm ngoài phạm vi xem cần thiết của B, **When** đề nghị cho B nhận mục đó được kiểm tra, **Then** ghi vướng mắc phân công, không phát sinh nhận hợp lệ và A vẫn theo dõi.
  - **Given** `B-3QX` đã được nhận, **When** cùng yêu cầu nhận được gửi lại, **Then** trả kết quả nhận cũ, không tạo lần chuyển trách nhiệm mới. Điều này giữ một hiệu ứng nhận dù có nhiều lần gửi.
  - Nhật ký có mã sự kiện, mã gói, phiên bản đề nghị, tập mã–phiên bản mục, nhóm/vai trò thực hiện, cursor, loại sự kiện, kết quả và lý do. Các trường này cho biết ai nhận tập nào và vì sao; không cần chứa nội dung hồ sơ hay kết quả tham chiếu.

</details>

## Câu hỏi tự kiểm tra

1. Một thông báo bàn giao đã được xem có đủ để gói chuyển sang `ACCEPTED` không? Vì sao?
2. Vì sao một mục có thể vẫn `WAITING_EVIDENCE` dù gói chứa nó đã `ACCEPTED`?
3. Mốc `snapshot_cursor` giải quyết sự mơ hồ nào của cụm “dữ liệu mới nhất”?
4. Tại sao không thể dùng số đối tượng nghiệp vụ được tham chiếu làm số mục bàn giao?
5. Nếu một mục kết thúc sau ảnh chụp nhưng trước khi nhận, cần giữ những dấu vết nào để giải thích tập mở giảm?
6. Khi tìm thấy một mục bị thiếu sau khi nhận, vì sao cần gói bổ sung thay vì sửa gói đã nhận?

### Đáp án gợi ý tự kiểm tra

<details>
<summary>Mở đáp án sáu câu hỏi tự kiểm tra</summary>

1. Không. Đã xem chỉ mô tả thông báo; `ACCEPTED` cần sự kiện nhận đúng tập, phiên bản, nhóm và ngữ cảnh được kiểm tra. Nếu chỉ xem, nhóm cũ vẫn theo dõi.
2. Hai lớp trạng thái trả lời hai câu hỏi khác nhau: ai theo dõi và mục đã đủ bằng chứng chưa. Nhận gói chỉ đổi trách nhiệm theo dõi nên không thể tự bổ sung hay kiểm tra bằng chứng còn thiếu.
3. Cursor xác định đã tính đến sự kiện nào trong chuỗi logic. Hai nhóm có thể nói “mới nhất” ở hai lúc khác nhau; tham chiếu mốc và chênh lệch giúp đối chiếu cùng một nền dữ liệu.
4. Một mục có thể tham chiếu hai hồ sơ, còn một lượt có thể có nhiều mục chờ độc lập. Đếm mã mục riêng mới phản ánh đúng đơn vị chuyển trách nhiệm.
5. Giữ mục trong ảnh chụp ban đầu, phiên bản mới đã kết thúc, tham chiếu sự kiện và lý do kết thúc trong chênh lệch. Nhờ đó có thể phân hoạch tập ban đầu thành tập mở nhận mới và tập đã kết thúc mà không xóa lịch sử.
6. Gói đã nhận phải giải thích đúng tập mà nhóm nhận đã kiểm tra. Gói bổ sung có liên kết và lý do thiếu tạo một lần đối chiếu riêng; trước khi nhận bổ sung, mục đó vẫn thuộc trách nhiệm nhóm cũ.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt rõ trạng thái mục, trạng thái gói và trạng thái đọc thông báo trong tên gọi và tiêu chí kiểm tra.
- [ ] Tập ứng viên gồm mọi mục mở thuộc nhóm giao tại mốc chốt, kể cả mục cũ qua nhiều ca mô phỏng.
- [ ] Ảnh chụp ghi đủ mã mục, phiên bản, số mục, điểm cố định và cursor; không có mã mục trùng.
- [ ] Mỗi mục có loại đối tượng, lý do chờ, bước theo dõi tiếp và điều kiện kết thúc kiểm chứng được.
- [ ] Mọi thay đổi sau ảnh chụp đều có tham chiếu sự kiện; tập mở và tập đã kết thúc phân hoạch đúng tập ban đầu trong ca mẫu.
- [ ] Nhận đề nghị cũ hoặc thiếu ngữ cảnh không chuyển trách nhiệm một phần; kiểm tra lại phiên bản tại điểm ghi sự kiện nhận.
- [ ] Nhóm cũ vẫn theo dõi mục mở khi gói đang chờ nhận, bị trả lại hoặc còn vướng phạm vi vai trò.
- [ ] Gửi lại cùng yêu cầu nhận trả cùng kết quả, không tăng số mục, điểm hay hiệu ứng chuyển trách nhiệm.
- [ ] Mục thiếu sau nhận đi theo gói bổ sung; ảnh chụp và kết quả nhận cũ không bị sửa âm thầm.
- [ ] Bàn giao không tự gộp hồ sơ, đổi lịch, công bố kết quả hay xác nhận nội dung nghiệp vụ của mục.
- [ ] Tất cả tình huống chỉ dùng mã giả lập và điểm không quy đổi; ghi chú không chứa thông tin nhận dạng hay nội dung sức khỏe.
- [ ] Có thể dựng lại nhóm chịu trách nhiệm, tập mã–phiên bản và lý do của từng kết quả nhận từ nhật ký.

## 10. Kết luận

Bàn giao mục đang chờ là chuyển **trách nhiệm theo dõi một tập công việc xác định**, không phải xác nhận thay cho nghiệp vụ chưa hoàn tất. Một mô hình tốt giữ được ảnh chụp, chênh lệch sau chốt, phiên bản từng mục và một thời điểm nhận có hiệu lực rõ ràng. Khi đó có thể giải thích từng mục đã được nhận, đã kết thúc trước khi nhận hay vẫn thuộc nhóm cũ, mà không cần suy từ số tổng hoặc thao tác bên ngoài hàng đợi.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để tra cứu khái niệm công việc và lưu vết. Bộ trạng thái, gói bàn giao, cursor và điểm trong bài là quy ước riêng của mô hình học tập, không phải cấu trúc FHIR hay yêu cầu tuân thủ chuẩn. Bài dùng bản FHIR R4 v4.0.1 cố định để người học đối chiếu cùng phiên bản.

1. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html): Tra cứu mục Scope and Usage, Background and Context, Boundaries and Relationships để phân biệt công việc cần theo dõi với đối tượng mà công việc tham chiếu, cùng trạng thái và vai trò nhận công việc.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu nguồn gốc thay đổi bản ghi, tác nhân tham gia và tham chiếu phiên bản cụ thể; hỗ trợ phân tích lý do cần giữ quan hệ phiên bản khi chuyển ngữ cảnh của mục đang chờ.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cứu mục đích nhật ký kiểm toán, tác nhân, đối tượng và kết quả sự kiện; phân biệt dấu vết sự kiện với kết luận hoàn tất công việc hoặc bằng chứng cấp quyền xem ngữ cảnh.
