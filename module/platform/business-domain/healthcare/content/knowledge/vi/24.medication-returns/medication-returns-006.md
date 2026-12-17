# Điều chỉnh viện phí sau khi nhà thuốc xác nhận đã nhận lại thuốc

> **Trọng tâm bài học:** Đối chiếu khoản giảm viện phí đã chốt theo từng dòng, từng bên chịu phí và phiên bản sổ sau một ACK lịch sử được coi là hộp đen. **Nguyên tắc cốt lõi:** Khoản giảm chỉ tác động một lần lên sổ giả lập, còn lịch sử tiền giữ nguyên để số dư riêng của từng bên phản ánh đúng chênh lệch.

> **Phạm vi bài học:** Phân tích sự thay đổi của **sổ viện phí giả lập** sau một xác nhận lịch sử đã tồn tại. Xác nhận đó được coi là một mã đầu vào bất biến, không mô tả cách tạo xác nhận, kiểm tra hoặc tiếp nhận thuốc. Bài học không nêu tên thuốc thật, không hướng dẫn hoàn trả vật phẩm, chẩn đoán, điều trị, thu tiền, chuyển tiền hay thực hiện hoàn tiền. Các số dư chỉ dùng để kiểm chứng mô hình dữ liệu nghiệp vụ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt ACK lịch sử, bản điều chỉnh viện phí, phiên bản sổ và lịch sử tiền giả lập trên một chuỗi truy vết.
- Tính giá trị ròng, phân bổ NB/BH và số dư có dấu của từng bên từ ảnh chụp tài chính theo dòng.
- Thiết kế quy tắc xử lý sự kiện đến lại, xung đột nội dung và xung đột phiên bản mà không ghi giảm hai lần.
- Viết tiêu chí nghiệm thu cho dữ liệu thiếu, nhóm nhiều dòng và báo cáo tổng hợp không khớp chi tiết.
- Kiểm chứng phạm vi truy cập theo sổ, bảo toàn dấu vết hồ sơ và giới hạn đầu ra ở dữ liệu đối chiếu.

## 1. Điểm bắt đầu và kết quả cần phân biệt

Trong bài này, nhà thuốc đã có một xác nhận lịch sử. BA không phân tích lại hoạt động đứng trước xác nhận đó. Bài toán bắt đầu khi phân hệ viện phí nhận được liên kết tới bản ghi xác nhận, cùng một ảnh chụp tài chính giả lập đã chốt số điều chỉnh.

Có ba sự kiện khác nhau:

1. **Có xác nhận lịch sử:** hệ thống có một tham chiếu để truy vết nguồn của yêu cầu đối chiếu.
2. **Sổ viện phí có phiên bản điều chỉnh:** khoản giảm đã được ghi nhận đúng dòng, đúng bên chịu phí và đúng phiên bản trong bộ dữ liệu giả lập.
3. **Có biến động tiền:** một sự kiện khác, không được tạo ra hoặc mô phỏng thực thi trong bài này.

Không được coi ba sự kiện là một trạng thái duy nhất mang tên “đã hoàn”. Một bản ghi xác nhận không chứng minh rằng sổ viện phí đã đổi; một khoản giảm viện phí cũng không chứng minh có giao dịch tiền tương ứng.

Mục tiêu là đọc và thiết kế được kết quả đối chiếu sao cho:

- Mỗi khoản giảm chỉ tác động một lần, gắn với đúng dòng viện phí gốc.
- Tổng viện phí mới bằng tổng phần người bệnh và bên bảo hiểm được phân bổ trong dữ liệu bài tập.
- Số đã ghi nhận ở lịch sử tiền không tự thay đổi khi viện phí thay đổi.
- Số dư thừa của bên này không tự bù sang số dư thiếu của bên khác.
- Người xem có thể lần từ phiên bản mới về dữ liệu gốc, xác nhận lịch sử và phiên bản trước đó mà không mất dấu.

Toàn bộ quy tắc bên dưới là **hợp đồng của tình huống học tập**, không phải chính sách tài chính, bảo hiểm hoặc nghĩa vụ pháp lý áp dụng cho cơ sở y tế thật.

## 2. Những đối tượng không được dùng thay thế nhau

Các đối tượng nghiệp vụ xuất hiện trong cùng một hành trình nhưng có vòng đời riêng.

| Đối tượng | Vai trò trong phạm vi bài | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Xác định chủ thể của sổ viện phí; dùng khóa nội bộ ổn định | Đổi hồ sơ hiển thị không có nghĩa đổi chủ sở hữu khoản phí |
| Lịch hẹn | Bối cảnh tổ chức trước lượt khám | Hai lịch hẹn không có nghĩa phải có hai khoản phí |
| Lượt khám | Phạm vi nhóm các dòng viện phí trong tình huống | Trạng thái lượt khám không thay thế trạng thái đối chiếu |
| Chỉ định | Tham chiếu nguồn của dòng nghiệp vụ | Đổi trạng thái chỉ định không tự sinh khoản giảm |
| Kết quả | Một hồ sơ có phiên bản riêng nếu có trong hành trình | Điều chỉnh kết quả không tự cho phép sửa số tiền |
| Dòng viện phí | Đối tượng tài chính cần đối chiếu | Không được thay bằng tên danh mục hoặc số thứ tự trên màn hình |
| Xác nhận lịch sử | Tham chiếu bất biến đã có sẵn trước điểm bắt đầu | Không dùng để suy ra số tiền nếu ảnh chụp tài chính không chứa số đó |
| Bản điều chỉnh | Liên kết khoản giảm với dòng gốc và phiên bản sổ | Không phải chứng từ thực hiện giao dịch tiền |

Ví dụ, hai lịch hẹn giả lập `APPT-241` và `APPT-242` được gắn cờ trùng, nhưng cùng ánh xạ tới một lượt `ENC-2406`. Bộ dữ liệu chỉ có một dòng viện phí `FL-X`. Không được nhân đôi `FL-X` theo số lịch hẹn. Việc xử lý lịch hẹn trùng nằm ngoài phạm vi bài; bài này chỉ kiểm tra rằng nó không làm tăng số dòng tài chính.

Nếu có hai hồ sơ giả lập sau đó được xác định là trùng, phải có quyết định đối chiếu danh tính được người có thẩm quyền phê duyệt và có dấu vết trước khi thay đổi ánh xạ. Không tự gộp hồ sơ trong luồng đối chiếu viện phí. Cần bảo tồn mã hồ sơ từng được ghi trên phiên bản lịch sử và liên kết tới hồ sơ hiện hành, thay vì viết đè làm mất nguồn gốc.

## 3. Hợp đồng đầu vào sau xác nhận lịch sử

Ký hiệu `ACK-OLD-2406` trong bài là **mã xác nhận có sẵn, được coi như hộp đen**. Không cần biết hoặc mô tả các thao tác đã tạo ra nó. Không được tạo mới, sửa nội dung hoặc suy ra thêm thông tin từ tên mã.

