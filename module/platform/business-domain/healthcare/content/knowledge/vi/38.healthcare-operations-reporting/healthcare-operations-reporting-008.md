# Báo cáo phát sinh viện phí tách khỏi số tiền thực thu

> **Trọng tâm bài học:** So sánh hai sổ điểm trừu tượng mà không đánh đồng đại lượng hoặc làm mất phạm vi quan sát. **Nguyên tắc cốt lõi:** Cộng độc lập trong từng sổ, giữ hiện diện tách khỏi số điểm, rồi mới đặt các tổng cùng phạm vi cạnh nhau.

> **Giới hạn của bài:** H1 được giữ nguyên làm nhãn bài trong chương trình. Toàn bộ phần học dưới đây chỉ là bài tập so sánh **hai sổ điểm lớp học trừu tượng, độc lập**, ký hiệu A và B. Điểm không quy đổi thành tiền, không đại diện cho nghĩa vụ của bất kỳ bên nào. Mã, nhãn và số liệu đều tự đặt; không có dữ liệu người bệnh, nội dung lâm sàng hay hướng dẫn vận hành thực tế. Không dùng mô hình này để lập hoặc kiểm tra báo cáo tài chính, kế toán hay nghiệp vụ y tế.

## Mục tiêu học tập

- Giải thích vì sao tổng A và tổng B phải được trình bày riêng, ngay cả khi chúng có cùng giá trị.
- Xác định đúng hạt dữ liệu: một dòng, một mã đối tượng hay một nhóm nhãn.
- Tính tổng của từng sổ và nhận diện phần giao, phần chỉ có A, phần chỉ có B.
- Phân biệt điểm bằng 0 đã được ghi nhận với trường hợp không có dòng tương ứng.
- Chỉ ra hai cách tạo kết luận sai: ghép dòng làm nhân bản điểm và nhìn tổng mà bỏ qua sự khác nhau giữa các mã.

## 1. Điều cần hiểu qua mô hình lớp học

Hai số được đặt cạnh nhau không tự nhiên trở thành hai cách diễn đạt của cùng một đại lượng. Trong mô hình này, sổ A ghi điểm A và sổ B ghi điểm B theo hai định nghĩa độc lập. Cả hai cùng dùng thang điểm nguyên trừu tượng để thực hiện phép so sánh trong lớp, nhưng không có quy tắc buộc một dòng của A phải sinh ra một dòng của B.

Đây là bài tập về ý nghĩa của đại lượng và phép tổng hợp trên tập hữu hạn, không phải bài tập tìm nguyên nhân thực tế đằng sau chênh lệch.

## 2. Hai sổ độc lập nghĩa là gì?

### 2.1. Định nghĩa từng sổ trước khi so sánh

| Thuộc tính | Sổ A | Sổ B |
|---|---|---|
| Giá trị được ghi | Điểm A | Điểm B |
| Định danh dòng | Tiền tố `A` | Tiền tố `B` |
| Mã đối tượng | Token không mang ý nghĩa bên ngoài bài | Token cùng từ điển lớp học |
| Nhãn nhóm | `N1` hoặc `N2` | `N1` hoặc `N2` |
| Một dòng đại diện cho | Một mục điểm A trong tập mẫu | Một mục điểm B trong tập mẫu |
| Ràng buộc với sổ còn lại | Không buộc có dòng đối ứng | Không buộc có dòng đối ứng |

`N1`, `N2` chỉ là nhãn phân nhóm không có thứ tự thời gian. `K8P`, `K2M` và các token khác không phải mã định danh của người, hồ sơ, lịch hẹn, lượt khám, chỉ định hoặc kết quả. Không suy ra bất cứ thuộc tính nào từ hình thức của token.

Hai tập dùng chung từ điển token để có thể quan sát cùng một mã xuất hiện ở đâu. Điều này **không** tạo quan hệ một-một giữa các dòng. Chẳng hạn, hai dòng A và hai dòng B cùng mang token `K8P` vẫn là bốn dòng độc lập; chúng không tạo ra bốn cặp có ý nghĩa.

### 2.2. Ba câu hỏi khác nhau

1. **Trong mỗi sổ có bao nhiêu điểm?** Đây là hai phép cộng độc lập.
2. **Những token nào xuất hiện trong cả hai sổ?** Đây là câu hỏi về tập hợp.
3. **Với token có trong cả hai, tổng A và tổng B khác nhau thế nào?** Đây là phép so sánh trên phần giao.

Không dùng câu trả lời cho câu hỏi thứ nhất để thay thế hai câu còn lại. Đặc biệt, “hai tổng bằng nhau” không đồng nghĩa với “mọi token đều có mặt ở cả hai bên” hay “mọi cặp tổng theo token đều bằng nhau”.

