# Nghiệm thu đủ tổng tín chỉ nhưng còn thiếu một nhóm bắt buộc

> **Trọng tâm bài học:** Kiểm chứng đồng thời tổng tín chỉ hợp lệ, mức tối thiểu của từng nhóm và học phần đích danh theo đúng chương trình của sinh viên. **Nguyên tắc cốt lõi:** Tín chỉ thừa ở một nhóm chỉ được đổi nơi đáp ứng yêu cầu khi có căn cứ hợp lệ, không tự bù thiếu nhóm khác hoặc tạo thêm tín chỉ từ cùng một kết quả.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Tính tổng hợp lệ sau khi áp dụng giới hạn nhóm và chọn kết quả học phần có hiệu lực.
- Đối chiếu riêng ngưỡng tổng, ngưỡng từng nhóm và danh sách học phần đích danh để chỉ ra đầy đủ lý do chưa đạt.
- Thiết kế ca nghiệm thu phân biệt tín chỉ thiếu với dữ liệu nền chưa đủ căn cứ đánh giá.
- Kiểm chứng đường học bổ sung hoặc công nhận tín chỉ mà không cộng trùng hay tự chuyển phần thừa.
- Lập bằng chứng nhất quán giữa giao diện, báo cáo và bước phê duyệt, đồng thời tái hiện được lần xét cũ.

## 1. Bối cảnh của ca nghiệm thu

Một sinh viên có tổng tín chỉ tích lũy đạt ngưỡng không có nghĩa là đã hoàn thành chương trình. Sinh viên có thể học thừa các môn tự chọn nhưng thiếu tín chỉ của nhóm định hướng bắt buộc; hoặc đủ số lượng tín chỉ của một nhóm nhưng vẫn thiếu một học phần đích danh phải hoàn thành.

Bài này hướng dẫn nghiệm thu chức năng xét tốt nghiệp theo **cấu trúc chương trình áp dụng cho khóa**, thay vì chỉ kiểm tra một con số tổng. Kết quả cần chứng minh được ba việc:

1. Hệ thống không cho qua hồ sơ thiếu nhóm bắt buộc dù tổng tín chỉ đã đủ.
2. Lý do thiếu được tính đúng, truy được về chương trình, học phần và kết quả có hiệu lực.
3. Khi sinh viên bổ sung đúng phần còn thiếu, hệ thống xét lại được mà không cộng trùng tín chỉ hoặc làm mất dấu kết quả cũ.

Phạm vi là phân tích nghiệp vụ đào tạo trong module `BUSINESS_DOMAIN_EDUCATION`. Không hướng dẫn lại kỹ thuật BA cơ bản, không coi các tham số ví dụ là quy định chung của mọi cơ sở đào tạo.

## 2. Tách các đối tượng trước khi đặt kỳ vọng

| Đối tượng | Ý nghĩa trong ca xét tốt nghiệp | Không được suy diễn |
|---|---|---|
| Học phần | Đơn vị học thuật có mã, số tín chỉ và quan hệ với chương trình | Một học phần luôn thuộc cùng một nhóm ở mọi khóa |
| Nhóm yêu cầu | Một điều kiện của chương trình, chẳng hạn tích lũy ít nhất 12 tín chỉ định hướng | Đạt tổng tín chỉ sẽ tự động đạt nhóm |
| Lớp học phần | Một lần tổ chức dạy học phần, gắn kỳ học, lịch và sức chứa | Được nhận vào lớp đồng nghĩa đã tích lũy tín chỉ |
| Kỳ học | Bối cảnh thời gian mở lớp, đăng ký, học và chốt kết quả | Tất cả điểm trong kỳ đã có hiệu lực tại thời điểm xét |
| Lần đăng ký | Việc sinh viên đăng ký một lớp học phần cụ thể | Hai lần đăng ký cùng học phần tạo ra hai khoản tín chỉ tốt nghiệp |
| Lần thi | Một lần đánh giá thuộc quá trình học hoặc thi lại | Mỗi lần thi đạt đều được cộng thêm tín chỉ |
| Kết quả học phần có hiệu lực | Kết quả được chọn theo chính sách, sau các bước xác nhận cần thiết | Điểm mới nhất nhập trên màn hình luôn là kết quả được phép dùng |
| Quyết định công nhận tín chỉ | Căn cứ cho kết quả được công nhận, học phần hoặc yêu cầu được đáp ứng và số tín chỉ được chấp nhận | Tín chỉ từ nơi khác được tự động xếp vào nhóm còn thiếu |

Điểm quan trọng: xét tốt nghiệp sử dụng kết quả học thuật có hiệu lực và cách ánh xạ vào chương trình. Nó không cộng các dòng lớp học phần, lần đăng ký hoặc lần thi như các khoản tín chỉ độc lập.

## 3. Bộ quy tắc giả lập để nghiệm thu

Toàn bộ dữ liệu dưới đây thuộc **Cơ sở đào tạo Minh An**, một cơ sở giả lập dùng cho học tập:

- Chương trình: `CNTT-K2023-v1`, áp dụng cho khóa tuyển sinh 2023.
- Sinh viên: `SV0231`, theo định hướng Phân tích dữ liệu của chương trình này.
- Chính sách xét: `MA-GRAD-v2`, được giả định áp dụng cho khóa 2023 trong đợt xét `TN-2027-01`.
- Thời điểm chốt minh họa: `2027-06-30 17:00 +07:00`.
- Mọi điều kiện ngoài cấu trúc tín chỉ trong bộ dữ liệu chính đã đạt. Ví dụ này không khẳng định các cơ sở khác có cùng điều kiện về điểm, ngoại ngữ, học phí hay kỷ luật.

### 3.1. Cấu trúc tín chỉ

| Mã nhóm | Nhóm của CNTT-K2023-v1 | Tối thiểu phải đạt | Tối đa được tính vào tổng trong ví dụ |
|---|---|---:|---:|
| G-CHUNG | Kiến thức chung | 24 | 24 |
| G-COSO | Cơ sở ngành | 24 | 24 |
| G-COTLOI | Cốt lõi ngành | 42 | 42 |
| G-DH-DL | Định hướng Phân tích dữ liệu | 12 | 18 |
| G-TUCHON | Tự chọn bổ sung | 18 | 24 |