Đầu vào đối chiếu của tình huống gồm:

- Mã sự kiện tài chính `EVT-FIN-2406-01`.
- Mã xác nhận lịch sử `ACK-OLD-2406`.
- Mã phạm vi sổ `LEDGER-2406` và phiên bản tài chính nền `v1`.
- Các dòng viện phí gốc cùng phân bổ trách nhiệm của từng bên ở `v1`.
- Một bảng khoản giảm giả lập đã được chốt cho bài tập, theo từng dòng và từng bên.
- Lịch sử ghi nhận tiền giả lập, có mã bản ghi riêng và không bị thay đổi bởi khoản giảm.
- Dấu thời gian ghi nhận dữ liệu và mã nguồn của ảnh chụp để phục vụ truy vết.

Có mã ACK nhưng thiếu dòng viện phí hoặc thiếu phân bổ khoản giảm thì **chưa đủ đầu vào để tính**. Không tìm một lượt khám “có vẻ đúng”, không áp mức giá hiện tại và không lấy tỷ lệ bảo hiểm của hồ sơ khác để điền vào.

Đặc biệt, bảng khoản giảm trong bài đã là dữ kiện đầu vào. Bài không chỉ dẫn cách quyết định một khoản nào được giảm hoặc xác lập quyền lợi bảo hiểm ngoài thực tế.

## 4. Mô hình sổ có phiên bản thay vì sửa lại lịch sử

Một mô hình đủ cho tình huống gồm bốn nhóm bản ghi:

| Nhóm | Khóa minh họa | Nội dung cần giữ |
|---|---|---|
| Dòng viện phí nền | `ledgerId + lineId + version` | Giá trị gốc, các bên chịu phí, nguồn nghiệp vụ |
| Khoản điều chỉnh | `adjustmentId + lineId` | Khoản giảm tổng và phần giảm của từng bên; liên kết về dòng nền |
| Lịch sử tiền giả lập | `mockReceiptId` | Bên được ghi nhận, số tiền, mốc ghi nhận; không sửa trong luồng này |
| Kết quả đối chiếu | `ledgerId + version` | Viện phí ròng, số dư theo từng bên và danh sách nguồn đã sử dụng |

Phiên bản `v1` tiếp tục tồn tại. Phiên bản `v2` phản ánh `v1` cùng khoản giảm mới. Nhờ đó có thể trả lời hai câu hỏi khác nhau:

- “Sổ đang thể hiện gì?” → đọc phiên bản được đánh dấu hiện hành.
- “Sổ đã thể hiện gì trước khoản điều chỉnh này?” → đọc phiên bản nền và liên kết điều chỉnh.

Không xóa dòng viện phí gốc để làm tổng mới trông đúng. Không sửa bản ghi lịch sử tiền cho bằng số viện phí mới. Hai cách này có thể khiến màn hình cân nhưng làm mất khả năng giải thích chênh lệch.

Trường liên kết tối thiểu của một khoản điều chỉnh giả lập:

```text
adjustmentId         = ADJ-2406-01
sourceEventId        = EVT-FIN-2406-01
historicalAckRef     = ACK-OLD-2406
ledgerId             = LEDGER-2406
baseVersion          = v1
resultVersion        = v2
originalLineRef      = FL-X@v1 hoặc FL-Y@v1
allocationSnapshot   = ALLOC-SNAP-2406
moneyMovementCreated = false
```

Các mã chỉ phục vụ bộ dữ liệu học tập. `moneyMovementCreated = false` làm rõ giới hạn: kết quả đối chiếu không phải lệnh thực hiện giao dịch tiền.

## 5. Quy tắc số học và quy ước dấu

Bài dùng đồng giả lập, viết tắt **đG**; đây không phải giá dịch vụ hoặc bảng giá thuốc thật. Tất cả số là số nguyên theo đơn vị đG.

Với mỗi dòng:

```text
Giá trị ròng mới = Giá trị nền − Khoản giảm đã chốt
Phần NB ròng mới = Phần NB nền − Phần giảm NB đã chốt
Phần BH ròng mới = Phần BH nền − Phần giảm BH đã chốt
```

Trong đó `NB` là bên người bệnh và `BH` là bên bảo hiểm **trong mô hình giả lập**. Các con số phân bổ không đại diện cho mức hưởng hay điều kiện được chi trả thật.

Các đẳng thức phải đồng thời đúng:

```text
Giá trị nền = Phần NB nền + Phần BH nền
Khoản giảm = Phần giảm NB + Phần giảm BH
Giá trị ròng mới = Phần NB ròng mới + Phần BH ròng mới
```

Trong phạm vi tình huống này, từng phần giảm không âm và không vượt phần trách nhiệm nền còn chưa bị giảm ở cùng dòng. Quy tắc này ngăn việc cùng một dòng bị giảm quá mức qua nhiều sự kiện. Nếu nhận dữ liệu vượt giới hạn, kết quả phải là một ngoại lệ đối chiếu, không ép số âm về 0 để che lỗi.

Số dư có dấu của mỗi bên:

```text
Số dư có dấu = Trách nhiệm ròng mới − Số đã ghi nhận trong lịch sử tiền giả lập
```

- Số dương: phần trách nhiệm chưa được cân bằng bởi lịch sử tiền giả lập của chính bên đó.
- Bằng 0: cân trong phạm vi dữ liệu và mốc đối chiếu này.
- Số âm: lịch sử tiền giả lập của bên đó cao hơn trách nhiệm ròng mới.

Để màn hình tránh hiểu nhầm dấu, có thể trình bày hai cột không âm:

```text
Số dư thiếu = max(Số dư có dấu, 0)
Số dư thừa = max(−Số dư có dấu, 0)
```

Các tên “thiếu”, “thừa” chỉ mô tả chênh lệch toán học. Chúng không phải quyết định phải thu hoặc phải hoàn, cũng không xác nhận một quyền lợi ngoài đời.

## 6. Sản phẩm mẫu: giảm 400.000 đG nhưng tiền lịch sử giữ nguyên

### 6.1. Ảnh chụp nền và khoản giảm đầu vào

Sổ `LEDGER-2406` gắn với hồ sơ giả lập `PERSON-2406` và lượt `ENC-2406`. Hai mã `CAT-X` và `CAT-Y` là nhãn danh mục tài chính hư cấu; bài không ánh xạ chúng tới thuốc hoặc vật phẩm thật.

Phiên bản nền `v1`:

| Dòng viện phí | Nhãn hư cấu | Giá trị nền | NB chịu ở v1 | BH chịu ở v1 |
|---|---|---:|---:|---:|
| `FL-X` | `CAT-X` | 500.000 | 100.000 | 400.000 |
| `FL-Y` | `CAT-Y` | 500.000 | 250.000 | 250.000 |
| **Tổng** | | **1.000.000** | **350.000** | **650.000** |

Ảnh chụp khoản giảm của `EVT-FIN-2406-01`, liên kết ACK lịch sử đã nêu:

| Dòng gốc | Khoản giảm tổng | Giảm phần NB | Giảm phần BH |
|---|---:|---:|---:|
| `FL-X@v1` | 300.000 | 60.000 | 240.000 |
| `FL-Y@v1` | 100.000 | 50.000 | 50.000 |
| **Tổng** | **400.000** | **110.000** | **290.000** |

Không lấy tỷ lệ tổng `350.000 / 1.000.000` rồi nhân với `400.000`. Cách đó cho phần giảm NB là `140.000`, trong khi đầu vào theo dòng đã chốt là `110.000`. Sự khác biệt xuất hiện vì phân bổ của hai dòng không giống nhau.

Lịch sử tiền giả lập tại cùng mốc đối chiếu:

| Bản ghi giả lập | Bên được ghi nhận | Số tiền |
|---|---|---:|
| `MOCK-R-NB-01` | NB | 350.000 |
| `MOCK-R-BH-01` | BH | 200.000 |
| **Tổng** | | **550.000** |

Đây là dữ kiện lịch sử dùng để tính chênh lệch, không phải thông tin tài khoản hoặc giao dịch được yêu cầu thực hiện.

### 6.2. Phiên bản viện phí v2

Kết quả theo dòng:

| Dòng | Giá trị ròng | NB ròng | BH ròng |
|---|---:|---:|---:|
| `FL-X` | 500.000 − 300.000 = 200.000 | 100.000 − 60.000 = 40.000 | 400.000 − 240.000 = 160.000 |
| `FL-Y` | 500.000 − 100.000 = 400.000 | 250.000 − 50.000 = 200.000 | 250.000 − 50.000 = 200.000 |
| **Tổng** | **600.000** | **240.000** | **360.000** |

Kiểm tra:

```text
1.000.000 − 400.000 = 600.000
350.000 − 110.000 = 240.000
650.000 − 290.000 = 360.000
240.000 + 360.000 = 600.000
```

### 6.3. Đối chiếu riêng từng bên

| Bên | Trách nhiệm ròng v2 | Lịch sử tiền giả lập | Số dư có dấu | Số dư thiếu | Số dư thừa |
|---|---:|---:|---:|---:|---:|
| NB | 240.000 | 350.000 | −110.000 | 0 | 110.000 |
| BH | 360.000 | 200.000 | 160.000 | 160.000 | 0 |
| **Tổng số học** | **600.000** | **550.000** | **50.000** | **160.000** | **110.000** |

Tổng số dư có dấu là `50.000`, nhưng không thể kết luận “NB còn thiếu 50.000”. NB có số dư thừa `110.000`, còn BH có số dư thiếu `160.000`. Tổng gộp không thay thế nghĩa của từng bên.

Đẳng thức đối chiếu tổng:

```text
600.000 − 550.000 = 50.000
160.000 − 110.000 = 50.000
```

Và một cách nhìn khác để kiểm tra:

```text
Viện phí ròng + Tổng số dư thừa
= Lịch sử tiền giả lập + Tổng số dư thiếu
600.000 + 110.000 = 550.000 + 160.000 = 710.000
```

Kết quả cuối của bài tập dừng ở phiên bản sổ và hai số dư theo bên. **Không có giao dịch tiền mới**. Tổng lịch sử tiền giả lập vẫn là `550.000`, không đổi thành `600.000` và cũng không giảm đi `110.000`.

### 6.4. Bộ kết quả đầu-cuối và quyết định thiết kế

Bắt đầu với các ảnh chụp ở mục 6.1, đối chiếu khóa sổ, dòng nền, phiên bản và phân bổ trước khi tính. Khi tất cả dữ kiện hợp lệ, bộ kết quả hoàn chỉnh của tình huống gồm:

| Thành phần đầu ra | Giá trị nghiệm thu |
|---|---|
| Nguồn và phạm vi | `EVT-FIN-2406-01`, `ACK-OLD-2406`, `LEDGER-2406`, `PERSON-2406`, `ENC-2406` |
| Bản điều chỉnh và phiên bản | Một `ADJ-2406-01`; `baseVersion=v1`, `resultVersion=v2`, trạng thái `VERSION_RECORDED` |
| Chi tiết `FL-X` | Giảm 300.000; ròng 200.000 = NB 40.000 + BH 160.000 |
| Chi tiết `FL-Y` | Giảm 100.000; ròng 400.000 = NB 200.000 + BH 200.000 |
| Phân bổ tổng ở `v2` | Ròng 600.000 = NB 240.000 + BH 360.000 |
| Lịch sử tiền tham chiếu | `MOCK-R-NB-01`: 350.000; `MOCK-R-BH-01`: 200.000; vẫn tổng 550.000 |
| Số dư theo bên | NB −110.000, hiển thị thừa 110.000; BH +160.000, hiển thị thiếu 160.000 |
| Dấu vết | Liên kết `v2 → ADJ-2406-01 → FL-X@v1/FL-Y@v1`, `ALLOC-SNAP-2406` và ACK lịch sử; vẫn đọc được `v1` |
| Giới hạn đầu ra | `moneyMovementCreated=false`; không thêm hoặc sửa bản ghi lịch sử tiền |

**Bốn điểm phân tích thiết kế:**

1. **Tính từ ảnh chụp từng dòng:** hai dòng có phân bổ khác nhau; dùng tỷ lệ tổng sẽ làm giảm phần NB sai 30.000 đG. Giữ ảnh chụp giúp tái lập phép tính mà không dựa vào danh mục hiện tại.
2. **Tách số dư theo bên:** tổng chênh 50.000 không thể thay thế hai số −110.000 và +160.000. Thiết kế này tránh gán phần BH sang NB hoặc mô tả chênh lệch như một quyết định thu/hoàn tiền.
3. **Ghi một bộ kết quả nhất quán:** bản điều chỉnh, phiên bản sổ, phân bổ và liên kết dấu vết phải cùng đầy đủ trước khi hiện `VERSION_RECORDED`. Nếu một dòng lỗi, giữ phiên bản trước; không phát hành kết quả nửa nhóm.
4. **Khóa theo sự kiện tài chính và kiểm tra nền:** ACK chỉ là liên kết nguồn, không thay cho khóa sự kiện. Bản tin đến lại đúng nội dung phải trở về cùng kết quả; bản tin xung đột không sửa lịch sử.

**Nhánh ngoại lệ của chính tình huống:** nếu đầu vào `FL-Y` chỉ có tổng giảm 100.000 nhưng mất hai phần giảm NB/BH, không tạo `v2`. Trả `RECONCILIATION_EXCEPTION` với dòng và trường thiếu, giữ `v1` cùng lịch sử 550.000. Khi nhận lại dữ liệu đầy đủ, phải kiểm tra phiên bản nền còn phù hợp trước khi đối chiếu, không mặc nhiên áp trên một nền đã cũ.

Bộ tiêu chí đầu-cuối để bàn giao:

| Mã | Given — dữ kiện | When — sự kiện cần kiểm chứng | Then — kết quả bắt buộc |
|---|---|---|---|
| AC01 | `v1` và hai dòng khoản giảm đủ dữ kiện | Đối chiếu sự kiện mới trong bộ dữ liệu | Có đúng bộ kết quả ở bảng trên; `v1` vẫn còn |
| AC02 | AC01 đã đạt | Đọc lại cùng sự kiện, cùng nội dung | Vẫn cùng `ADJ-2406-01` và `v2`, không có khoản giảm thứ hai |
| AC03 | `v2` đã tồn tại | Nhận cùng mã sự kiện nhưng đổi số tiền hoặc phân bổ | Báo xung đột; không sửa `v2` hoặc lịch sử tiền |
| AC04 | `v1` còn hiện hành, một dòng thiếu phân bổ | Đối chiếu nhóm hai dòng | Giữ `v1`, chỉ rõ ngoại lệ; không hiện tổng ròng như đã ghi phiên bản |

## 7. Luồng trạng thái của đối chiếu, không phải luồng hoàn trả vật phẩm

```mermaid
flowchart TD
    A["Tham chiếu ACK lịch sử đã tồn tại"] --> B["Ghép với ảnh chụp tài chính đầu vào"]
    B --> E{"Sự kiện đã có kết quả?"}
    E -->|"Có, cùng nội dung"| F["Trả liên kết phiên bản đã có"]
    E -->|"Cùng mã, khác nội dung"| D["Ngoại lệ đối chiếu, giữ nguyên sổ hiện hành"]
    E -->|"Chưa có"| C{"Đủ khóa, đúng phiên bản và cân theo bên?"}
    C -->|"Không"| D
    C -->|"Có"| G["Tính chênh lệch trên sổ giả lập"]
    G --> H{"Các bất biến đều đúng?"}
    H -->|"Không"| D
    H -->|"Có"| I["Phiên bản v2 và số dư từng bên"]
    I --> J["Lưu liên kết truy vết, không tạo biến động tiền"]
```

Các trạng thái nghiệp vụ có thể biểu diễn riêng:

| Trạng thái | Ý nghĩa | Sổ hiện hành |
|---|---|---|
| `REFERENCED` | Có liên kết tới dữ kiện lịch sử | Chưa đổi |
| `RECONCILIATION_EXCEPTION` | Thiếu dữ kiện hoặc có xung đột | Giữ phiên bản hợp lệ trước đó |
| `RECONCILED` | Phép tính giả lập đã cân theo từng bên | Chưa được hiểu là đã phát hành phiên bản |
| `VERSION_RECORDED` | Phiên bản và liên kết điều chỉnh đã ghi đủ trong mô hình | Chuyển sang phiên bản mới một lần |

Không dùng một trường `completed=true` cho cả xác nhận lịch sử, đối chiếu và biến động tiền. Nếu cần hiển thị kết quả, nhãn phù hợp hơn là “Đã ghi nhận điều chỉnh viện phí, chưa phát sinh biến động tiền trong bài tập”.

Một sự kiện chỉ được coi là đã có kết quả khi **cả** bản điều chỉnh, phiên bản sổ, phân bổ và liên kết kiểm toán nhất quán. Không đánh dấu xong nếu chỉ có một phần bản ghi.

## 8. Chống ghi giảm hai lần và xử lý bản tin đến lại

Một xác nhận lịch sử có thể được tham chiếu trong nhiều bản tin; bản tin được nhận nhiều lần không đồng nghĩa phát sinh nhiều khoản giảm. Cần phân biệt:

- **Nhận lại cùng sự kiện:** mã sự kiện và nội dung tài chính không đổi.
- **Sự kiện mới hợp lệ của bài tập:** có mã mới và liên kết nghiệp vụ riêng tới phần giá trị nền còn lại.
- **Xung đột:** cùng mã sự kiện nhưng đổi dòng, đổi số tiền, đổi phân bổ hoặc đổi phiên bản nền.

Quy tắc giả lập:

| Tình huống | Kết quả cần thấy |
|---|---|
| Nhận lại `EVT-FIN-2406-01` đúng nội dung | Trả cùng `ADJ-2406-01` và `v2`; tổng giảm vẫn 400.000 |
| Cùng mã sự kiện nhưng tổng giảm thành 410.000 | Ngoại lệ; không sửa âm thầm `v2` |
| Mã sự kiện khác nhưng yêu cầu giảm vượt phần nền còn lại | Ngoại lệ; không sinh phiên bản tiếp |
| Sự kiện yêu cầu nền `v1` trong khi sổ đã có điều chỉnh khác | Xung đột phiên bản; không tự cộng nối bằng giả định |
| Hai yêu cầu cùng dựa vào một phiên bản nền | Không được để cả hai cùng ghi trên nền cũ rồi bỏ mất tác động của nhau |

Chỉ dùng mã ACK làm khóa chống trùng có thể chặn nhầm nếu hợp đồng dữ liệu cho phép nhiều sự kiện tài chính liên kết cùng một xác nhận lịch sử. Ngược lại, chỉ dùng một mã bản tin vận chuyển mới sinh lại ở mỗi lần gửi có thể không chặn được trùng nghiệp vụ. Vì vậy cần ghi rõ khóa sự kiện tài chính và quan hệ với ACK, không suy ra từ thời điểm nhận.

Trong tình huống bài này, một lần ghi thành công tạo một kết quả duy nhất cho `EVT-FIN-2406-01`. Mọi lần đọc lại cùng sự kiện phải dẫn tới kết quả đó.

## 9. Những nhánh ngoại lệ cần giữ số liệu trung thực

### Thiếu phân bổ theo bên

Biết tổng giảm `400.000` nhưng thiếu phần NB và BH thì không đủ để tính số dư từng bên. Không dùng tỷ lệ chung hoặc đẩy toàn bộ vào NB cho tiện. Hiển thị rõ dữ kiện thiếu và giữ sổ hiện hành.

### Danh mục hoặc tỷ lệ hiện tại đã thay đổi

Bài dùng ảnh chụp nền `v1` và bảng khoản giảm đã chốt. Một mã danh mục hiện có nhãn hoặc mức giá khác không làm thay đổi lịch sử. Nếu hệ thống không còn ảnh chụp cần dùng, đây là thiếu dữ kiện, không phải lý do tính lại bằng cấu hình hiện tại.

### Một dòng lỗi trong nhóm hai dòng

Hợp đồng của tình huống quy định `ADJ-2406-01` là một đơn vị đối chiếu nguyên vẹn gồm `FL-X` và `FL-Y`. Nếu một dòng không hợp lệ, không được phát hành `v2` như thể cả nhóm đã cân. Tránh để giao diện tổng hiển thị giảm `400.000` trong khi chi tiết chỉ có `300.000`.

### Sổ đã có phiên bản khác