### 2.3. Sơ đồ quan sát hai sổ độc lập

Sơ đồ mô tả phép tổng hợp của bài toán lớp học, không mô tả quan hệ chuyển đổi từ sổ này sang sổ kia. Hai nhánh đầu giữ nguyên ý nghĩa riêng của A và B; chúng chỉ gặp nhau ở bước đặt kết quả cạnh nhau.

```mermaid
flowchart TD
    RA["Các dòng điểm A"] --> TA["Tổng A riêng theo token"]
    RB["Các dòng điểm B"] --> TB["Tổng B riêng theo token"]
    TA --> U["Lập phần hợp token"]
    TB --> U
    U --> P["Giữ cờ hiện diện và ký hiệu vắng mặt"]
    P --> S["Chỉ tên phạm vi: toàn bộ hoặc phần giao"]
    S --> C["So sánh hai tổng trong cùng phạm vi"]
    C --> O["Phiếu quan sát có giới hạn diễn giải"]
```

Nếu cần quan sát theo nhãn, từng sổ vẫn được cộng riêng theo nhãn trước khi đặt hai kết quả cạnh nhau. Không đi đường tắt bằng cách tạo mọi cặp dòng chung token.

## 3. Bộ dữ liệu giả lập duy nhất của ví dụ chính

Trừ bộ mẫu phụ độc lập được ghi rõ ở mục 7.3, các phép tính ở các mục 3 đến 8 dùng đúng bộ mẫu dưới đây. Bộ mẫu đã đóng: không có dòng ẩn hoặc dữ liệu được ngầm bổ sung. Tập token được xét là:

```text
U = {K8P, K2M, K7R, K4V, K9Q}
N = {N1, N2}
```

Các dòng trong mỗi sổ có mã dòng khác nhau. Mỗi dòng chứa một token, một nhãn và một số điểm nguyên không âm. Không cộng sổ A vào sổ B để tạo ra một “tổng chung” có ý nghĩa mới.

### 3.1. Sổ A

| Mã dòng | Token | Nhãn | Điểm A |
|---|---|---|---:|
| A01 | K8P | N1 | 80 |
| A02 | K8P | N2 | 20 |
| A03 | K2M | N1 | 60 |
| A04 | K7R | N2 | 40 |
| A05 | K4V | N1 | 0 |

Tổng A: `80 + 20 + 60 + 40 + 0 = 200` điểm A.

### 3.2. Sổ B

| Mã dòng | Token | Nhãn | Điểm B |
|---|---|---|---:|
| B01 | K8P | N1 | 30 |
| B02 | K8P | N2 | 50 |
| B03 | K2M | N2 | 60 |
| B04 | K4V | N1 | 25 |
| B05 | K9Q | N2 | 15 |

Tổng B: `30 + 50 + 60 + 25 + 15 = 180` điểm B.

### 3.3. Điều gì đã biết và chưa biết?

Ta biết chính xác các dòng được ghi trong bộ mẫu. Ta không có dữ kiện nào về nguyên nhân một token chỉ xuất hiện ở một sổ; cũng không có quy tắc nói rằng sự vắng mặt ấy là lỗi.

Vì vậy, câu “`K7R` chỉ có trong A” là kết luận hợp lệ. Câu “`K7R` phải được thêm vào B” không được dữ liệu hỗ trợ. Tương tự, 20 là chênh lệch giữa hai tổng của bộ mẫu, không phải một mục điểm bị thiếu đã được xác định.

## 4. Chọn đúng mức quan sát

### 4.1. Mức dòng

Sổ A có 5 dòng; sổ B cũng có 5 dòng. Đếm dòng trả lời câu hỏi về số mục điểm, không trả lời số token phân biệt.

Trong A có 4 token phân biệt; trong B cũng có 4. Token `K8P` xuất hiện hai lần ở mỗi sổ. Bởi vậy:

```text
Số dòng A = 5         Số token A = 4
Số dòng B = 5         Số token B = 4
```

Những con số bằng nhau ở hai cột không chứng minh thành phần của chúng giống nhau.

### 4.2. Mức token

Tổng điểm theo token được tính trong từng sổ riêng. Chỉ sau khi có mỗi bên một tổng cho một token mới đặt chúng cạnh nhau.

| Token | Có trong A? | Tổng điểm A | Có trong B? | Tổng điểm B | Quan sát |
|---|---|---:|---|---:|---|
| K8P | Có | 100 | Có | 80 | Có ở cả hai |
| K2M | Có | 60 | Có | 60 | Có ở cả hai |
| K7R | Có | 40 | Không | — | Chỉ có A |
| K4V | Có | 0 | Có | 25 | Có ở cả hai; A có dòng 0 rõ ràng |
| K9Q | Không | — | Có | 15 | Chỉ có B |