Tổng tín chỉ đủ điều kiện tốt nghiệp phải **ít nhất 120**, đồng thời từng nhóm phải đạt mức tối thiểu riêng. Các mức tối đa trên là giới hạn tính của ca giả lập, không phải mặc định trong phần mềm.

Các quy tắc bổ sung:

- Mỗi tín chỉ được dùng cho một nhóm tính tín chỉ trong ca này; không cộng trùng giữa các nhóm.
- Tín chỉ trong giới hạn tối đa vẫn được tính vào tổng dù đã vượt mức tối thiểu của nhóm.
- Không chuyển phần vượt của nhóm tự chọn sang nhóm định hướng chỉ vì nhóm định hướng đang thiếu.
- Nhóm G-COTLOI còn có danh sách học phần đích danh bắt buộc. Bộ dữ liệu chính đã hoàn thành toàn bộ danh sách đó.
- Một học phần được học lại hoặc thi lại chỉ tạo ra một khoản tín chỉ được công nhận khi đã đạt, theo quy tắc chọn kết quả của `MA-GRAD-v2`.
- Công nhận tương đương chỉ có hiệu lực khi có quyết định đã phê duyệt và phù hợp chương trình đang áp dụng.
- Quyết định phê duyệt sau thời điểm chốt không tự sửa kết quả của ảnh chụp dữ liệu cũ. Muốn dùng cho đợt này phải mở lại hoặc tạo lần xét mới theo thẩm quyền của cơ sở.

Vì tổng là ngưỡng tối thiểu, sinh viên có thể tốt nghiệp với 123 tín chỉ hợp lệ. Không được lập trình điều kiện “tổng phải đúng bằng 120”.

### 3.2. Hồ sơ trước khi xét

| Nhóm | Tín chỉ đã phân bổ hợp lệ | Tối thiểu | Thiếu | Nhận định |
|---|---:|---:|---:|---|
| G-CHUNG | 24 | 24 | 0 | Đạt |
| G-COSO | 24 | 24 | 0 | Đạt |
| G-COTLOI | 42 | 42 | 0 | Đạt, gồm đủ học phần đích danh |
| G-DH-DL | 9 | 12 | 3 | Chưa đạt |
| G-TUCHON | 21 | 18 | 0 | Đạt, vượt tối thiểu 3 tín chỉ |
| **Tổng** | **120** | **120** | **0 theo tổng** | **Đạt tổng nhưng chưa đạt cấu trúc** |

Cả 21 tín chỉ tự chọn đều hợp lệ và chưa vượt giới hạn 24. Do đó, **120 ở đây thật sự là tổng tín chỉ được tính theo chương trình**, không phải tổng thô gồm môn rớt, môn ngoài chương trình hoặc tín chỉ cộng trùng.

Chênh lệch 3 tín chỉ tự chọn không bù được 3 tín chỉ định hướng còn thiếu. Nếu một hệ thống chỉ kiểm tra `totalCredits >= 120`, hồ sơ này sẽ bị kết luận sai.

## 4. Phát biểu điều kiện nghiệp vụ cần nghiệm thu

Với bộ quy tắc trên:

```text
Đạt cấu trúc tín chỉ =
    tổng tín chỉ hợp lệ >= 120
    VÀ G-CHUNG >= 24
    VÀ G-COSO >= 24
    VÀ G-COTLOI >= 42
    VÀ G-DH-DL >= 12
    VÀ G-TUCHON >= 18
    VÀ hoàn thành mọi học phần đích danh bắt buộc
    VÀ không vi phạm quy tắc phân bổ/cộng trùng.
```

Đây mới là phần cấu trúc tín chỉ. Kết luận đủ điều kiện tốt nghiệp toàn bộ còn phải kết hợp các điều kiện khác thực sự có trong chính sách của cơ sở.

### Sơ đồ đối chiếu từ hồ sơ đến kết luận

```mermaid
flowchart TD
    A["Chọn sinh viên và đợt xét"] --> B["Xác nhận chương trình, định hướng và chính sách"]
    B --> C{"Đủ căn cứ áp dụng?"}
    C -->|Chưa đủ| D["Chờ xử lý dữ liệu, không tự chọn chương trình"]
    C -->|Đã đủ| E["Chốt ảnh đầu vào và chọn kết quả có hiệu lực"]
    E --> F["Phân bổ từng khoản tín chỉ, kiểm tra dùng kép và giới hạn"]
    F --> G["Tính tổng hợp lệ và tín chỉ từng nhóm"]
    G --> H["Đối chiếu học phần đích danh bắt buộc"]
    H --> I{"Tất cả yêu cầu cấu trúc đạt?"}
    I -->|Chưa đạt| J["Ghi mọi lý do thiếu và chặn diện đủ điều kiện"]
    J -->|Có kết quả hoặc căn cứ mới| K["Lập lần xét mới theo thẩm quyền"]
    K --> B
    I -->|Đã đạt| L["Tổng hợp các điều kiện tốt nghiệp còn lại"]
    L --> M["Công bố cùng kết luận cho giao diện, báo cáo và bước duyệt"]
```

### 4.1. Ba con số không được dùng lẫn

1. **Tổng ghi nhận trong lịch sử:** có thể gồm các lần đăng ký, kết quả không đạt hoặc kết quả đã bị thay thế. Không dùng trực tiếp để xét.
2. **Tổng tín chỉ hợp lệ được tính theo chương trình:** đã chọn kết quả có hiệu lực, xử lý học lại, công nhận và giới hạn phân bổ.
3. **Tín chỉ đáp ứng từng nhóm:** phần của tổng hợp lệ được phân bổ cho từng yêu cầu riêng.

Hồ sơ chính có tổng hợp lệ bằng 120 nhưng G-DH-DL chỉ có 9. Hệ thống phải giữ đồng thời hai sự thật đó, không đổi tổng thành 117 chỉ để làm lý do từ chối trông dễ hiểu hơn.

Nếu một chính sách khác chỉ cho tính tối đa 18 tín chỉ tự chọn thì tổng sẽ khác. Khi đó phải đổi bộ quy tắc và kỳ vọng nghiệm thu tương ứng, không âm thầm áp dụng giới hạn khác vào ca hiện tại.

### 4.2. Điều kiện đích danh không đồng nghĩa điều kiện số lượng

Ví dụ một biến thể yêu cầu hoàn thành học phần `DL310` trong nhóm định hướng. Sinh viên có thể có 12 tín chỉ nhóm từ các môn khác nhưng vẫn thiếu DL310.