Nếu một sự kiện khác đã tạo `v2` trước, đầu vào còn ghi `baseVersion=v1` không thể được áp như chưa có gì xảy ra. Cần trả ngoại lệ phiên bản và thể hiện rõ nguồn gây xung đột. Không tự đổi `baseVersion` sang phiên bản mới mà vẫn giữ kết quả tính từ bản cũ.

### Kết quả chuyên môn có bản sửa

Một kết quả liên quan có phiên bản `RESULT-R1` rồi `RESULT-R2` không tự tạo khoản giảm hoặc thay đổi số dư. Sổ có thể lưu liên kết tới cả hai phiên bản để giải thích bối cảnh, nhưng thay đổi tài chính phải có sự kiện tài chính riêng trong dữ liệu bài tập. Bài không xem xét nội dung kết quả hay lý do chuyên môn của bản sửa.

### Có nhãn hủy ở dòng nguồn

Giả sử dòng nguồn hiện nhãn “hủy” và trong lịch sử đã có số tiền giả lập. Nhãn này chỉ là trạng thái tham chiếu. Nếu chưa có khoản giảm với số tiền và phân bổ đủ dữ kiện thì không tự giảm viện phí, không tự sửa lịch sử tiền và không kết luận có biến động hoàn tiền.

## 10. Quyền truy cập và dấu vết cần tách rõ

Không phải mọi người thấy ACK đều có quyền xem toàn bộ sổ hoặc sửa phân bổ. Ma trận sau là giả định phân quyền cho hệ thống học tập, không mô tả chức danh hoặc quy định của một tổ chức thật.

| Vai trò giả lập | Có thể xem | Không được làm trong phạm vi bài |
|---|---|---|
| Người xem tham chiếu nhà thuốc | Mã xác nhận lịch sử và trạng thái đối chiếu liên quan trong phạm vi được giao | Sửa khoản giảm, xem hồ sơ ngoài phạm vi hoặc thực hiện giao dịch tiền |
| Người đối chiếu viện phí | Dòng phí, ảnh chụp phân bổ, các số dư thuộc phạm vi sổ được cấp quyền | Sửa dữ liệu gốc để xóa chênh lệch, thay đổi nội dung kết quả |
| Người xem phân bổ BH | Phần phân bổ BH và liên kết tài chính tối thiểu cần thiết | Tự gán phần chênh sang NB hoặc truy cập nội dung không liên quan |
| Người kiểm tra dấu vết | Các phiên bản và sự kiện trong phạm vi được cấp | Sửa bản ghi lịch sử hoặc dùng quyền kiểm tra để thay đổi sổ |

Kiểm tra quyền phải áp dụng cho từng sổ và từng thao tác. Việc người dùng có thể mở một màn hình không có nghĩa được mở mọi `ledgerId` bằng cách thay mã trên đường dẫn.

Dấu vết của tình huống cần giải thích được:

- Ai hoặc định danh hệ thống nào ghi nhận yêu cầu đối chiếu trong môi trường giả lập.
- Yêu cầu dựa vào sự kiện, ACK, dòng và phiên bản nào.
- Tổng giảm, phần giảm của từng bên và số dư trước/sau là bao nhiêu.
- Kết quả là ngoại lệ, trả lại kết quả cũ hay ghi một phiên bản mới.
- Thời điểm ghi nhận yêu cầu và thời điểm ghi nhận phiên bản; không sửa ngược ngày để giấu bản tin đến muộn.

Nhật ký không cần sao chép nội dung kết quả hoặc thông tin nhận diện không phục vụ đối chiếu. Mã tham chiếu và liên kết có kiểm soát phù hợp hơn việc nhét toàn bộ hồ sơ vào một ghi chú tài chính.

## 11. Màn hình và báo cáo không được đánh tráo ý nghĩa

Một bản tóm tắt tốt phải cho phép đọc đồng thời bốn lớp số liệu:

1. **Nền:** tổng `1.000.000`, NB `350.000`, BH `650.000`.
2. **Điều chỉnh:** giảm `400.000`, gồm NB `110.000` và BH `290.000`.
3. **Ròng:** tổng `600.000`, NB `240.000`, BH `360.000`.
4. **Đối chiếu tiền giả lập:** NB thừa `110.000`, BH thiếu `160.000`; lịch sử tiền vẫn `550.000`.

Cần thấy `v1 → v2`, mã bản điều chỉnh và tham chiếu lịch sử ngay trong đường truy vết. Bản tổng hợp và chi tiết phải dùng cùng một phiên bản và cùng mốc dữ liệu. Không lấy tổng của `v2` ghép với phân bổ của `v1`.

Tránh các cách trình bày sau:

| Cách trình bày dễ sai | Vì sao sai trong tình huống | Cách thể hiện trung thực |
|---|---|---|
| “Đã hoàn 400.000” | 400.000 là giảm viện phí, không phải tiền đã dịch chuyển | “Giảm viện phí 400.000 đG, phiên bản v2” |
| “Còn thiếu 50.000, người bệnh chịu” | Gộp sai số dư hai bên | NB thừa 110.000; BH thiếu 160.000 |
| Chỉ hiện viện phí ròng 600.000 | Không thấy nguồn thay đổi | Có tổng nền, khoản giảm, ròng và liên kết phiên bản |
| Lịch sử tiền đổi thành 600.000 | Dùng sửa lịch sử để ép cân | Giữ 550.000 và hiển thị chênh lệch |
| “ACK thành công, mọi bước đã xong” | Đồng nhất xác nhận lịch sử với kết quả tài chính | Hiển thị trạng thái từng đối tượng |

## 12. Tiêu chí nghiệm thu cho tình huống giả lập

Các kiểm chứng dưới đây chỉ áp dụng cho dữ liệu bài học, không kết nối cổng thanh toán hoặc hệ thống thật.

| Mã | Dữ kiện/biến thể | Kết quả quan sát được |
|---|---|---|
| K01 | Đủ dữ kiện nền và khoản giảm của tình huống | Một `ADJ-2406-01`, một `v2`; tổng ròng 600.000 |
| K02 | Đọc phân bổ ở `v2` | NB 240.000, BH 360.000; cộng đúng 600.000 |
| K03 | Đọc lịch sử tiền sau đối chiếu | Vẫn hai bản ghi giả lập, tổng 550.000; không có bản ghi biến động tiền mới |
| K04 | Đọc số dư ở `v2` | NB −110.000, BH +160.000; trình bày thừa/thiếu riêng |
| K05 | Nhận lại cùng mã sự kiện và nội dung | Không tạo thêm điều chỉnh; tổng giảm vẫn 400.000 |
| K06 | Cùng mã sự kiện, khác phân bổ | Ngoại lệ; `v2` đã có không bị sửa |
| K07 | Thiếu phần giảm BH | Không suy đoán; không ghi phiên bản mới |
| K08 | Khoản giảm vượt phần nền còn lại | Ngoại lệ; không ép số âm về 0 |
| K09 | Chỉ có nhãn hủy hoặc bản sửa kết quả | Không thay đổi tài chính khi thiếu sự kiện tài chính đủ dữ kiện |
| K10 | Hai lịch hẹn trùng cùng trỏ về một dòng | Không nhân đôi phí hoặc khoản giảm |
| K11 | Người xem thử sổ ngoài phạm vi quyền | Không lộ số dư hoặc dữ liệu hồ sơ của sổ đó |
| K12 | Truy ngược từ `v2` | Thấy được `v1`, từng dòng, bảng phân bổ và ACK lịch sử; không mất bản gốc |