Ký hiệu `—` nghĩa là không có dòng của token ở sổ đó, không phải điểm 0 được ghi nhận. Cột “Có trong” giữ lại thông tin hiện diện mà một cột số đơn lẻ không thể hiện đầy đủ.

Tổng cột A vẫn là 200; tổng cột B vẫn là 180. Việc chuyển từ mức dòng sang mức token không làm sinh thêm điểm hoặc mất điểm của tập mẫu.

### 4.3. Mức nhãn

| Nhãn | Tổng điểm A | Tổng điểm B | Hiệu số A − B |
|---|---:|---:|---:|
| N1 | 140 | 55 | 85 |
| N2 | 60 | 125 | -65 |
| Toàn bộ mẫu | 200 | 180 | 20 |

Hai nhãn tạo thành một phân hoạch: mỗi dòng chỉ thuộc đúng một nhãn. Do đó tổng theo nhãn khớp tổng của từng sổ. Ở đây `85 + (-65) = 20`.

Không diễn giải hai nhãn như hai thời điểm. Cũng không dùng kết quả ở mức nhãn để nói rằng một dòng A cụ thể có quan hệ với một dòng B cụ thể.

## 5. Phần giao và phần chỉ xuất hiện ở một bên

Đặt:

```text
UA = {K8P, K2M, K7R, K4V}
UB = {K8P, K2M, K4V, K9Q}

Phần giao I = UA ∩ UB = {K8P, K2M, K4V}
Chỉ A       = UA \ UB = {K7R}
Chỉ B       = UB \ UA = {K9Q}
Phần hợp U  = UA ∪ UB = {K8P, K2M, K7R, K4V, K9Q}
```

Có 3 token trong phần giao trên 5 token của phần hợp. Nếu bài tập đặt tên cho tỷ lệ này là “tỷ lệ hiện diện chung”, giá trị là `3/5 = 60%`. Đây là tỷ lệ đếm token, không phải tỷ lệ điểm giống nhau và không phải bằng chứng chất lượng của một hệ thống thực tế.

### 5.1. So sánh trên phần giao

| Token trong phần giao | Điểm A | Điểm B | A − B |
|---|---:|---:|---:|
| K8P | 100 | 80 | 20 |
| K2M | 60 | 60 | 0 |
| K4V | 0 | 25 | -25 |
| Tổng phần giao | 160 | 165 | -5 |

Nếu chỉ nhìn phần giao, B lớn hơn A 5 điểm trên thang trừu tượng đã quy ước. Nếu nhìn toàn bộ mẫu, A lớn hơn B 20 điểm. Cả hai phát biểu đều đúng vì chúng dùng hai tập token khác nhau.

### 5.2. Đẳng thức phân rã của bộ mẫu

Các tập “phần giao”, “chỉ A”, “chỉ B” không chồng lấn nhau theo token. Vì thế:

```text
Tổng A = A trên phần giao + A trên phần chỉ A
       = 160 + 40 = 200

Tổng B = B trên phần giao + B trên phần chỉ B
       = 165 + 15 = 180

Tổng A − Tổng B = (160 − 165) + 40 − 15
               = -5 + 40 − 15
               = 20
```

Phép phân rã không biến dấu `—` trong bảng token thành một quan sát điểm 0. Nó chỉ tách phép cộng thành các tập con. Có thể quy ước tổng của tập dòng rỗng là 0 để viết công thức; quy ước toán học đó không tạo ra một dòng dữ liệu chưa từng tồn tại.

### 5.3. Vì sao dấu của hiệu số không phải một kết luận đầy đủ?

Hiệu dương chỉ có nghĩa tổng A lớn hơn tổng B trong phạm vi đã nêu. Hiệu âm chỉ có nghĩa ngược lại. Không có thứ tự “tốt hơn” giữa hai sổ trong mô hình; không có ngưỡng chuẩn, nghĩa vụ hay quy tắc buộc chúng phải khớp.

Một câu kết luận đủ chính xác là:

> Trong toàn bộ tập mẫu U, A có 200 điểm và B có 180 điểm; hiệu số là 20. Có ba token hiện diện chung, một token chỉ ở A và một token chỉ ở B. Riêng phần giao, A có 160 điểm và B có 165 điểm.

Câu này giữ cả phạm vi, hai tổng và thông tin hiện diện. Nó không gán nguyên nhân mà bộ mẫu không cung cấp.

## 6. Hai lỗi toán học dễ bị che bởi một bảng đẹp