Khi chính sách thật có yêu cầu này, cần nghiệm thu cả:

- Mức tối thiểu tín chỉ nhóm.
- Tập học phần đích danh hoặc tổ hợp thay thế được phê duyệt.

Không tự thêm yêu cầu DL310 vào bộ dữ liệu chính: bộ chính chỉ yêu cầu 12 tín chỉ thuộc danh mục G-DH-DL.

## 5. Dữ liệu phải đi cùng lần xét

Một kết luận có thể giải trình cần tối thiểu các mối liên hệ sau:

| Dữ liệu | Ví dụ | Dùng để kiểm chứng |
|---|---|---|
| Cơ sở, chương trình, khóa | Minh An / CNTT-K2023-v1 / K2023 | Không lấy chương trình của khóa sau |
| Định hướng đang có hiệu lực | Phân tích dữ liệu | Chọn đúng nhóm định hướng phải hoàn thành |
| Chính sách, phạm vi áp dụng | MA-GRAD-v2 / K2023 | Chọn đúng ngưỡng và cách tính |
| Đợt xét, thời điểm chốt | TN-2027-01 / thời điểm nêu trên | Quyết định nào được đưa vào ảnh chụp dữ liệu |
| Danh mục nhóm và học phần | G-DH-DL cùng các học phần được chấp nhận | Môn nào thực sự đáp ứng nhóm |
| Kết quả được chọn | Kết quả đạt của lần học hợp lệ | Không cộng cả lần học cũ và lần học lại |
| Căn cứ công nhận | Mã quyết định và ngày phê duyệt | Không dùng yêu cầu đang chờ duyệt như kết quả cuối |
| Phân bổ tín chỉ | Học phần → nhóm → số tín chỉ | Không dùng cùng một khoản cho hai nhóm |
| Chi tiết đánh giá | Đạt tổng; thiếu G-DH-DL 3 tín chỉ | Giao diện, báo cáo và bước duyệt thống nhất |
| Lần chạy và ảnh chụp đầu vào | RUN-01 / SNAP-01 | Tái hiện kết quả và so sánh khi xét lại |

Lưu phiên bản chương trình thôi chưa đủ nếu định hướng hoặc ánh xạ tương đương thay đổi. Lần xét phải chỉ ra tập quy tắc và các quyết định đã được dùng.

Không được mặc định chương trình có ngày ban hành mới nhất là chương trình của sinh viên. Nếu có chuyển chương trình hoặc chuyển định hướng, phải có quyết định hợp lệ và cách chuyển tiếp tương ứng trước khi xét.

## 6. Sản phẩm mẫu: nghiệm thu hồ sơ SV0231 từ đầu vào đến kết luận

### 6.1. Tiền điều kiện

- Đã xác nhận SV0231 thuộc CNTT-K2023-v1, định hướng Phân tích dữ liệu.
- MA-GRAD-v2 được cấu hình đúng phạm vi và đợt xét.
- Kết quả có hiệu lực của sinh viên được phân bổ đúng như bảng 120 tín chỉ.
- Không có phúc khảo, công nhận hoặc thay đổi chương trình đang chờ xử lý trong bộ dữ liệu chính.
- Các điều kiện tốt nghiệp ngoài cấu trúc tín chỉ đều đạt.
- Người thực hiện có quyền chạy xét; người duyệt không được bỏ qua điều kiện bắt buộc chỉ bằng thao tác giao diện.

### 6.2. Thao tác và điểm quan sát

1. Chọn đúng đợt TN-2027-01 và hồ sơ SV0231.
2. Chạy xét trên ảnh chụp đầu vào đã chốt.
3. Mở chi tiết cấu trúc tín chỉ.
4. Kiểm tra trạng thái ở màn hình hồ sơ, danh sách dự kiến đủ điều kiện, báo cáo và kết quả tác vụ nền nếu có.
5. Thử đưa hồ sơ vào bước phê duyệt danh sách đủ điều kiện bằng đường xử lý nghiệp vụ được hỗ trợ.
6. Chạy lại trên cùng dữ liệu và cùng phiên bản quy tắc.

### 6.3. Kết quả mong đợi

| Điểm kiểm tra | Kỳ vọng |
|---|---|
| Tổng tín chỉ hợp lệ | Hiển thị 120/120, đánh giá đạt điều kiện tổng |
| Nhóm G-DH-DL | Hiển thị 9/12, thiếu 3 tín chỉ |
| Nhóm G-TUCHON | Hiển thị 21, đạt, không tự điều chuyển 3 tín chỉ |
| Kết luận cấu trúc | Chưa đạt |
| Kết luận toàn bộ hồ sơ | Chưa đủ điều kiện trong bộ dữ liệu chính |
| Lý do | Gắn rõ nhóm định hướng còn thiếu và chương trình đang dùng |
| Danh sách đủ điều kiện | Không chứa SV0231 |
| Bước duyệt | Không cho thông qua như hồ sơ đã đủ điều kiện |
| Chạy lại cùng đầu vào | Cùng kết quả, không sinh thêm tín chỉ hoặc phân bổ trùng |

Thông báo phù hợp:

> Chưa đủ điều kiện xét tốt nghiệp theo CNTT-K2023-v1 và MA-GRAD-v2. Tổng tín chỉ hợp lệ: 120, đạt ngưỡng 120. Nhóm Định hướng Phân tích dữ liệu: 9/12, còn thiếu 3 tín chỉ.

Không nên chỉ báo “Thiếu tín chỉ” vì câu này khiến sinh viên tưởng tổng chưa đủ. Cũng không nên báo “Đã hoàn thành chương trình” rồi thêm cảnh báo nhỏ về nhóm còn thiếu.

### 6.4. Sản phẩm đầu ra dùng để ký nghiệm thu

Kết thúc các thao tác ở mục 6.2, người nghiệm thu lập phiếu NT-SV0231-01 dưới đây; phiếu là bằng chứng về hành vi hệ thống, không phải quyết định tốt nghiệp. Bộ chính đã có đủ dữ liệu, nên không được đổi kết luận thành “chưa thể đánh giá” chỉ để tránh ghi nhận phần thiếu.