Điểm nghiệm thu quan trọng nhất không phải “màn hình không báo lỗi”, mà là **các phép cân đúng, nguồn rõ, phiên bản không mất và không phát sinh tác động ngoài phạm vi**.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Giảm cả viện phí và số tiền lịch sử để màn hình hết chênh | Nhầm nghĩa vụ trên sổ với tiền đã được ghi nhận; mất khả năng giải thích số dư | Giữ lịch sử 550.000, chỉ ghi khoản giảm 400.000 vào phiên bản mới và tính lại số dư theo bên |
| Dùng tỷ lệ phân bổ hiện tại hoặc tỷ lệ tổng cho mọi dòng | Bỏ qua ảnh chụp theo dòng; cùng tổng giảm vẫn cho sai trách nhiệm NB/BH | Dùng `ALLOC-SNAP-2406`; Sai: giảm NB 140.000 → Đúng: 60.000 + 50.000 = 110.000 |
| Gán tổng số dư +50.000 cho NB | Chỉ nhìn tổng, làm mất NB thừa 110.000 và BH thiếu 160.000 | Hiện từng bên trước tổng gộp, quy ước dấu rõ; không tự bù chéo hai bên |
| Tìm dòng phí theo tên hồ sơ hoặc số thứ tự hiển thị | Tên trùng hay ánh xạ hồ sơ thay đổi có thể đưa khoản giảm sang nhầm lượt | Dùng khóa chủ thể ổn định, `ledgerId`, `lineId`, phiên bản và lịch sử ánh xạ đã được người có thẩm quyền phê duyệt; giữ cả tham chiếu cũ |
| Xóa bản điều chỉnh sai rồi tạo lại cùng mã | Viết đè lịch sử khiến kết quả đã từng đọc không còn giải thích được | Giữ bản cũ; biểu diễn sai khác bằng sự kiện và quan hệ phiên bản riêng theo hợp đồng dữ liệu, không tái dùng mã để giấu thay đổi |
| Gắn số dư vào một hành động thu hoặc hoàn tiền | Suy diễn một kết quả số học thành hành động ngoài phạm vi | Đầu ra chỉ gồm phiên bản sổ và số dư; giữ `moneyMovementCreated=false`, không tạo lệnh hoặc giao dịch tiền |
| Một dòng lỗi nhưng vẫn đánh dấu xong cả nhóm | Chỉ kiểm tổng hoặc ghi thiếu thành phần; báo cáo tổng và chi tiết khác nhau | Kiểm cả nhóm `FL-X/FL-Y`; chỉ hiện `VERSION_RECORDED` khi bản điều chỉnh, sổ, phân bổ và dấu vết cùng nhất quán |

## Bài thực hành

Các bài dưới đây **độc lập**, không cộng dữ liệu giữa các bài hoặc với sản phẩm mẫu. Mọi số tiền dùng đG, mọi mã là giả lập; ACK được cấp sẵn như tham chiếu hộp đen. Chỉ lập bảng dữ liệu và tiêu chí kiểm chứng, không xử lý vật phẩm hoặc thực hiện giao dịch tiền.

### Bài 1. Đối chiếu một dòng và đọc dấu số dư

**Đầu vào:** sổ `LEDGER-A`, sự kiện `EVT-A`, ACK có sẵn `ACK-A`, nền `a1`; một dòng `FA` có tổng 800.000, NB 200.000, BH 600.000. Khoản giảm đã chốt là 160.000, gồm NB 40.000 và BH 120.000. Lịch sử tiền giả lập: NB 180.000, BH 420.000.

**Đầu ra:** bảng ròng ở `a2`, số dư có dấu/thiếu/thừa theo bên, hai đẳng thức kiểm tổng và một câu giải thích vì sao lịch sử tiền không đổi.

### Bài 2. Phân loại bản tin đến lại và xung đột

**Đầu vào:** sổ `LEDGER-B` hiện ở `b2`; đã có `ADJ-B` từ `EVT-B`, ACK có sẵn `ACK-B`, nền `b1`, dòng `FB`, giảm 100.000 = NB 25.000 + BH 75.000. Nội dung khác không thay đổi. Xét riêng từng bản tin sau trên cùng ảnh chụp này:

1. `EVT-B`, cùng nền và dòng, giảm 100.000 = 25.000 + 75.000.
2. `EVT-B`, cùng nền và dòng, giảm 120.000 = 30.000 + 90.000.
3. Mã mới `EVT-B2`, cùng ACK, vẫn yêu cầu nền `b1`, trong khi `b2` đã hiện hành.

**Đầu ra:** bảng ba dòng gồm loại tình huống, kết quả trả về, phiên bản hiện hành sau kiểm tra và lý do. Chỉ rõ tại sao không dùng một mình ACK làm khóa chống trùng.

### Bài 3. Dữ liệu thiếu và tính nguyên vẹn của nhóm

**Đầu vào:** sổ `LEDGER-C`, nền `c1`, ACK có sẵn `ACK-C`; nhóm điều chỉnh mới `EVT-C` phải được ghi nguyên vẹn, gồm:

| Dòng | Tổng nền | NB nền | BH nền | Tổng giảm | Giảm NB | Giảm BH |
|---|---:|---:|---:|---:|---:|---:|
| `FC1` | 300.000 | 100.000 | 200.000 | 90.000 | 30.000 | 60.000 |
| `FC2` | 200.000 | 80.000 | 120.000 | 50.000 | Chưa có | Chưa có |

Lịch sử tiền giả lập NB 150.000, BH 200.000. Xét ba biến thể **tách biệt**: (a) giữ dữ liệu thiếu như bảng; (b) bổ sung ảnh chụp đã chốt của `FC2`: giảm NB 20.000, BH 30.000; (c) thay hai phần giảm của `FC2` bằng NB 90.000, BH −40.000.

**Đầu ra:** trạng thái và phiên bản cho từng biến thể; với (b), tính ròng từng dòng và tổng, số dư theo bên. Với (a) và (c), nêu dữ kiện vi phạm, phần dữ liệu phải giữ và vì sao không dùng việc tổng giảm cân để cho qua.

### Bài 4. Thiết kế nghiệm thu tổng hợp theo sổ và dấu vết