### 6.1. Ghép các dòng chung token làm nhân bản điểm

Riêng `K8P`, A có hai dòng với 80 và 20; B có hai dòng với 30 và 50. Nếu ghép tất cả dòng có cùng token, ta được bảng tổ hợp:

| Dòng A | Điểm A | Dòng B | Điểm B |
|---|---:|---|---:|
| A01 | 80 | B01 | 30 |
| A01 | 80 | B02 | 50 |
| A02 | 20 | B01 | 30 |
| A02 | 20 | B02 | 50 |

Cộng cột của bảng tổ hợp cho A bằng 200 và B bằng 160. Nhưng tổng đúng của `K8P` trong dữ liệu gốc là A = 100, B = 80. Mỗi dòng đã được lặp hai lần; bảng tổ hợp không còn cùng hạt dữ liệu với hai sổ ban đầu.

Quan sát ở mức token chỉ cần hai giá trị đã tổng hợp riêng là 100 và 80. Không có căn cứ để coi bốn tổ hợp nói trên là bốn cặp điểm thực sự. Việc các số sau ghép trông cân đối không làm phép cộng trở nên hợp lệ.

### 6.2. Loại token vắng một bên làm thay đổi câu hỏi

Nếu bảng chỉ giữ token hiện diện ở cả hai bên, kết quả là A = 160, B = 165. Đây là tổng **phần giao**, không phải tổng toàn bộ mẫu.

Gắn nhãn “toàn bộ” lên các tổng ấy là sai phạm vi. Giữ nguyên tên tập quan sát giúp thấy ngay vì sao hiệu số -5 không mâu thuẫn với hiệu số 20 ở toàn bộ mẫu.

## 7. Những phân biệt không được làm mất

### 7.1. Bằng 0 khác không có dòng

- `K4V` có một dòng A05 ghi 0 điểm A. Token này hiện diện trong A.
- `K9Q` không có dòng nào trong A. Không có giá trị điểm A được ghi cho token này.

Hai trường hợp có thể đóng góp cùng một lượng 0 vào một phép tổng nhất định, nhưng thông tin về hiện diện khác nhau. Nếu chỉ hiển thị số 0 cho cả hai mà không có cột hiện diện, người đọc không còn phân biệt được chúng.

### 7.2. Token giống nhau khác dòng giống nhau

`K8P` là mã nhóm các mục điểm; A01 và B01 là mã hai dòng ở hai tập độc lập. Việc cùng mang `K8P` không nói rằng A01 là phiên bản của B01, hoặc hai giá trị phải bằng nhau.

Bài tập không định nghĩa quan hệ phiên bản, thứ tự phát sinh hay cơ chế chuyển đổi giữa hai sổ. Không thêm các quan hệ đó bằng suy đoán.

### 7.3. Tổng bằng nhau khác cấu trúc bằng nhau

Xét **một bộ mẫu phụ hoàn toàn độc lập**, không cộng vào ví dụ chính:

| Token | Điểm A | Điểm B | A − B |
|---|---:|---:|---:|
| X3T | 30 | 60 | -30 |
| X6V | 70 | 40 | 30 |
| Tổng | 100 | 100 | 0 |

Hai tổng bằng nhau, nhưng không token nào có hai tổng riêng bằng nhau. Hai chênh lệch trái dấu triệt tiêu trong phép cộng. Vì vậy, hiệu số tổng bằng 0 chỉ là một tính chất của tổng, không chứng minh cấu trúc từng token trùng khớp.

### 7.4. Một sổ có thể mô tả mà không cần sổ còn lại

Có thể phát biểu “A có 5 dòng, 4 token và 200 điểm” mà không cần đọc B. Đây chính là tính độc lập của mô tả từng sổ. Bảng so sánh bổ sung góc nhìn giữa hai tập; nó không thay định nghĩa gốc của A hoặc B.

## 8. Sản phẩm mẫu: Phiếu quan sát hai sổ điểm

### 8.1. Bối cảnh, đầu vào và hợp đồng mô tả

Trong lớp học, người học nhận đúng hai bảng A01–A05 và B01–B05 ở mục 3 và cần viết một phiếu quan sát có thể chấm lại bằng tay. Đầu ra phải trả lời riêng số dòng, số token và tổng của từng sổ; sau đó mô tả phần giao và hai phần chỉ xuất hiện ở một bên. Không có yêu cầu làm cho hai sổ bằng nhau hoặc tìm nguyên nhân bên ngoài mẫu.

Một bảng không chỉ có ô số. Để người khác tái tính được đúng kết quả của bài tập, bảng cần nêu rõ:

| Thành phần | Quy ước của ví dụ chính |
|---|---|
| Tập mẫu | Các dòng A01–A05 và B01–B05 được in trong bài |
| Tập token | U gồm đúng 5 token đã nêu |
| Đơn vị | Điểm trừu tượng, chỉ dùng trong mô hình lớp học |
| Thang so sánh | Cùng thang số nguyên cho phép tính của bài; ý nghĩa A và B vẫn tách biệt |
| Mức tổng hợp | Dòng, token hoặc nhãn; tên bảng phải nói rõ mức đang dùng |
| Quy tắc hiện diện | Có ít nhất một dòng, kể cả dòng mang giá trị 0 |
| Ký hiệu vắng mặt | `—`, kèm cột hiện diện; không tự thêm dòng |
| Quy tắc tổng | Cộng trong từng sổ; không có “tổng A+B” mang ý nghĩa mới |
| Hiệu số | A trừ B trong cùng phạm vi được chỉ tên |
| Giới hạn diễn giải | Không suy nguyên nhân, không xem khác biệt là lỗi mặc định |

Các tính chất kiểm chứng được ngay từ bộ mẫu:

- Tổng điểm A ở mức dòng bằng tổng A ở mức token, đều là 200.
- Tổng điểm B ở mức dòng bằng tổng B ở mức token, đều là 180.
- Tổng của hai nhãn khớp tổng riêng từng sổ vì các nhãn không chồng lấn.
- Tổng phần giao cộng phần chỉ thuộc một bên khôi phục tổng của chính bên đó.
- `K4V` được tính vào số token A mặc dù điểm A của nó bằng 0.
- Bảng tổ hợp ở mục 6 không có tính bảo toàn tổng của dữ liệu gốc.

Đây là các thuộc tính của dữ liệu giả lập đã định nghĩa, không phải tiêu chuẩn cho một báo cáo thực tế.

### 8.2. Phiếu đầu ra hoàn chỉnh của ví dụ chính

**Phạm vi:** hai bảng đóng ở mục 3; **đơn vị:** điểm A và điểm B trừu tượng; **mức quan sát:** tổng riêng từng sổ và tổng theo các tập token. Bảng token chi tiết là bảng ở mục 4.2, trong đó mọi ô vắng mặt vẫn dùng `—` kèm cờ hiện diện.

| Nội dung cần quan sát | Kết quả A | Kết quả B | Diễn giải được phép trong bài |
|---|---:|---:|---|
| Số dòng của toàn bộ mẫu | 5 | 5 | Đếm mục điểm, không phải đếm token |
| Số token phân biệt của từng sổ | 4 | 4 | Hai số đếm bằng nhau, thành phần chưa chắc giống nhau |
| Tổng toàn bộ mẫu U | 200 | 180 | Hiệu A − B trong phạm vi U là 20 |
| Tổng trên phần giao I | 160 | 165 | Hiệu A − B trong phạm vi I là -5 |
| Tổng ở phần chỉ thuộc một sổ | 40 ở `K7R` | 15 ở `K9Q` | Không phải hai dòng đối ứng |

**Tập token của phiếu:** phần giao = `{K8P, K2M, K4V}`; chỉ A = `{K7R}`; chỉ B = `{K9Q}`; phần hợp có 5 token. Tỷ lệ hiện diện chung do bài đặt tên là `3/5 = 60%`, không phải tỷ lệ bằng nhau của điểm.

**Kết luận cuối phiếu:** A và B lần lượt có 200 và 180 điểm trên toàn bộ mẫu; riêng phần giao, chúng lần lượt có 160 và 165 điểm. Phân rã hiệu số là `-5 + 40 − 15 = 20`. Phiếu chỉ mô tả các dòng đã cho, không suy ra cần thêm, xóa hay đổi dòng nào.

### 8.3. Các lựa chọn thiết kế và lý do

1. **Hai tổng độc lập:** đặt A và B ở hai cột có tên đơn vị riêng vì cùng thang số không làm chúng trở thành cùng một đại lượng. Không thêm dòng tổng A+B.
2. **Tổng hợp trước khi đặt cạnh nhau:** mỗi token có nhiều nhất một tổng của mỗi sổ trong bảng token. Cách này tránh biến hai dòng A và hai dòng B của `K8P` thành bốn cặp để cộng lặp.
3. **Hiện diện là một thuộc tính riêng:** giữ cả cờ hiện diện và giá trị để `K4V` có dòng A bằng 0 không bị đánh đồng với `K9Q` không có dòng A.
4. **Phạm vi đi cùng hiệu số:** ghi U hoặc I ngay ở dòng kết quả, vì 20 và -5 đều đúng nhưng trả lời hai câu hỏi khác nhau. Không chọn một số rồi giấu tên tập quan sát.