| Trường của phiếu NT-SV0231-01 | Giá trị và bằng chứng |
|---|---|
| Đối tượng, phạm vi | Minh An; SV0231; CNTT-K2023-v1; định hướng Phân tích dữ liệu; MA-GRAD-v2; TN-2027-01 |
| Phiên bản đầu vào | RUN-01 dùng SNAP-01 tại mốc chốt 2027-06-30 17:00 +07:00; lưu danh sách kết quả và các căn cứ được chọn |
| Phân bổ hợp lệ | G-CHUNG 24; G-COSO 24; G-COTLOI 42; G-DH-DL 9; G-TUCHON 21; không cộng trùng |
| Đánh giá tổng | 24 + 24 + 42 + 9 + 21 = 120; đạt tổng, không hạ số hiển thị xuống 117 |
| Đánh giá từng nhóm | Bốn nhóm đạt; G-DH-DL thiếu 12 − 9 = 3; học phần đích danh cốt lõi trong bộ chính đã đủ |
| Kết luận học thuật | Chưa đạt cấu trúc; vì các điều kiện khác đạt theo bộ chính, toàn bộ hồ sơ chưa đủ điều kiện |
| Đầu ra cần kiểm chứng | Giao diện, file danh sách, báo cáo và đường phê duyệt đều không coi SV0231 là đã đủ điều kiện; thông báo nêu đúng nhóm thiếu |
| Chạy lại và dấu vết | Cùng SNAP-01 và chính sách cho cùng kết quả; lưu người thực hiện, lần chạy và liên kết bằng chứng, không sinh khoản tín chỉ mới |

**Ba lựa chọn thiết kế và lý do:**

1. **Giữ tổng và kết quả nhóm thành hai phép kiểm độc lập.** Tổng 120 là số đúng của bộ chính, còn nhóm 9/12 cũng là số đúng; cách này giúp người học biết phải bổ sung đúng nhóm thay vì học bất kỳ môn nào cho tăng tổng.
2. **Giữ phân bổ đến từng khoản kết quả học phần.** Nhờ đó chứng minh được TC315 chuyển nhóm không làm tăng tổng và hai lần học của cùng một học phần không tạo hai khoản tín chỉ.
3. **Gắn phiếu với SNAP-01 và phát kết luận thống nhất.** Có thể tái dựng lần xét cũ và kiểm tra mọi đường sử dụng; chặn nút trên một màn hình không đủ nếu file xuất hoặc bước duyệt vẫn nhận hồ sơ.

**Nhánh ngoại lệ.** Nếu thiếu phiên bản chương trình hoặc không xác định được định hướng như NT-16, dừng đánh giá để xử lý dữ liệu; không tự gán chương trình có ngưỡng thuận lợi. Nếu quyết định công nhận TC315 đến sau thời điểm chốt, RUN-01 vẫn giữ nguyên kết luận; chỉ lần xét mới có thẩm quyền mới dùng quyết định đó. Với quyết định đổi phân bổ hợp lệ, kết quả mới là định hướng 12, tự chọn 18, tổng vẫn 120; phải kiểm tra lại học phần đích danh và các điều kiện khác trước khi chuyển hồ sơ sang chờ duyệt.

## 7. Ma trận các ca đối chiếu

Các ca bên dưới **độc lập**; mỗi ca bắt đầu từ dữ liệu được nêu, không cộng dồn thay đổi của ca trước.

| Mã | Biến thể đầu vào | Kết quả cần thấy |
|---|---|---|
| NT-01 | Tổng 120; định hướng 9; tự chọn 21 như bộ chính | Đạt tổng, thiếu định hướng 3, chưa đủ điều kiện |
| NT-02 | Tổng 120; định hướng 12; tự chọn 18; các nhóm khác giữ nguyên | Đạt cấu trúc và đủ điều kiện nếu các điều kiện khác vẫn đạt |
| NT-03 | Tổng 119; định hướng 12; tự chọn 17 | Thiếu tổng 1 và thiếu tự chọn 1; không chỉ báo một lý do |
| NT-04 | Tổng 126; định hướng 9; tự chọn 24; cốt lõi tăng thêm 3 nhưng bị chặn bởi trần 42 | Dữ liệu khai tổng 126 không nhất quán; phải tính lại tổng hợp lệ là 123, vẫn thiếu định hướng 3 |
| NT-05 | Học phần định hướng 3 tín chỉ đã đăng ký, chưa có kết quả đạt | Không tăng 9 thành 12; vẫn thiếu 3 |
| NT-06 | Có hai lần đăng ký cùng một học phần định hướng 3 tín chỉ, một lần không đạt, một lần đạt | Chỉ tính một khoản 3 tín chỉ từ kết quả được chọn |
| NT-07 | Thi lại cùng học phần đạt, trước đó chưa được công nhận tín chỉ | Có thể tăng nhóm từ 9 lên 12 sau khi kết quả có hiệu lực; không cộng riêng từng lần thi |
| NT-08 | Hồ sơ công nhận 3 tín chỉ định hướng đang chờ duyệt | Không tự cộng; báo thiếu theo kết quả hiện có và hiển thị hồ sơ đang chờ xử lý |
| NT-09 | Công nhận 3 tín chỉ được phê duyệt trước chốt, ánh xạ đúng G-DH-DL | Tính đúng 3 tín chỉ; đạt nhóm nếu không trùng khoản đã tính |
| NT-10 | Quyết định công nhận có sau thời điểm chốt của SNAP-01 | Không thay kết quả RUN-01; lần xét mới chỉ thay đổi nếu được phép dùng quyết định đó |
| NT-11 | Lấy nhầm chương trình khóa 2024 có mức định hướng 9 | Không được chấp nhận kết quả đạt cho SV0231; phát hiện sai chương trình áp dụng |
| NT-12 | Tín chỉ đủ mọi nhóm nhưng một học phần đích danh bắt buộc của cốt lõi chưa hoàn thành | Chưa đạt yêu cầu học phần đích danh; không suy từ số 42 là đã hoàn thành danh sách |
| NT-13 | Một học phần 3 tín chỉ được cộng vào cả định hướng và tự chọn trong ca cấm dùng kép | Phát hiện phân bổ sai; không kết luận đủ điều kiện từ tổng đã cộng trùng |
| NT-14 | Học thêm môn tự chọn 3 tín chỉ từ bộ chính, tự chọn lên 24, tổng lên 123 | Vẫn thiếu định hướng 3; không dùng “tổng cao hơn ngưỡng” để cho qua |
| NT-15 | Bổ sung một môn đúng định hướng 3 tín chỉ, đã đạt và có hiệu lực | Định hướng 12, tự chọn 21, tổng 123; đạt cấu trúc |
| NT-16 | Thiếu thông tin phiên bản chương trình hoặc không xác định được định hướng | Chưa thể kết luận; đưa vào xử lý dữ liệu, không tự chọn phiên bản thuận lợi nhất |