**Đầu vào:** sổ `LEDGER-D`, nền `d1`; hai lịch hẹn `APPT-D1/APPT-D2` được gắn cờ trùng, cùng trỏ tới `ENC-D`, chỉ có một dòng `FD`. Dòng này có nền 900.000 = NB 300.000 + BH 600.000; `EVT-D` tham chiếu ACK có sẵn `ACK-D`, giảm đã chốt 180.000 = NB 60.000 + BH 120.000. Lịch sử tiền NB 260.000, BH 400.000. Quyết định ánh xạ hồ sơ `MAP-D-01` từ mã lịch sử `PERSON-D1` sang mã hiện hành `PERSON-D2` đã được người có thẩm quyền phê duyệt và có dấu vết trước khi bài bắt đầu.

`U-REF` chỉ được xem ACK và trạng thái liên quan, không được xem số dư; `U-REC` được xem/đối chiếu `LEDGER-D`, không có quyền với `LEDGER-E`. Một kết quả tham chiếu có `RESULT-D1 → RESULT-D2`, không kèm sự kiện tài chính mới.

**Đầu ra:** ít nhất 6 tiêu chí Given–When–Then bao phủ số dòng/phiên bản, phép cân từng bên, bản tin đến lại, quyền xem, truy vết hồ sơ và kết quả sửa. Kèm bảng tóm tắt ròng và số dư ở `d2`; không tạo quy trình mới cho ACK, gộp hồ sơ hoặc dịch chuyển tiền.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Ròng ở `a2` là 640.000, được phân bổ và đối chiếu như sau:

| Bên | Ròng ở a2 | Lịch sử tiền | Số dư có dấu | Thiếu | Thừa |
|---|---:|---:|---:|---:|---:|
| NB | 160.000 | 180.000 | −20.000 | 0 | 20.000 |
| BH | 480.000 | 420.000 | +60.000 | 60.000 | 0 |
| Tổng số học | 640.000 | 600.000 | +40.000 | 60.000 | 20.000 |

Kiểm `800.000 − 160.000 = 160.000 + 480.000 = 640.000` và `640.000 − (180.000 + 420.000) = −20.000 + 60.000 = 40.000`. Lịch sử vẫn 600.000 vì khoản giảm chỉ thay trách nhiệm trên sổ, không phải sự kiện tiền.

**Bài 2.**

| Bản tin | Phân loại và kết quả | Phiên bản sau kiểm tra | Vì sao |
|---|---|---|---|
| 1 | Đến lại đúng nội dung; trả cùng `ADJ-B`/`b2` | `b2` | Một sự kiện đã có bộ kết quả đầy đủ không làm giảm lần hai |
| 2 | Xung đột nội dung của `EVT-B`; trả ngoại lệ | `b2` không bị sửa | Cùng mã nhưng khoản giảm khác không phải lần gửi lại tương đương |
| 3 | Sự kiện mới nhưng xung đột phiên bản; không ghi | `b2` | Nền `b1` đã cũ; không tự đổi nền hoặc giả định phần còn lại |

ACK chỉ liên kết dữ kiện lịch sử; theo hợp đồng dữ liệu, cùng ACK có thể có nhiều sự kiện tài chính riêng. Dùng ACK làm khóa duy nhất sẽ không biểu đạt đúng sự khác nhau giữa gửi lại, sự kiện mới và xung đột.

**Bài 3.**

- **(a):** `RECONCILIATION_EXCEPTION`, giữ `c1`, không ghi riêng `FC1`; thiếu phân bổ của `FC2` nên chưa thể xác định ròng theo bên. Giữ lịch sử tiền NB 150.000/BH 200.000, không điền tỷ lệ suy đoán.
- **(b):** `VERSION_RECORDED`, phiên bản mới `c2`. `FC1` ròng 210.000 = NB 70.000 + BH 140.000; `FC2` ròng 150.000 = NB 60.000 + BH 90.000. Tổng `c2`: 360.000 = NB 130.000 + BH 230.000; tổng giảm 140.000 = NB 50.000 + BH 90.000. Số dư NB −20.000 (thừa 20.000), BH +30.000 (thiếu 30.000); `360.000 − 350.000 = 10.000 = 30.000 − 20.000`. Ghi một nhóm vì cả hai dòng đều hợp lệ.
- **(c):** `RECONCILIATION_EXCEPTION`, giữ `c1` và lịch sử tiền. Tổng 90.000 + (−40.000) vẫn bằng 50.000 nhưng phần BH giảm âm, phần NB giảm 90.000 vượt nền NB 80.000. Kiểm tổng không thay thế điều kiện từng bên; không ép số về 0 để che lỗi.

**Bài 4.** Bảng tổng hợp ở `d2`:

| Bên | Ròng ở d2 | Lịch sử tiền | Số dư có dấu | Thiếu | Thừa |
|---|---:|---:|---:|---:|---:|
| NB | 240.000 | 260.000 | −20.000 | 0 | 20.000 |
| BH | 480.000 | 400.000 | +80.000 | 80.000 | 0 |
| Tổng số học | 720.000 | 660.000 | +60.000 | 80.000 | 20.000 |

Tổng chênh 60.000 không phải khoản gán riêng cho NB; bảng giữ nguyên lịch sử tiền và thể hiện trách nhiệm của từng bên.

| Mã | Given | When | Then |
|---|---|---|---|
| D01 | Hai lịch hẹn, một lượt, một `FD` | Đối chiếu `EVT-D` đủ dữ kiện trên `d1` | Một bản điều chỉnh và một `d2`; chỉ một dòng `FD`, không nhân đôi theo lịch hẹn |
| D02 | `d2` được ghi đủ | Đọc tổng và phân bổ ở cùng phiên bản | Ròng 720.000, NB 240.000/BH 480.000; NB −20.000/BH +80.000, lịch sử vẫn 660.000 |
| D03 | Sự kiện đã có kết quả | Nhận lại `EVT-D` đúng nội dung | Trả cùng kết quả, không giảm lần hai hoặc phát sinh lịch sử tiền mới |
| D04 | `U-REF` chỉ có quyền tham chiếu | Yêu cầu số dư `LEDGER-D` | Không lộ số dư, chỉ hiện dữ liệu đúng phạm vi; lưu kết quả kiểm tra quyền |
| D05 | `U-REC` chỉ có quyền với `LEDGER-D` | Yêu cầu `LEDGER-E` | Từ chối theo phạm vi, không lộ dữ liệu sổ ngoài quyền |
| D06 | `MAP-D-01` đã phê duyệt trước đó | Truy ngược từ `d2` | Giữ `PERSON-D1` trên lịch sử và thấy liên kết tới `PERSON-D2`; không tự gộp trong đối chiếu |
| D07 | Có `RESULT-D1 → RESULT-D2`, không có sự kiện tài chính mới | Đọc liên kết bản sửa | Giữ `d2` và các số dư; không suy khoản giảm mới từ trạng thái kết quả |