### 8.4. Nhánh ngoại lệ và điều kiện chấm phiếu

Nếu bản nháp phiếu ghi `K4V: A = 0` và `K9Q: A = 0` rồi bỏ cờ hiện diện, tổng A có thể vẫn đúng nhưng phiếu không còn đủ nghĩa. Cách sửa của bài là khôi phục `K4V: Có, 0` và `K9Q: Không, —` từ đúng các dòng đã in, không tự tạo dòng A cho `K9Q`. Tương tự, token chỉ có một bên được giữ như một quan sát, không mặc định coi là sai.

| Điều kiện ban đầu (Given) | Khi quan sát (When) | Kết quả để chấm (Then) |
|---|---|---|
| Có đủ hai bảng đóng ở mục 3 | Cộng riêng từng sổ | A = 200, B = 180; không dùng tổng A+B |
| `K8P` có hai dòng mỗi bên | Lập bảng theo token | Chỉ có một tổng A = 100 và một tổng B = 80 cho token này |
| `K4V` có dòng A05 bằng 0 | Đếm token hiện diện của A | Vẫn đếm `K4V`; A có 4 token |
| `K9Q` không có dòng A | Ghi bảng token | Ghi Không và `—`, không ghi là có quan sát 0 |
| Phạm vi chỉ là I | Viết hiệu số | Ghi -5 và tên phần giao, không ghi là toàn bộ mẫu |
| Phiếu giữ cả I, chỉ A và chỉ B | Kiểm tra phân rã | `160 + 40 = 200`, `165 + 15 = 180` và `-5 + 40 − 15 = 20` |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Cộng bảng tổ hợp các dòng chung token | Một dòng xuất hiện nhiều lần nên tổng không còn thuộc tập dòng gốc; `K8P` bị thành A = 200, B = 160 | Cộng riêng theo token trước: `K8P` có A = 100, B = 80; xem mục 6.1 |
| Ghi A = 160, B = 165 dưới nhãn toàn bộ mẫu | Đã bỏ token chỉ có một bên; thay đổi tập quan sát mà không đổi tên | Đổi nhãn thành phần giao I; nếu cần U, dùng A = 200 và B = 180 |
| Thay mọi `—` bằng 0 rồi bỏ cờ hiện diện | Giữ được phép cộng nhưng mất phân biệt có dòng 0 và không có dòng | Giữ `K4V: Có, 0`; `K9Q` ở A: `Không, —` |
| Kết luận từng token giống nhau vì hai tổng bằng nhau | Các chênh lệch trái dấu có thể triệt tiêu như bộ mẫu phụ mục 7.3 | Kiểm tra tổng theo từng token và tập hiện diện; chỉ kết luận tổng bằng nhau trong phạm vi đã nêu |
| Đọc N1 rồi N2 như thứ tự trước và sau | Gán thêm ý nghĩa mà nhãn không chứa; biến một phân nhóm thành diễn biến | Ghi rõ N1, N2 là hai nhóm không có thứ tự; chỉ cộng các dòng thuộc từng nhãn |
| Cộng A+B để ghi một tổng điểm mới có ý nghĩa chung | Nhầm cùng thang số với cùng định nghĩa đại lượng; làm mất ý nghĩa riêng của hai sổ | Trình bày hai tổng cạnh nhau; chỉ dùng A − B trong phạm vi bài đã quy ước, không suy ra đại lượng mới |

## Bài thực hành

Bốn bài dưới đây giải độc lập; không cần dùng đáp án bài trước và không cộng dữ liệu giữa các bài. Bài 1–2 luyện đọc phạm vi và trường hợp biên; bài 3–4 yêu cầu tổng hợp và thiết kế phiếu.

### Bài 1: Đọc đúng phạm vi

Đầu vào là ví dụ chính: tổng toàn bộ A = 200, B = 180; phần giao `{K8P, K2M, K4V}` có A = 160, B = 165. Hai sổ không có quy tắc buộc bằng nhau. Một bạn viết: “B có 165 điểm, lớn hơn A 5 điểm”. Đầu ra là ba câu trả lời có nêu phạm vi:

1. Câu này đúng trên tập token nào?
2. Nếu người đọc hiểu là toàn bộ mẫu, hai tổng đúng phải là bao nhiêu?
3. Có thể từ hai tổng suy ra token nào phải thay đổi không? Vì sao?

### Bài 2: Zero và vắng mặt

Đầu vào: `K4V` có dòng A05 ghi 0, còn `K9Q` không có dòng A. Một bảng thay tất cả dấu `—` ở mục 4.2 bằng 0 rồi xóa hai cột hiện diện. Viết ba câu trả lời và một dòng biểu diễn đúng cho mỗi token ở sổ A:

1. Thông tin khác nhau nào giữa `K4V` và `K9Q` ở sổ A đã bị mất?
2. Phép cộng tổng A có nhất thiết thay đổi không?
3. Nếu tổng không đổi, vì sao bảng vẫn kém chính xác về ý nghĩa?

### Bài 3: Tổng hợp bộ mẫu độc lập

Không cộng bộ mẫu này vào bất kỳ bảng nào ở trên. Tập token là `{Z2L, Z5N, Z8Q}`. Sổ A gồm `(Z2L, 12)`, `(Z5N, 8)`. Sổ B gồm `(Z2L, 5)`, `(Z8Q, 15)`. Mỗi cặp trong ngoặc là một dòng riêng.

1. Tính hai tổng toàn bộ mẫu và hiệu số A − B.
2. Xác định phần giao, phần chỉ A, phần chỉ B.
3. Tính hai tổng trên phần giao và phân rã hiệu số toàn bộ mẫu.
4. Viết một câu kết luận không đánh đồng “tổng bằng nhau” với “thành phần giống nhau”.

### Bài 4: Nhận ra nhân bản và thiết kế phiếu

Trong một bộ mẫu độc lập khác, một token có ba dòng A lần lượt là 2, 3, 5 điểm và hai dòng B là 4, 6 điểm. Một bảng tổ hợp ghép mọi dòng A với mọi dòng B của token đó.

1. Có bao nhiêu dòng trong bảng tổ hợp?
2. Tổng mỗi sổ trước tổ hợp là bao nhiêu?
3. Cộng các cột sau tổ hợp cho kết quả nào? Vì sao không thể dùng chúng thay tổng gốc?
4. Viết phiếu quan sát ngắn cho bộ mẫu này, gồm số dòng mỗi sổ, số token chung, hai tổng gốc và giới hạn kết luận; kèm hai điều kiện chấm dạng Given–When–Then để phát hiện đếm lặp.

## Đáp án gợi ý bài thực hành

<details>
<summary>Đáp án và giải thích bài tập</summary>

**Bài 1.** Câu đã nêu chỉ đúng cho phần giao `{K8P, K2M, K4V}`: A = 160, B = 165. Toàn bộ mẫu có A = 200, B = 180. Không suy ra token nào phải thay đổi; mô hình không đặt quy tắc hai sổ phải bằng nhau và số tổng không xác định một nguyên nhân duy nhất.

**Bài 2.** `K4V` có dòng A05 ghi 0; `K9Q` không có dòng A. Thay `—` bằng 0 không nhất thiết làm đổi phép cộng tổng, nhưng làm mất khả năng phân biệt “có quan sát bằng 0” với “không có quan sát”. Giữ đúng tổng không đủ để giữ đúng ý nghĩa của từng ô. Hai dòng biểu diễn đúng cho sổ A là `K4V: Có, 0` và `K9Q: Không, —`.

**Bài 3.** A = 12 + 8 = 20; B = 5 + 15 = 20; hiệu số = 0. Phần giao là `{Z2L}`, chỉ A là `{Z5N}`, chỉ B là `{Z8Q}`. Trên phần giao, A = 12 và B = 5, hiệu số = 7. Phân rã: `7 + 8 − 15 = 0`. Một kết luận đúng: “Hai tổng cùng bằng 20 trong bộ mẫu này; chỉ một trong ba token hiện diện ở cả hai sổ và tổng của token chung không bằng nhau.”

**Bài 4.** Có `3 × 2 = 6` dòng tổ hợp. Tổng gốc A = 10, B = 10. Trong bảng tổ hợp, mỗi dòng A lặp hai lần nên cột A cộng thành 20; mỗi dòng B lặp ba lần nên cột B cộng thành 30. Hai cột không còn đại diện cho phép cộng trên các dòng gốc. Sự khác nhau 20 so với 30 do cách tổ hợp tạo ra, không tồn tại trong hai tổng ban đầu. Phiếu đúng ghi: A có 3 dòng, B có 2 dòng; mỗi sổ chỉ có 1 token và đó là token chung; tổng gốc A = 10, B = 10, hiệu số = 0. Hai tổng bằng nhau trong bộ mẫu này không tạo quan hệ một-một giữa các dòng. Hai điều kiện chấm: (1) Given ba dòng A và hai dòng B, When đếm các cặp tổ hợp, Then có 6 cặp nhưng vẫn chỉ có 3 dòng A gốc và 2 dòng B gốc; (2) Given phiếu dùng tổng trên dòng gốc, When chấm tổng riêng, Then cả hai phải là 10, còn 20 và 30 không được gắn nhãn tổng gốc.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “cùng số dòng” không chứng minh hai sổ có cùng token?
2. Trường hợp nào điểm 0 vẫn làm tăng số token hiện diện?
3. Vì sao tổng phần giao có thể cho hiệu số trái dấu với tổng toàn bộ mẫu?
4. Phép ghép nào ở mục 6 làm các dòng bị đếm lặp?
5. Vì sao hiệu số tổng bằng 0 không chứng minh mọi token khớp nhau?