NT-04 cố ý chứa một số tổng được khai không đúng giới hạn nhóm. Tính lại là 24 + 24 + 42 + 9 + 24 = 123. Ca này khác NT-01: NT-01 đã có tổng hợp lệ đúng 120 và vẫn bị chặn vì cấu trúc.

Với NT-12, cần tạo rõ học phần thay vào có thể được tính tín chỉ nhóm nhưng không thay thế được học phần đích danh còn thiếu theo chính sách. Nếu không có dữ liệu như vậy, ca kiểm thử chưa chứng minh được sự khác biệt giữa hai loại điều kiện.

## 8. Kiểm chứng đường bổ sung phần thiếu

Chỉ ra “thiếu 3 tín chỉ” chưa đủ nếu hệ thống gợi ý sinh viên học sai chương trình hoặc hứa chắc một chỗ học không tồn tại.

Giả sử `DL330` là học phần 3 tín chỉ thuộc G-DH-DL trong CNTT-K2023-v1; học phần tiên quyết của nó là `DL220`. `DL330-01` là lớp mở trong kỳ `HK1-2027`.

| Tình huống liên thông | Điều cần xác minh |
|---|---|
| Điều kiện tiên quyết | Kiểm tra kết quả DL220 theo chính sách áp dụng cho K2023; không lấy quan hệ tiên quyết của K2024 |
| Trùng lịch | Nếu DL330-01 trùng với lớp sinh viên đang đăng ký, gợi ý bổ sung không được coi là một đăng ký đã thành công |
| Tranh suất cuối | Hai sinh viên cùng xin chỗ cuối không được cùng được xác nhận vào lớp; việc SV0231 cần tốt nghiệp không tự tạo thêm suất |
| Danh sách chờ | Vị trí chờ không phải lần đăng ký đã được xác nhận, càng không phải tín chỉ tích lũy |
| Học lại | Nếu học phần cũ chưa đạt, kết quả đạt lần học lại có thể bổ sung tín chỉ; nếu đã được tính đủ trước đó thì không được cộng thêm cùng học phần lần nữa |
| Phúc khảo | Đơn phúc khảo chưa duyệt không biến điểm chưa đạt thành đạt; quyết định và kết quả có hiệu lực mới được dùng ở lần xét phù hợp |
| Công nhận tín chỉ | Chỉ một quyết định đủ thẩm quyền, đúng chương trình và đúng nhóm mới có thể đáp ứng phần thiếu |

Trạng thái “đã đăng ký DL330-01” có thể hỗ trợ tư vấn kế hoạch học. Nó không phải bằng chứng SV0231 đã hoàn thành G-DH-DL.

Nếu cơ sở có thứ tự ưu tiên khi mở chỗ cho sinh viên sắp tốt nghiệp, quy tắc đó phải có phiên bản và phạm vi riêng. Không tự suy ra ưu tiên, bỏ qua tiên quyết hoặc phá quy tắc chống trùng lịch để làm cho ca xét tốt nghiệp đạt.

## 9. Hai đường xét lại hợp lệ

### 9.1. Hoàn thành thêm một học phần định hướng

Bắt đầu lại từ bộ chính:

- SV0231 học và đạt DL330, 3 tín chỉ.
- Kết quả được xác nhận có hiệu lực trước thời điểm chốt của lần xét mới.
- Không có khoản tín chỉ DL330 nào đã được tính trước đó.

Kết quả mới:

| Nhóm | Trước | Sau |
|---|---:|---:|
| G-DH-DL | 9 | 12 |
| G-TUCHON | 21 | 21 |
| Tổng hợp lệ | 120 | 123 |

Cấu trúc tín chỉ đạt. Tổng 123 không phải lỗi vượt “đúng 120” vì chính sách chỉ đặt mức tối thiểu và cả hai nhóm vẫn nằm trong giới hạn của ca.

### 9.2. Điều chỉnh phân bổ bằng quyết định hợp lệ

Một biến thể độc lập giả định học phần `TC315`, 3 tín chỉ, đang thuộc phần 21 tín chỉ tự chọn. Cơ sở ban hành quyết định công nhận TC315 đáp ứng một học phần định hướng của CNTT-K2023-v1; quyết định có hiệu lực cho sinh viên và đợt xét mới.

Nếu chính sách cho phép đổi phân bổ:

1. Lưu căn cứ quyết định và phân bổ cũ.
2. Gỡ khoản 3 tín chỉ TC315 khỏi G-TUCHON trong phương án phân bổ mới.
3. Đưa đúng khoản đó vào G-DH-DL.
4. Kiểm tra lại tất cả nhóm, danh sách học phần đích danh và tổng.
5. Tạo kết quả lần xét mới; không sửa âm thầm kết quả đã chốt trước đó.

Kết quả: định hướng 12, tự chọn 18, tổng vẫn 120. Đây là **đổi nơi đáp ứng yêu cầu**, không sinh thêm 3 tín chỉ.

Nếu quyết định chỉ công nhận TC315 là tự chọn thì không được dùng nó cho định hướng. Nếu gỡ khỏi tự chọn làm nhóm tự chọn thiếu, hệ thống phải hiển thị phần thiếu mới thay vì chỉ nhìn nhóm định hướng đã đạt.

## 10. Kết quả học thuật và luồng xử lý hồ sơ

Cần tách hai câu hỏi:

- Với bằng chứng đã có hiệu lực, các điều kiện học thuật đạt hay chưa?
- Hồ sơ được xử lý ở bước nào: chờ bổ sung, chờ đối soát, chờ duyệt hay đã chốt?

Ví dụ thiết kế trạng thái:

| Bối cảnh | Kết quả đánh giá cấu trúc | Trạng thái xử lý có thể dùng |
|---|---|---|
| Bộ chính, dữ liệu đầy đủ | Chưa đạt, thiếu G-DH-DL 3 | Chờ bổ sung điều kiện |
| Thiếu phiên bản chương trình | Chưa thể đánh giá | Chờ xử lý dữ liệu |
| Công nhận đang chờ duyệt | Chưa đạt theo bằng chứng hiện có; có hồ sơ liên quan đang chờ | Chờ xử lý công nhận, chưa phê duyệt tốt nghiệp |
| Đủ cấu trúc, còn thiếu một điều kiện khác | Đạt cấu trúc, toàn bộ chưa đạt | Chờ bổ sung điều kiện khác |
| Tất cả điều kiện đạt | Đạt | Chờ duyệt danh sách theo quy trình |
| Quyết định tốt nghiệp đã ban hành | Kết quả gắn lần xét được duyệt | Đã công nhận tốt nghiệp |

Tên trạng thái thực tế phụ thuộc cơ sở. Điều phải giữ là: “đang chờ xử lý” không được hiểu là “đã được miễn điều kiện”, và “đạt cấu trúc tín chỉ” không tự đồng nghĩa “đã có quyết định tốt nghiệp”.

Một ngoại lệ được phê duyệt, nếu quy chế có cho phép, phải là căn cứ riêng với người duyệt, phạm vi và phiên bản áp dụng. Người nghiệm thu không được tự tạo nút bỏ qua nhóm để làm ca kiểm thử thành công.

## 11. Bằng chứng để ký nghiệm thu

Không chỉ lưu ảnh màn hình tổng tín chỉ. Hồ sơ nghiệm thu cần đủ để người quản lý đào tạo kiểm tra lại:

- Mã sinh viên đã được ẩn danh nếu chia sẻ ra ngoài nhóm có quyền.
- Chương trình K2023, định hướng, chính sách và đợt xét thực tế được dùng.
- Bảng phân bổ tín chỉ theo nhóm và dấu vết từng học phần.
- Trạng thái kết quả được chọn, lần học lại hoặc công nhận liên quan.
- Tổng hợp lệ 120, nhóm định hướng 9/12 và lý do thiếu 3 trong NT-01.
- Bằng chứng SV0231 không xuất hiện trong danh sách đủ điều kiện và không bị cho qua ở bước duyệt.
- Kết quả lần xét lại sau bổ sung đúng nhóm.
- Liên kết giữa lần xét cũ và mới, người thực hiện và thời điểm thao tác.

Nếu giao diện ghi “chưa đủ điều kiện” nhưng file xuất danh sách vẫn đưa SV0231 vào diện đủ, ca chưa đạt. Nếu ứng dụng chỉ chặn nút trên màn hình nhưng luồng duyệt khác vẫn cho hồ sơ qua, cũng chưa đạt.

### Điều kiện chấp nhận tối thiểu

1. NT-01 chứng minh tổng hợp lệ đạt nhưng cấu trúc không đạt.
2. Không có cơ chế bù nhóm tự phát hoặc cộng trùng.
3. NT-02 và NT-15 chứng minh không chặn nhầm hồ sơ thật sự đủ.
4. Các ca học lại, phúc khảo và công nhận dùng đúng kết quả có hiệu lực.
5. Thiếu dữ liệu nền được phân biệt với sinh viên chưa hoàn thành yêu cầu.
6. Tất cả nơi tiêu thụ kết quả dùng cùng kết luận và cùng căn cứ.
7. Lần xét cũ có thể tái hiện, lần xét mới không làm mất lịch sử.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa và dấu hiệu kiểm chứng |
|---|---|---|
| Chỉ kiểm tra tổng từ 120 trở lên rồi cho qua | Bỏ sót nhóm định hướng 9/12 dù tổng thật sự hợp lệ | Kiểm tra ngưỡng tổng, từng nhóm, học phần đích danh và phân bổ bằng điều kiện đồng thời; NT-01 phải bị chặn |
| Đổi tổng 120 thành 117 để diễn đạt “thiếu 3” | Làm sai số tổng và khiến người học hiểu nhầm mọi tín chỉ thiếu đều thay thế được | Giữ tổng 120, hiển thị riêng G-DH-DL 9/12 và thiếu 3; đối chiếu cùng bảng phân bổ |
| Cộng cùng kết quả vào cả định hướng và tự chọn | Nhân đôi quyền đáp ứng yêu cầu, kết luận đạt từ phân bổ không hợp lệ | Theo dõi từng khoản nguồn và nhóm đích; khi đổi phân bổ hợp lệ, gỡ khỏi nhóm cũ rồi tính lại toàn bộ |
| Dùng chương trình ban hành mới nhất cho mọi sinh viên | Khóa sau có ngưỡng khác làm sinh viên khóa 2023 đạt nhầm | Xác nhận CNTT-K2023-v1 và định hướng có hiệu lực; thiếu căn cứ thì chờ xử lý, không chọn phiên bản dễ đạt |
| Tính lớp đã đăng ký, vị trí chờ hoặc yêu cầu công nhận như tín chỉ đã đạt | Kế hoạch học và hồ sơ chờ duyệt bị biến thành kết quả tích lũy | Chỉ chọn kết quả hoặc quyết định có hiệu lực trong phạm vi lần xét; dùng NT-05 và NT-08 để chứng minh chưa tăng nhóm |
| Thấy nhóm đủ số lượng thì bỏ kiểm tra môn đích danh | Sinh viên đủ 42 tín chỉ cốt lõi vẫn thiếu một môn không có thay thế được duyệt | Đối chiếu cả tập học phần bắt buộc; dựng rõ dữ kiện NT-12 để số lượng đạt nhưng môn đích danh chưa đạt |
| Sửa trực tiếp RUN-01 khi nhận căn cứ mới | Mất khả năng giải thích kết luận tại mốc chốt cũ, các nơi hiển thị có thể lệch nhau | Giữ SNAP-01 và kết quả cũ; mở lại theo quy trình hoặc tạo lần xét mới, lưu quan hệ và phát cùng kết luận cho các đầu ra |

## Bài thực hành

Mỗi bài dưới đây là một hồ sơ hoặc bộ kiểm thử độc lập tại Minh An, dùng CNTT-K2023-v1 và MA-GRAD-v2. Không cộng dồn thay đổi giữa các bài; các điều kiện ngoài cấu trúc tín chỉ đều đạt nếu đề không nói khác.

### Bài 1. Tổng cao hơn ngưỡng nhưng thiếu một tín chỉ đúng nhóm