Các tiêu chí tách phép cân, quyền và dấu vết vì mỗi lớp có thể sai độc lập dù tổng ròng đúng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chỉ có mã ACK lịch sử chưa đủ để xác định khoản giảm viện phí?
2. Khi nào “đã đối chiếu” khác “đã ghi phiên bản”, và vì sao không nên dùng một cờ hoàn tất chung?
3. Vì sao số dư tổng dương vẫn có thể đi cùng số dư NB âm?
4. Thay đổi danh mục hiện tại ảnh hưởng thế nào đến ảnh chụp nền đã được dùng cho kết quả cũ?
5. Mã bản tin vận chuyển khác mã sự kiện tài chính ở điểm nào khi kiểm tra trùng?
6. Dấu vết nguồn gốc của phiên bản sổ và nhật ký truy cập giải thích hai câu hỏi khác nhau nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **ACK chỉ là tham chiếu nguồn có sẵn.** Số giảm và phân bổ phải có trong ảnh chụp tài chính theo đúng dòng/phiên bản; suy từ mã hoặc trạng thái ACK sẽ tạo số liệu không có căn cứ trong bài.
2. **Đã đối chiếu mới xác nhận phép tính hợp lệ; đã ghi phiên bản đòi đủ bộ bản ghi và liên kết.** Một cờ chung có thể che việc thiếu bản điều chỉnh hoặc phân bổ, đồng thời khiến người đọc nhầm với biến động tiền.
3. **Dấu được tính theo từng bên, không theo một quỹ gộp.** Một bên thừa có thể nhỏ hơn phần bên kia thiếu nên tổng vẫn dương; không được lấy tổng để kết luận trách nhiệm riêng của NB.
4. **Không dùng cấu hình mới để viết lại kết quả cũ.** Ảnh chụp nền vẫn là căn cứ tái lập; nếu thiếu ảnh chụp thì báo ngoại lệ, không thay bằng tỷ lệ hiện tại vì sẽ làm đổi phân bổ lịch sử.
5. **Mã vận chuyển nhận diện lần gửi, còn mã sự kiện nhận diện thay đổi nghiệp vụ theo hợp đồng.** Một sự kiện gửi lại có thể mang mã vận chuyển mới; chống trùng chỉ theo lần gửi dễ ghi giảm lặp.
6. **Dấu vết nguồn gốc giải thích phiên bản được hình thành từ nguồn, tác nhân và hoạt động nào; nhật ký truy cập giải thích ai đã thực hiện thao tác, trên đối tượng nào và kết quả ra sao.** Hai lớp bổ trợ nhau; lưu nguồn gốc không tự cấp quyền xem sổ, và nhật ký truy cập không thay cho phép cân tài chính.

</details>

## Checklist trước khi xuất bản

- [ ] Xác nhận mọi mã và số liệu là giả lập; ACK chỉ được tham chiếu như hộp đen có sẵn.
- [ ] Phân biệt hồ sơ, lịch hẹn, lượt, chỉ định, kết quả và dòng viện phí; không nhân dòng vì hai lịch hẹn trùng.
- [ ] Liên kết mỗi khoản giảm tới đúng `ledgerId`, dòng gốc và phiên bản nền, không tìm gần đúng theo tên.
- [ ] Kiểm từng phần giảm không âm, không vượt trách nhiệm nền còn lại và tổng giảm bằng NB + BH.
- [ ] Tính lại ròng theo từng dòng; tổng chi tiết bằng tổng sổ và bằng NB ròng + BH ròng.
- [ ] Giữ nguyên lịch sử tiền giả lập, trình bày quy ước dấu và thiếu/thừa riêng từng bên.
- [ ] Chứng minh bản tin đến lại đúng nội dung trả cùng kết quả; cùng mã khác nội dung thành ngoại lệ.
- [ ] Kiểm xung đột phiên bản và nhóm có một dòng lỗi không phát hành kết quả nửa nhóm.
- [ ] Chỉ hiện `VERSION_RECORDED` khi bản điều chỉnh, sổ, phân bổ và dấu vết đều đầy đủ, nhất quán.
- [ ] Truy được phiên bản cũ, ảnh chụp phân bổ, ACK và ánh xạ hồ sơ đã phê duyệt mà không viết đè lịch sử.
- [ ] Kiểm quyền theo từng sổ và thao tác; người chỉ xem tham chiếu không thấy số dư ngoài quyền.
- [ ] Xác nhận nhãn hủy hoặc bản sửa kết quả không tự tạo khoản giảm, thao tác vật phẩm hay giao dịch tiền.

## Kết luận

Sau một xác nhận lịch sử, điều BA cần làm rõ ở phân hệ viện phí là quan hệ giữa **dòng phí nền, khoản giảm đã chốt, phân bổ từng bên, lịch sử tiền và phiên bản kết quả**. Xác nhận là điểm liên kết truy vết, không phải phép tính và không thay thế trạng thái tài chính.

Với tình huống này, kết quả đúng là viện phí ròng `600.000 đG`, gồm NB `240.000` và BH `360.000`. Lịch sử tiền giả lập giữ nguyên `550.000`; NB có số dư thừa `110.000`, BH có số dư thiếu `160.000`. Một sự kiện đến lại không làm thay đổi các số đó lần nữa. Bài dừng tại kết quả đối chiếu và dấu vết phiên bản, không chuyển sang xử lý thuốc, hướng dẫn chuyên môn y tế hoặc thực hiện giao dịch tiền.

## Tài liệu tham khảo

Các nguồn sau phục vụ đối chiếu khái niệm dữ liệu, không xác lập chính sách hoàn trả, quyền lợi BH hoặc quy trình nghiệp vụ bắt buộc cho cơ sở thật. Bài chọn bản FHIR R4 v4.0.1 để tra cứu nhất quán; đây không phải tuyên bố dùng bản mới nhất. Các mã trạng thái, công thức phân bổ, khóa chống trùng và bộ dữ kiện trong bài là thiết kế riêng của tình huống, không phải cấu trúc FHIR đã được chứng nhận.

1. [HL7 FHIR R4 — Invoice: Scope, Boundaries và Resource Content](https://hl7.org/fhir/R4/invoice.html). Tra cứu quan hệ hóa đơn với Account/ChargeItem, các dòng và thành phần giá, tổng và trạng thái; dùng để đối chiếu lớp chứng từ tài chính, không suy rằng giảm viện phí là tiền đã dịch chuyển.
2. [HL7 FHIR R4 — Provenance: Scope và Boundaries](https://hl7.org/fhir/R4/provenance.html). Tra cứu nguồn, tác nhân, hoạt động hình thành/sửa đổi tài nguyên và tham chiếu tới phiên bản; gợi ý cách mô tả nguồn gốc của kết quả đối chiếu.
3. [HL7 FHIR R4 — AuditEvent: Scope, Background và Resource Content](https://hl7.org/fhir/R4/auditevent.html). Tra cứu nhật ký sự kiện, chủ thể, đối tượng, thao tác, thời điểm và kết quả; dùng để phân biệt dấu vết truy cập với nguồn gốc phiên bản, không thay thế kiểm tra quyền.