<details>
<summary>Gợi ý trả lời ngắn</summary>

1. Số lượng có thể bằng nhau dù thành phần khác nhau; ví dụ A có `K7R`, B có `K9Q`.
2. Khi tồn tại một dòng hợp lệ mang token đó và ghi giá trị 0, như A05 của `K4V`; sự hiện diện được xác định bằng dòng có tồn tại, không bằng điểm có dương hay không.
3. Phần chỉ A và phần chỉ B đóng góp vào toàn bộ mẫu nhưng không có trong phần giao. Ở ví dụ chính, hiệu số -5 trên phần giao cộng 40 rồi trừ 15 thành 20, nên đổi dấu không phải mâu thuẫn.
4. Ghép mọi cặp dòng có chung token khi cả hai sổ đều có nhiều dòng cho token đó. Mỗi dòng A lặp theo số dòng B và ngược lại, nên tổng sau ghép không còn là tổng trên dòng gốc.
5. Các chênh lệch theo token có thể trái dấu và triệt tiêu nhau khi cộng.

</details>

## Checklist trước khi xuất bản

- [ ] Phiếu ghi rõ phạm vi là bộ mẫu đóng ở mục 3 hoặc bộ mẫu độc lập được gọi tên, không trộn các bộ mẫu.
- [ ] Điểm A và điểm B có tên riêng; không thêm một tổng A+B mang ý nghĩa chung.
- [ ] Mức quan sát của mỗi bảng được ghi rõ là dòng, token hay nhãn.
- [ ] Ví dụ chính giữ đúng 5 dòng mỗi sổ và 4 token phân biệt ở mỗi sổ.
- [ ] Tổng từng sổ ở mức dòng và mức token khớp nhau: A = 200, B = 180.
- [ ] `K4V` ở A ghi Có và 0; `K9Q` ở A ghi Không và `—`.
- [ ] Bảng phần giao giữ đúng 3 token và hai tổng A = 160, B = 165.
- [ ] Phiếu nêu cả token chỉ A và token chỉ B; phân rã kiểm lại được `-5 + 40 − 15 = 20`.
- [ ] Mỗi dòng gốc chỉ được tính một lần trong tổng của chính sổ; bảng tổ hợp ở mục 6 không được dùng thay tổng gốc.
- [ ] N1 và N2 chỉ là nhãn; kết luận không gán nguyên nhân hoặc ý nghĩa thực tế cho token và chênh lệch.

## Tổng kết

**Ý chính cần giữ:** mô tả từng sổ trước, so sánh trong một phạm vi được chỉ tên, giữ thông tin hiện diện riêng với giá trị số. Mọi kết luận trong bài chỉ áp dụng cho hai sổ điểm trừu tượng của lớp học; không chuyển chúng thành diễn giải hay hướng dẫn cho dữ liệu thực tế.

## Tài liệu tham khảo

Các nguồn chính thống dưới đây chỉ dùng để tra cứu nền tảng toán học cho hai sổ điểm trừu tượng, không biến nhãn H1 thành một hướng dẫn ứng dụng thực tế.

1. [OpenStax, Contemporary Mathematics, mục 1.4: Set Operations with Two Sets](https://openstax.org/books/contemporary-mathematics/pages/1-4-set-operations-with-two-sets). Tra cứu phần giao, phần hợp và đếm phần tử không lặp để phân biệt số token với số dòng.
2. [MIT OpenCourseWare, Mathematics for Computer Science, Lecture 05: Sums](https://ocw.mit.edu/courses/6-1200j-mathematics-for-computer-science-spring-2024/mit6_1200j_s24_lec05.pdf). Tra cứu ghi chú về tổng rỗng ở cuối mục 1.3 và tổng lồng ở mục 1.4; quy ước tổng rỗng bằng 0 không tạo thêm một dòng quan sát.
3. [MIT OpenCourseWare, Mathematics for Computer Science, Lecture 16: Counting](https://ocw.mit.edu/courses/6-1200j-mathematics-for-computer-science-spring-2024/mit6_1200j_s24_lec16.pdf). Tra cứu quy tắc tích và quy tắc cộng ở mục 1 để kiểm số cặp tổ hợp và các tập con không chồng lấn.