SV0401 có tín chỉ đã phân bổ hợp lệ lần lượt là G-CHUNG 24, G-COSO 24, G-COTLOI 42, G-DH-DL 11 và G-TUCHON 21. Mọi học phần đích danh đã hoàn thành, không có khoản trùng, không có hồ sơ chờ xử lý. Hãy lập bảng tổng hợp lệ, trạng thái từng nhóm, phần thiếu và kết luận toàn bộ hồ sơ; viết một thông báo ngắn không làm người học hiểu sai phần còn thiếu.

### Bài 2. Phân biệt tổng thô và tổng bị giới hạn

SV0402 có 24 tín chỉ chung, 24 cơ sở, 45 cốt lõi, 12 định hướng và 18 tự chọn. Tất cả kết quả đã có hiệu lực và không trùng; đủ học phần đích danh. Trong 45 tín chỉ cốt lõi, 42 tín chỉ được chọn đã đáp ứng đủ yêu cầu, 3 tín chỉ còn lại vượt trần và không được chuyển sang nhóm khác. Hãy tính tổng thô, tổng hợp lệ sau trần 42, kết quả từng nhóm và kết luận cấu trúc; cho biết bằng chứng nào phải giữ để giải thích chênh lệch hai tổng.

### Bài 3. Đủ số liệu lịch sử nhưng thiếu căn cứ chương trình

Hồ sơ SV0403 có bảng lịch sử ghi tổng 120 và nhãn định hướng Phân tích dữ liệu. Kho dữ liệu chứa hai bản chương trình CNTT-K2023-v1 và CNTT-K2024-v1, nhưng hồ sơ nhập học và quyết định chuyển chương trình của riêng SV0403 chưa được đối soát, nên chưa xác nhận được bản nào đang áp dụng. Nhân viên đề nghị chọn bản có mức định hướng thấp hơn để thông qua. Hãy phân loại kết quả đánh giá, trạng thái xử lý, đầu vào cần bổ sung và hành vi phê duyệt phải chặn. Không tự suy hồ sơ này là SV0231 hoặc gán cho nó quyết định chuyển chương trình.

### Bài 4. Thiết kế kiểm thử kết luận nhất quán và xét lại

Bộ kiểm thử KT-04 độc lập dùng đúng dữ liệu NT-01 của SV0231: 24, 24, 42, 9, 21; mọi học phần đích danh và điều kiện khác đạt. RUN-04A dùng SNAP-04A. Giao diện đang hiển thị “chưa đủ điều kiện”, nhưng file xuất vẫn ghi “đủ” và đường duyệt khác vẫn thông qua. Ở nhánh xét lại độc lập, DL330 có 3 tín chỉ đúng G-DH-DL, chưa từng được tính, đã đạt và có hiệu lực trước chốt của SNAP-04B; MA-GRAD-v2 không đổi. Hãy viết ít nhất bốn tiêu chí Given–When–Then phủ lần xét ban đầu, đường duyệt khác, chạy lại cùng ảnh và lần xét mới; nêu rõ tổng, nhóm định hướng, tự chọn và cách giữ lịch sử.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

1. Tổng hợp lệ là 24 + 24 + 42 + 11 + 21 = 122. G-CHUNG, G-COSO, G-COTLOI và G-TUCHON đạt; G-DH-DL thiếu 1 vì chỉ có 11/12. Hồ sơ chưa đủ điều kiện dù tổng lớn hơn 120 và các điều kiện khác đều đạt. Thông báo: “Tổng hợp lệ 122, đạt ngưỡng 120; nhóm Định hướng Phân tích dữ liệu 11/12, còn thiếu 1 tín chỉ theo CNTT-K2023-v1 và MA-GRAD-v2.” Không gợi ý học thêm bất kỳ môn tự chọn nào để bù nhóm.
2. Tổng thô là 123; tổng hợp lệ là 24 + 24 + 42 + 12 + 18 = 120. Tất cả nhóm đạt và học phần đích danh đã đủ theo đề, nên cấu trúc đạt. Lưu danh sách kết quả nguồn, 42 tín chỉ cốt lõi được chọn, 3 tín chỉ vượt trần bị loại khỏi tổng cùng căn cứ trần của MA-GRAD-v2; không xóa kết quả học đã có hoặc tự đổi nhóm để giải thích.
3. Chưa thể kết luận đạt hay thiếu cấu trúc vì chưa xác định được bộ quy tắc áp dụng; trạng thái phù hợp là chờ xử lý dữ liệu. Cần hồ sơ nhập học, khóa, định hướng có hiệu lực và quyết định chuyển chương trình hoặc căn cứ không chuyển đã được xác minh. Chặn việc phê duyệt như hồ sơ đủ điều kiện cho đến khi có căn cứ rồi chạy đối chiếu; không chọn bản thuận lợi theo số 120 hoặc theo nhãn định hướng chưa đối soát.
4. Bốn tiêu chí mẫu:
   - **Given** SNAP-04A đúng bộ NT-01, **When** chạy RUN-04A, **Then** tổng 120 đạt nhưng G-DH-DL 9/12, tự chọn 21 và cấu trúc chưa đạt; giao diện, file xuất và báo cáo cùng kết luận, không có SV0231 trong diện đủ điều kiện.
   - **Given** RUN-04A chưa đạt, **When** gọi đường duyệt nghiệp vụ khác được hỗ trợ, **Then** không thông qua như hồ sơ đủ điều kiện; không chỉ kiểm tra một nút bị vô hiệu hóa.
   - **Given** cùng SNAP-04A và MA-GRAD-v2, **When** chạy lại, **Then** vẫn tổng 120, định hướng 9, tự chọn 21, không sinh khoản tín chỉ hoặc phân bổ mới.
   - **Given** SNAP-04B có thêm đúng khoản DL330 đạt, **When** tạo lần xét RUN-04B, **Then** định hướng 12, tự chọn 21, tổng 123 và cấu trúc đạt; toàn bộ hồ sơ chuyển theo quy trình phù hợp vì điều kiện khác đạt theo đề. Giữ RUN-04A/SNAP-04A và liên kết đến lần xét mới, không sửa lịch sử thành đạt.

</details>

## Câu hỏi tự kiểm tra

Dùng đúng CNTT-K2023-v1 và MA-GRAD-v2 của bài. Các tình huống độc lập; ngoài điểm được nêu, dữ liệu giữ như bộ chính.

1. SV0231 học thêm một môn tự chọn 3 tín chỉ, đã đạt. Hệ thống hiển thị tổng 123 và “đủ điều kiện”. Kết luận đó đúng không?
2. SV0231 được xác nhận vào danh sách chờ DL330-01. Có được tính nhóm định hướng thành 12 không?
3. Quyết định đổi phân bổ TC315 từ tự chọn sang định hướng đã có hiệu lực cho lần xét mới. Tổng và hai nhóm thay đổi thế nào?
4. DL330 đã đạt nhưng kết quả chỉ được xác nhận sau thời điểm chốt SNAP-01. Có nên sửa trực tiếp RUN-01 không?
5. Tổng và mọi ngưỡng nhóm đều đạt, nhưng dữ liệu cho thấy thiếu một học phần đích danh thuộc cốt lõi, không có quyết định thay thế. Có thể ký nghiệm thu kết luận “đủ điều kiện” không?
6. Công nhận 3 tín chỉ thuộc định hướng đã được phê duyệt, nhưng chính khoản này đang được tính ở tự chọn. Cần kiểm tra điều gì trước khi xét lại?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Sai. Tự chọn lên 24 và tổng lên 123, nhưng định hướng vẫn 9/12.
2. Không. Danh sách chờ không phải tín chỉ đã tích lũy; ngay cả đăng ký thành công cũng chưa đủ.
3. Định hướng từ 9 lên 12, tự chọn từ 21 xuống 18, tổng vẫn 120. Phải kiểm tra các điều kiện khác sau phân bổ.
4. Không sửa âm thầm. Giữ lần xét cũ; thực hiện quy trình mở lại hoặc lần xét mới có thẩm quyền với thời điểm chốt phù hợp.
5. Không. Điều kiện học phần đích danh là một yêu cầu riêng, không được thay bằng tổng tín chỉ nhóm.
6. Kiểm tra phạm vi và hiệu lực quyết định, gỡ hoặc xử lý phân bổ cũ theo chính sách cấm dùng kép, tính lại cả hai nhóm và tổng. Không tăng tổng chỉ vì khoản đã có được đổi nhãn.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Xác nhận đúng cơ sở, chương trình áp dụng, khóa, định hướng và phiên bản chính sách của hồ sơ.
- [ ] Tái tính được tổng hợp lệ từ các khoản kết quả có hiệu lực, không lấy tổng các lần đăng ký hoặc lần thi.
- [ ] Áp dụng đúng giới hạn nhóm của bộ giả lập; giữ giải thích cho tín chỉ vượt trần không được tính.
- [ ] Kiểm tra đồng thời ngưỡng tổng, mọi nhóm bắt buộc và tập học phần đích danh.
- [ ] NT-01 thể hiện đúng tổng 120 đạt và G-DH-DL 9/12 thiếu 3, không hạ sai tổng hoặc tự bù nhóm.
- [ ] Ca NT-02 và NT-15 không bị chặn nhầm chỉ vì tổng khác đúng bằng 120.
- [ ] Cùng một khoản tín chỉ không đáp ứng hai nhóm trái chính sách; đổi phân bổ hợp lệ không làm tăng tổng.
- [ ] Đăng ký, danh sách chờ, phúc khảo hoặc công nhận chưa đủ hiệu lực không tự tăng tín chỉ tích lũy.
- [ ] Thiếu căn cứ về chương trình được phân loại chờ xử lý dữ liệu, tách khỏi thiếu điều kiện học thuật.
- [ ] Giao diện, file xuất, báo cáo và mọi đường phê duyệt dùng cùng kết luận và cùng ảnh đầu vào.
- [ ] Cùng ảnh đầu vào cho cùng kết quả; lần xét mới giữ lịch sử và liên kết căn cứ thay đổi.
- [ ] Bộ bằng chứng đủ truy tới kết quả học phần, phân bổ và người thực hiện; ẩn danh khi chia sẻ ngoài phạm vi được phép.

## 12. Kết luận

Ca “đủ tổng tín chỉ nhưng thiếu nhóm bắt buộc” chỉ được nghiệm thu tốt khi chứng minh được **đủ tổng là đúng, thiếu nhóm cũng đúng, và kết luận chưa đủ điều kiện là nhất quán**.

Cơ sở để kết luận không phải một con số đứng riêng, mà là chương trình áp dụng cho khóa, phiên bản chính sách, kết quả có hiệu lực, cách phân bổ tín chỉ và thời điểm chốt. Khi bổ sung hoặc công nhận phần thiếu, phải xét lại toàn bộ các yêu cầu liên quan thay vì chỉ tắt thông báo cũ.

## Tài liệu tham khảo

Các nguồn giúp tra khung đào tạo, cấu trúc chương trình và nguyên tắc công nhận; không xác lập các con số của Minh An thành quy định chung. Trước khi áp dụng thực tế, cần kiểm tra văn bản sửa đổi, thay thế, điều khoản chuyển tiếp và quy chế của cơ sở cho đúng khóa, chương trình và thời điểm xét. Không quy đổi trực tiếp đơn vị tín chỉ trong ví dụ sang ECTS.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Ban hành Quy chế đào tạo trình độ đại học.** Tra khung đào tạo và quy định liên quan đến công nhận kết quả, tốt nghiệp; đối chiếu phạm vi áp dụng và quy định của cơ sở trước khi xây ngưỡng kiểm thử. Tra văn bản tại [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **Bộ Giáo dục và Đào tạo, Thông tư 17/2021/TT-BGDĐT về chuẩn chương trình đào tạo; xây dựng, thẩm định và ban hành chương trình đào tạo các trình độ của giáo dục đại học.** Tra cấu trúc chương trình, chuẩn đầu ra và căn cứ ban hành chương trình để đối chiếu nhóm yêu cầu với đúng phiên bản của sinh viên. Tra văn bản tại [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=203478&pageid=27160).
3. **European Commission, ECTS Users’ Guide 2015.** Tra các phần thiết kế chương trình, tích lũy, chuyển đổi và công nhận tín chỉ để phân biệt tín chỉ đã có với việc đáp ứng yêu cầu của chương trình đích; đây là nguồn tham khảo nguyên tắc minh bạch, không thay quy chế đào tạo Việt Nam. Đọc từ [European Education Area](https://education.ec.europa.eu/document/ects-users-guide-2015).
