# Thiết kế vòng lặp hành động, phản hồi và phần thưởng

> **Trọng tâm bài học:** vòng lặp cốt lõi không phải là chuỗi hiệu ứng lặp lại: người chơi cần nhận ra mình có thể làm gì, hành động đã gây ra điều gì và vì sao đáng thực hiện bước tiếp theo. **Nguyên tắc cốt lõi:** để phản hồi diễn đạt đúng kết quả của luật, còn phần thưởng xác nhận hoặc mở rộng tiến triển có ý nghĩa, không thay thế cho một hành động vốn chưa hấp dẫn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả một vòng chơi bằng hành động, điều kiện, thay đổi trạng thái, phản hồi và lý do tiếp tục.
- Phân biệt vòng lặp trải nghiệm với vòng cập nhật kỹ thuật và tiến trình dài hạn.
- Thiết kế phản hồi thành công, thất bại và đang chờ mà không làm sai trạng thái có thẩm quyền.
- Chọn phần thưởng phù hợp với hành vi mong muốn và phát hiện hành vi được thưởng ngoài ý định.
- Xây một nguyên mẫu nhỏ để kiểm chứng liên hệ giữa hành động, thông tin nhận được và tiến triển.

## 1. Vòng lặp được nhìn từ phía người chơi

Một mô tả như “đi, nhặt, nhận điểm, đi tiếp” mới liệt kê hoạt động. Nó chưa cho biết điều gì khiến người chơi chọn hướng đi, họ biết đã nhặt thành công bằng cách nào, hay nhận điểm có làm thay đổi quyết định sau đó không.

Để mô tả vòng chơi đủ rõ cho cả thiết kế và lập trình, hãy trả lời năm câu hỏi:

| Câu hỏi | Điều cần đặc tả | Ví dụ trong nguyên mẫu giao đèn |
| --- | --- | --- |
| Tôi đang muốn đạt điều gì? | Mục tiêu gần có thể nhận biết | Mang đủ hai đèn về trạm |
| Tôi có thể tác động thế nào? | Hành động và điều kiện được phép | Đi trái/phải, lấy đèn khi đứng đúng ô và tay trống |
| Hệ thống thật sự thay đổi gì? | Dữ liệu được luật chấp nhận | Đèn rời bản đồ và nằm trong tay người chơi |
| Tôi biết kết quả bằng cách nào? | Thông tin, tín hiệu và thời điểm phản hồi | Biểu tượng cầm đèn xuất hiện, dòng trạng thái nói rõ |
| Vì sao có bước tiếp theo? | Tiến triển, cơ hội hoặc câu hỏi mới | Giao đèn xong còn một đèn xa hơn để tìm |

Vòng chơi hình thành qua nhiều lần người chơi **quan sát → chọn → hành động → đọc hệ quả → điều chỉnh**. Phần thưởng là một loại hệ quả được thiết kế để ghi nhận tiến triển hoặc cung cấp giá trị. Không phải mọi lần bấm nút đều cần một phần thưởng riêng.

Ví dụ, đổi hướng camera có thể được phản hồi ngay bằng hình ảnh chuyển động nhưng không cần cộng điểm. Một lần đi vào ô cấm cần lời giải thích ngắn, không cần thưởng an ủi làm sai kinh tế game. Một lần hoàn tất giao hàng có thể thay đổi tiến độ và mở lựa chọn mới, đồng thời có hiệu ứng ăn mừng vừa đủ.

### 1.1. Hành động không đồng nghĩa với thao tác

Nhấn phím là đầu vào vật lý. “Lấy đèn” là ý định trong ngữ cảnh trò chơi. Ý định chỉ trở thành hành động thành công khi luật cho phép.

Cùng phím tương tác có thể yêu cầu lấy đèn, nói chuyện hoặc mở cửa theo trạng thái hiện tại. Nếu giao diện không nói rõ ngữ cảnh, người chơi có thể nhận một kết quả hợp lệ về mặt mã nhưng không đúng điều họ dự đoán. Thiết kế cần chốt:

- Hành động nào đang khả dụng và vì sao.
- Khi nhiều đối tượng gần nhau, đối tượng nào nhận ý định.
- Thao tác nhấn, giữ hoặc nhấn lặp có nghĩa gì.
- Yêu cầu không hợp lệ có bị bỏ qua hay nhận phản hồi giải thích.

Ở nguyên mẫu nhập môn, ít hành động với kết quả phân biệt rõ thường giúp kiểm tra vòng chơi tốt hơn một danh sách nút dài nhưng các nút đều cho cùng kết quả.

### 1.2. Lặp lại không có nghĩa là không đổi

Một vòng có thể giữ cùng bộ động từ nhưng bối cảnh thay đổi. Sau chuyến giao đầu tiên, đèn còn lại ở xa hơn; người chơi đã biết đường về và có thể lập kế hoạch khác. Ở game giải đố, hành động xoay ô vẫn giống nhau nhưng ràng buộc mới đòi hỏi cách dùng khác. Ở game xây dựng, cùng thao tác đặt nhà tạo ra tương tác khác khi không gian và nguồn lực đổi.

Nếu chỉ tăng số lần lặp mà không thay đổi câu hỏi, kỹ năng hoặc lựa chọn, vòng chơi dễ trở thành thao tác cơ học. Thêm nhiều điểm không tự sửa được điều này. Cần quan sát xem người chơi đang suy nghĩ điều gì ở lần tiếp theo, không chỉ đếm số lần hành động.

## 2. Ba lớp thời gian cần tách riêng

Từ “loop” xuất hiện ở nhiều lớp trong phát triển game. Chúng có liên hệ nhưng không được dùng thay cho nhau.

| Lớp | Câu hỏi chính | Ví dụ | Cách kiểm tra |
| --- | --- | --- | --- |
| Vòng cập nhật kỹ thuật | Mỗi nhịp chương trình làm gì? | Đọc input, cập nhật mô phỏng, vẽ khung hình | Log, trạng thái, phép đo thời gian xử lý |
| Vòng tương tác cốt lõi | Người chơi lặp quyết định nào? | Tìm đèn, mang về, đọc tiến độ, chọn đèn tiếp | Quan sát và hỏi cách họ hiểu kết quả |
| Vòng phiên hoặc tiến trình | Nhiều vòng nhỏ được tổ chức ra sao? | Hoàn tất màn, xem kết quả, chọn màn tiếp | Kiểm tra mốc mở khóa, điểm dừng và mục tiêu dài hơn |

Một vòng cập nhật chạy ổn định không chứng minh người chơi hiểu vì sao nên đi tiếp. Ngược lại, một hồ sơ thiết kế hấp dẫn không chứng minh mã đã áp dụng luật chính xác. Cần kiểm tra cả hai mặt bằng bằng chứng phù hợp.

Trong phạm vi bài này, ta tập trung vào vòng tương tác ngắn. Không thiết kế cửa hàng, lịch đăng nhập, xếp hạng hay hệ thống tiến trình nhiều tháng. Các yếu tố đó không cần thiết để kiểm tra một vòng nhặt–mang–giao có rõ ràng hay không.

Một cách phân tích hữu ích là nối **quy tắc được xây dựng**, **hành vi phát sinh khi chơi** và **trải nghiệm mong muốn**. Khung MDA cung cấp ba góc nhìn Mechanics, Dynamics và Aesthetics cho việc phân tích quan hệ này. Đó không phải công thức bảo đảm một cơ chế cụ thể sẽ tạo ra cùng cảm xúc cho mọi người chơi.

## 3. Thiết kế phản hồi thành một hợp đồng thông tin

Phản hồi trả lời câu hỏi “Điều gì vừa xảy ra, và tôi nên hiểu nó thế nào?”. Âm thanh, hình ảnh, văn bản, hoạt ảnh và rung đều là phương tiện. Chọn phương tiện sau khi biết thông tin nào cần truyền đạt.

### 3.1. Có ít nhất ba loại kết quả cần phân biệt

| Kết quả của yêu cầu | Trạng thái thực | Phản hồi phù hợp | Phản hồi sai dễ gặp |
| --- | --- | --- | --- |
| Chấp nhận | Luật đã tạo thay đổi | Cho thấy thay đổi và hệ quả liên quan | Chỉ nhấp nháy nút, không biết vật phẩm đã được lấy chưa |
| Từ chối | Không áp dụng thay đổi | Nêu lý do có thể hành động được | Chạy hiệu ứng thành công rồi mới báo lỗi |
| Đang chờ xác nhận | Chưa có kết quả cuối | Hiện đang xử lý, tránh tuyên bố đã nhận thưởng | Cộng điểm chắc chắn trong khi nghiệp vụ chưa xác nhận |

Nguyên mẫu trong bài chạy cục bộ, đồng bộ nên không có trạng thái chờ máy chủ. Tuy vậy, khi mở rộng sang tác vụ bất đồng bộ, phải bổ sung trạng thái chờ rõ ràng. Một animation đang chạy không tự xác định nghiệp vụ còn đang chờ hay đã hoàn tất.

### 3.2. Tín hiệu phải giúp phân biệt được nguyên nhân

Nếu cả “không có đèn ở đây” và “đã mang một đèn” đều phát cùng một âm thanh ngắn, người chơi biết có vấn đề nhưng chưa biết sửa thế nào. Có thể dùng một âm báo chung nhẹ, đi kèm dòng chữ cụ thể:

- “Không có đèn tại ô này. Đèn còn lại ở ô 4.”
- “Tay đang đầy. Mang đèn về trạm trước.”

Thông báo không cần giải thích mọi luật trong mỗi lần bấm. Nó cần đủ dữ kiện cho bước sửa gần nhất. Khi cùng lỗi xảy ra liên tiếp trong thời gian ngắn, giao diện có thể gộp hoặc giảm lặp âm báo, miễn không che mất thay đổi trạng thái quan trọng.

Thông tin thiết yếu cũng không nên chỉ có một màu cố định. Ví dụ “tay đầy” có thể được biểu diễn bằng hình đèn và chữ “Đang mang”, còn màu vàng là tín hiệu bổ trợ. Hướng dẫn Game Accessibility Guidelines khuyến nghị có thêm chữ, ký hiệu, hình dạng hoặc mẫu khi màu đang mang ý nghĩa cần thiết. Trong một thiết kế hoàn chỉnh, cần xét cả khả năng tắt âm, giảm chuyển động và đọc chữ trên thiết bị đích.

### 3.3. Thời điểm phản hồi phải theo trạng thái, không theo cảm tính

Một hợp đồng phản hồi có thể ghi bốn thời điểm:

1. **Nhận ý định:** nút hoặc đối tượng cho thấy đã nhận đầu vào, nếu bước này cần được phân biệt.
2. **Xác nhận kết quả:** luật chấp nhận hoặc từ chối yêu cầu.
3. **Trình bày hệ quả:** cập nhật vị trí, tiến độ, điểm và tín hiệu liên quan.
4. **Trả quyền hành động:** người chơi biết lúc nào có thể đưa ra quyết định tiếp.

Không gán một số mili giây chung cho mọi hành động rồi xem là đạt. Game nhịp nhanh, giải đố theo lượt và thao tác chờ tải có yêu cầu khác nhau. Với nguyên mẫu, hãy ghi rõ kịch bản và đo chỗ người chơi nhấn lại vì không biết kết quả, rồi mới quyết định cần rút ngắn thời gian, thêm trạng thái chờ hay làm rõ thông tin.

Nếu animation giao đèn kéo dài, điểm có thể đã được xác nhận trước khi animation kết thúc. Khi bỏ qua animation, trạng thái vẫn phải đúng. Khi animation bị phát lại, nó không được cộng điểm lần nữa. Đây là ranh giới quan trọng giữa **kết quả có thẩm quyền** và **trình bày kết quả**.

## 4. Phần thưởng cần khớp với hành vi mong muốn

Phần thưởng có thể là điểm, tài nguyên, một lựa chọn được mở, thông tin hữu ích hoặc sự thay đổi nhận biết được của thế giới. Cảm giác làm chủ hay tìm ra cách giải cũng có thể là lý do người chơi muốn tiếp tục, nhưng không phải biến số mà chương trình có thể xác nhận chỉ bằng việc phát một hiệu ứng.

### 4.1. Viết hành vi trước khi viết con số

Một câu như “mỗi lần tương tác nhận 10 điểm” thưởng cho **số lần tương tác**, chưa chắc thưởng cho đóng góp vào mục tiêu. Nếu người chơi bấm liên tục vào trạm trống vẫn được điểm, phương án hiệu quả nhất có thể là không đi tìm đèn nữa.

Thay bằng một hợp đồng cụ thể:

| Thành phần | Đặc tả của bài |
| --- | --- |
| Hành vi cần ghi nhận | Mang một đèn chưa được giao về trạm |
| Điều kiện | Đứng tại ô 0, đang mang đúng một đèn, phiên đang chơi |
| Thay đổi có thẩm quyền | Đèn chuyển từ `carrying` sang `delivered` |
| Giá trị hiển thị | Mỗi đèn đã giao tương ứng 100 điểm |
| Phạm vi nhận | Mỗi đèn chỉ đóng góp một lần trong một phiên |
| Kết quả tiếp theo | Chỉ tiêu còn thiếu giảm; khi đủ hai đèn thì kết thúc thắng |

Con số 100 là giả định dạy học, không phải mức thưởng cân bằng đã được thử nghiệm. Không có tiền thật hay mua bán trong nguyên mẫu này.

### 4.2. Phân biệt phản hồi tốt với thưởng quá mức

Khi đi một ô, phản hồi vị trí rõ ràng là cần thiết. Cộng điểm cho mọi bước đi là một quyết định luật khác. Nếu không có giới hạn lượt, điều đó có thể biến đi qua lại thành cách tăng điểm vô hạn.

Khi lấy đèn, việc thấy đèn rời bản đồ và xuất hiện trên người chơi giúp nhận biết tiến triển. Bài này chưa cộng điểm ở bước lấy vì mục tiêu đang được ghi nhận là **giao hoàn tất**. Một game khác có thể chấm điểm ở cả lấy lẫn giao, nhưng phải mô tả hai khoản riêng và kiểm tra xem chúng tạo hành vi gì.

Khi hoàn tất màn, tín hiệu nên làm nổi bật kết quả cuối, không khiến người chơi nhầm rằng họ vẫn cần bấm để nhận một phần thưởng đã được tính. Nếu có nút “Xem kết quả”, nút đó chỉ chuyển màn hình, không phải một lần cấp điểm mới.

### 4.3. Không dùng phần thưởng để che một vòng chưa rõ

Trước khi thêm điểm thưởng, hãy thử trả lời:

- Người chơi có biết hành động nào khả dụng không?
- Kết quả có dễ nhận ra khi tắt âm hoặc bỏ hiệu ứng trang trí không?
- Phần thưởng có thay đổi hoặc xác nhận điều họ đang quan tâm không?
- Sau phần thưởng, trạng thái mới có gợi ra quyết định tiếp theo không?
- Có một điểm dừng rõ ràng khi hoàn thành mục tiêu không?

Một vòng cốt lõi không cần buộc người chơi lặp mãi. Hoàn tất mục tiêu rồi cho họ dừng là một kết quả thiết kế hợp lệ. Không cần dùng áp lực thời gian ngoài đời hoặc mất thưởng khi nghỉ để chứng minh vòng chơi có sức hút.

## 5. Nối luật và trình bày bằng sự kiện đã xác nhận

Một cấu trúc đơn giản cho nguyên mẫu:

```mermaid
flowchart TD
    A["Quan sát trạng thái và hành động khả dụng"] --> B["Chọn ý định"]
    B --> C["Kiểm tra điều kiện của luật"]
    C -->|"Không hợp lệ"| D["Giữ trạng thái và giải thích lý do"]
    C -->|"Hợp lệ"| E["Tạo trạng thái mới"]
    E --> F["Phát sự kiện kết quả"]
    F --> G["Hiển thị vị trí, tiến độ và phần thưởng"]
    G --> H["Xác định cơ hội tiếp theo hoặc kết thúc"]
    H --> A
    D --> A
```

Trong cách tổ chức này, giao diện không tự suy “người chơi bấm giao nên chắc chắn vừa giao được một đèn”. Nó nhận kết quả `Delivered` từ luồng luật. Khi đứng sai vị trí, kết quả là `Rejected`; giao diện có thể giải thích nhưng không tạo tiến độ.

Godot signals là một ví dụ cơ chế để một thành phần phát thông điệp và thành phần khác phản ứng mà không cần tham chiếu trực tiếp lẫn nhau. Tuy nhiên, dùng signals không tự bảo đảm luật chỉ chạy một lần: người phát, người nhận và vòng đời kết nối vẫn phải có trách nhiệm rõ ràng. Ví dụ trong bài dùng mảng sự kiện trả về để nhìn thấy ranh giới đó mà không phụ thuộc engine.

Đối với nguyên mẫu cục bộ, thứ tự hợp lý là:

1. Đọc trạng thái hiện tại và ý định.
2. Kiểm tra toàn bộ điều kiện bắt buộc của hành động.
3. Tạo trạng thái mới nguyên khối nếu hợp lệ.
4. Tạo sự kiện phản ánh đúng thay đổi vừa được chấp nhận.
5. Vẽ giao diện từ trạng thái mới; dùng sự kiện cho thông báo tạm thời.

Không để callback âm thanh, thời điểm hoạt ảnh kết thúc hoặc số lần vẽ màn hình trở thành nguồn chuẩn của điểm số.

## 6. Ví dụ hoàn chỉnh: vòng “Mang đèn về trạm”

### 6.1. Câu hỏi nguyên mẫu và phạm vi

Ta muốn kiểm chứng: **người chơi có phân biệt được lấy đèn với giao đèn, nhận biết phần thưởng đã được xác nhận và tự chọn bước tiếp theo không?**

Bản này cố ý chỉ có một hàng ô, không có kẻ địch, ngẫu nhiên hay bộ đếm thời gian. Nó dùng để kiểm tra tính rõ ràng của vòng và sự nhất quán của luật. Việc mã chạy đúng chưa chứng minh vòng chơi đã vui hoặc có chiều sâu chiến thuật.

Luật của màn:

- Có năm ô, đánh số từ 0 đến 4. Trạm ở ô 0.
- Người chơi bắt đầu ở ô 0, tay trống.
- Đèn A ở ô 2 và đèn B ở ô 4.
- Mỗi hành động di chuyển đi đúng một ô sang trái hoặc phải. Không ra ngoài hàng.
- Người chơi chỉ mang một đèn. Lệnh lấy hợp lệ khi đứng tại đèn chưa lấy và tay trống.
- Chỉ giao được tại trạm, khi đang mang đèn.
- Mỗi đèn đã giao tương ứng 100 điểm; đủ hai đèn thì thắng và không nhận thêm hành động.
- Không có điểm cho bước di chuyển, thao tác bị từ chối hay việc vẽ lại màn hình.
- Chơi lại tạo một phiên mới hoàn toàn; bài không cộng dồn điểm qua nhiều phiên.

### 6.2. Bảng hợp đồng cho hành động

| Ý định | Điều kiện chấp nhận | Thay đổi | Sự kiện chính | Bước người chơi có thể nghĩ tới |
| --- | --- | --- | --- | --- |
| `move`, hướng `-1` hoặc `1` | Phiên đang chơi; ô đích thuộc 0–4 | Vị trí thay đổi một ô | `Moved` | Tiến tới đèn hoặc trở về trạm |
| `take` | Tay trống; tại ô có đèn chưa lấy | Xóa đèn khỏi bản đồ; đưa ID vào tay | `Taken` | Mang đèn về ô 0 |
| `deliver` | Ở ô 0; đang mang đèn | Chuyển ID vào danh sách đã giao | `Delivered`, có thể thêm `Completed` | Tìm đèn tiếp theo hoặc xem kết quả |
| Bất kỳ ý định không hợp lệ | Không đủ điều kiện | Không thay đổi trạng thái | `Rejected` với lý do | Sửa vị trí, giải phóng tay hoặc dừng ở kết quả |

### 6.3. Mã JavaScript tự chứa

Lưu đoạn sau thành `mang-den.js`, chạy bằng một môi trường JavaScript có `console`, chẳng hạn `node mang-den.js`. Đây là lõi luật và phần phản hồi bằng chữ của một nguyên mẫu, không phải giao diện đồ họa đã triển khai. Mã không cần thư viện ngoài.

```javascript
"use strict";

const TARGET = 2;
const POINTS_PER_LAMP = 100;

function createState() {
  return {
    x: 0,
    carrying: null,
    available: [{ id: "A", x: 2 }, { id: "B", x: 4 }],
    delivered: [],
    moves: 0,
    phase: "playing"
  };
}

function scoreOf(state) {
  return state.delivered.length * POINTS_PER_LAMP;
}

function reject(state, reason) {
  return { state, events: [{ type: "Rejected", reason }] };
}

function transition(state, action) {
  if (state.phase !== "playing") {
    return reject(state, "Phiên đã kết thúc. Chọn chơi lại để bắt đầu phiên mới.");
  }
  if (action === null || typeof action !== "object") {
    return reject(state, "Yêu cầu không hợp lệ.");
  }

  if (action.type === "move") {
    if (action.direction !== -1 && action.direction !== 1) {
      return reject(state, "Chỉ có thể đi một ô sang trái hoặc phải.");
    }
    const nextX = state.x + action.direction;
    if (nextX < 0 || nextX > 4) {
      return reject(state, "Đã tới mép đường; vị trí không thay đổi.");
    }
    const next = { ...state, x: nextX, moves: state.moves + 1 };
    return { state: next, events: [{ type: "Moved", x: nextX }] };
  }

  if (action.type === "take") {
    if (state.carrying !== null) {
      return reject(state, "Tay đang đầy. Mang đèn về trạm trước.");
    }
    const lamp = state.available.find(item => item.x === state.x);
    if (lamp === undefined) {
      return reject(state, "Không có đèn chưa lấy tại ô này.");
    }
    const next = {
      ...state,
      carrying: lamp.id,
      available: state.available.filter(item => item.id !== lamp.id)
    };
    return { state: next, events: [{ type: "Taken", id: lamp.id }] };
  }

  if (action.type === "deliver") {
    if (state.x !== 0) {
      return reject(state, "Chỉ giao đèn tại trạm ở ô 0.");
    }
    if (state.carrying === null) {
      return reject(state, "Không có đèn để giao.");
    }
    const id = state.carrying;
    const delivered = [...state.delivered, id];
    const next = {
      ...state,
      carrying: null,
      delivered,
      phase: delivered.length === TARGET ? "won" : "playing"
    };
    const events = [{
      type: "Delivered",
      id,
      count: delivered.length,
      points: scoreOf(next)
    }];
    if (next.phase === "won") {
      events.push({ type: "Completed", points: scoreOf(next) });
    }
    return { state: next, events };
  }

  return reject(state, "Không có hành động này trong nguyên mẫu.");
}

function snapshotText(state) {
  const lamps = state.available.map(item => `${item.id}@${item.x}`).join(", ");
  const hand = state.carrying === null ? "trống" : state.carrying;
  return [
    `Ô ${state.x}; tay ${hand}; đèn còn lại: ${lamps || "không còn"}`,
    `Đã giao ${state.delivered.length}/${TARGET}; điểm ${scoreOf(state)}`,
    `Bước đi ${state.moves}; trạng thái ${state.phase}`
  ].join(" | ");
}

function feedbackText(event) {
  switch (event.type) {
    case "Moved": return `Đã tới ô ${event.x}.`;
    case "Taken": return `Đang mang đèn ${event.id}. Hãy trở về trạm ô 0.`;
    case "Delivered":
      return `Đã giao đèn ${event.id}: ${event.count}/${TARGET}; tổng ${event.points} điểm.`;
    case "Completed": return `Hoàn tất màn. Kết quả cuối: ${event.points} điểm.`;
    case "Rejected": return event.reason;
    default: throw new Error("Sự kiện chưa có cách trình bày.");
  }
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

function assertInvariants(state) {
  const ids = [
    ...state.available.map(item => item.id),
    ...(state.carrying === null ? [] : [state.carrying]),
    ...state.delivered
  ];
  assert(ids.length === TARGET, "Tổng số đèn không được thay đổi.");
  assert(new Set(ids).size === TARGET, "Một đèn không được ở hai nơi.");
  assert(ids.includes("A") && ids.includes("B"), "Không được phát sinh ID mới.");
  assert(Number.isInteger(state.x) && state.x >= 0 && state.x <= 4, "Sai vị trí.");
  assert(state.phase === (state.delivered.length === TARGET ? "won" : "playing"),
    "Trạng thái kết thúc không khớp tiến độ.");
}

// Mỗi lệnh gọi submit là một yêu cầu hành động, không phải một frame vẽ.
let state = createState();
function submit(action) {
  const before = JSON.stringify(state);
  const result = transition(state, action);
  assert(JSON.stringify(state) === before, "Hàm luật đã sửa đầu vào.");
  state = result.state;
  assertInvariants(state);
  result.events.forEach(event => console.log(feedbackText(event)));
  console.log(snapshotText(state));
  return result;
}

const right = () => submit({ type: "move", direction: 1 });
const left = () => submit({ type: "move", direction: -1 });

submit({ type: "deliver" });           // Trạm trống: không điểm.
right(); right();
submit({ type: "take" });              // Lấy A ở ô 2.
const duplicateTake = submit({ type: "take" });
assert(duplicateTake.events[0].type === "Rejected", "Phải từ chối khi tay đầy.");
left(); left();
submit({ type: "deliver" });           // Giao A: 100 điểm.
const duplicateDelivery = submit({ type: "deliver" });
assert(scoreOf(state) === 100, "Giao lại khi tay trống không được cộng điểm.");
assert(duplicateDelivery.events[0].type === "Rejected", "Phải từ chối giao trống.");
right(); right(); right(); right();
submit({ type: "take" });              // Lấy B ở ô 4.
left(); left(); left(); left();
submit({ type: "deliver" });           // Giao B: 200 điểm và thắng.
assert(state.phase === "won" && scoreOf(state) === 200, "Kết quả cuối sai.");
assert(state.moves === 12, "Đường đi mẫu phải có 12 bước.");
const finalText = JSON.stringify(state);
submit({ type: "take" });              // Đầu vào sau kết thúc bị từ chối.
assert(JSON.stringify(state) === finalText, "Không sửa phiên đã kết thúc.");
console.log("PASS: vòng hành động, phản hồi và phần thưởng nhất quán.");
```

### 6.4. Dấu vết đầu-cuối cần đối chiếu

Bảng sau bỏ các lệnh lỗi khỏi cột hành trình hợp lệ, nhưng chúng vẫn phải được kiểm tra riêng.

| Mốc | Vị trí | Đang mang | Đèn trên đường | Đã giao | Điểm | Bước đi |
| --- | ---: | --- | --- | --- | ---: | ---: |
| Bắt đầu | 0 | Không | A@2, B@4 | Không | 0 | 0 |
| Đi phải hai lần | 2 | Không | A@2, B@4 | Không | 0 | 2 |
| Lấy A | 2 | A | B@4 | Không | 0 | 2 |
| Đi trái hai lần | 0 | A | B@4 | Không | 0 | 4 |
| Giao A | 0 | Không | B@4 | A | 100 | 4 |
| Đi phải bốn lần, lấy B | 4 | B | Không | A | 100 | 8 |
| Đi trái bốn lần | 0 | B | Không | A | 100 | 12 |
| Giao B | 0 | Không | Không | A, B | 200 | 12 |

Lệnh lấy A lần hai không tạo thêm A. Lệnh giao lại ngay sau khi giao A không tạo thêm điểm. Sau khi giao B, phiên kết thúc; một thao tác muộn không được làm thay đổi kết quả.

### 6.5. Vì sao dùng những lựa chọn thiết kế này?

**Chỉ có một nguồn chuẩn cho điểm.** Hàm `scoreOf` suy từ danh sách đèn đã giao. Không cần đồng bộ một bộ đếm điểm độc lập với danh sách tiến độ. Nếu giao diện vẽ hai lần, kết quả vẫn là cùng một phép đọc, không phải hai lần cộng thưởng.

**Lấy và giao có phản hồi khác nhau.** `Taken` nói rõ đang mang gì và gợi bước tiếp. `Delivered` thông báo tiến độ được xác nhận và tổng điểm. Người chơi không phải đoán xem tiếng chuông vừa rồi báo đã nhặt hay đã giao.

**Sự kiện mô tả điều đã xảy ra.** `Delivered` chỉ xuất hiện sau khi điều kiện giao được chấp nhận. Không phát tín hiệu thành công ngay lúc nhận ý định rồi hy vọng luật sẽ xử lý sau. Với mô hình bất đồng bộ, phải thêm kết quả chờ riêng thay vì dùng sự kiện thành công cho hai nghĩa.

**Phần thưởng kết thúc có điểm dừng.** Trong hành trình mẫu, B được giao cuối; nếu chọn lấy B trước, giao A sau mới hoàn tất màn. `Completed` trình bày kết quả đã được tính; nó không cộng thêm một khoản ẩn. Nếu muốn có thưởng hoàn tất riêng, phải bổ sung một trường hoặc điều kiện có thể đối soát, không tự gắn vào số lần chạy hoạt ảnh.

**Nguyên mẫu cố ý không thêm thử thách để che câu hỏi chính.** Người thử có thể hoàn thành nhiệm vụ đơn giản; điều cần quan sát là họ hiểu trạng thái và vòng tiếp theo ra sao. Sau khi câu hỏi này đủ rõ, nhóm có thể thử giới hạn bước hoặc bố trí không gian khác trong một thay đổi riêng. Không suy ra hiệu quả của các thay đổi chưa được thử từ nguyên mẫu hiện tại.

### 6.6. Biên và ngoại lệ đáng kiểm tra

- **Đi trái ở ô 0:** vị trí, số bước và điểm không đổi; phản hồi nói đã tới mép đường.
- **Giao tại ô 2 khi đang mang A:** không mất A, không tăng điểm; thông báo cần về trạm.
- **Lấy đèn khi tay đầy:** đèn còn lại không biến mất khỏi bản đồ.
- **Bấm giao hai lần ở trạm:** lần đầu chuyển đúng một đèn; lần sau từ chối vì tay trống.
- **Tắt phần phản hồi âm thanh:** luật vẫn hoàn tất; thông tin chính còn qua chữ và trạng thái.
- **Bỏ qua hoặc phát lại animation kết quả:** không đổi `delivered` hay điểm. Trong mã này chưa có animation, nhưng ranh giới luật–trình bày được giữ để tích hợp sau.
- **Chơi lại:** gọi `createState()` để có hai đèn mới trong phiên mới; không sửa ngược đối tượng kết quả của phiên cũ.

Giới hạn của ví dụ cũng cần rõ: `transition` giả định `state` đến từ luồng luật hợp lệ của chính chương trình. Nó chưa xử lý dữ liệu lưu bị hỏng, mạng, nhiều người cùng tác động hay bảo mật máy chủ. Khi mở rộng, cần đặc tả các ranh giới đó riêng, không xem vài assertion trong nguyên mẫu là giải pháp hoàn chỉnh.

## 7. Chơi thử để biết vòng đã rõ đến đâu

Kiểm tra mã trả lời “luật có cho kết quả đúng không?”. Chơi thử trả lời thêm “người chơi có nhận ra đúng kết quả và biết chọn bước tiếp không?”. Không thay thế loại bằng chứng thứ hai bằng việc người viết mã tự hoàn thành hành trình đã thuộc.

Một phiếu quan sát ngắn có thể gồm:

| Thời điểm quan sát | Ghi điều gì | Không vội kết luận gì |
| --- | --- | --- |
| Trước lần lấy đầu | Người chơi nói họ đang định làm gì | Đi đúng hướng chưa chứng minh hiểu mục tiêu |
| Sau khi lấy A | Có biết đang mang, có nhận ra phải quay về không | Nhìn animation không chứng minh đã hiểu trạng thái |
| Sau khi giao A | Có biết vì sao đạt 100 điểm, có tìm B không | Họ bấm tiếp chưa chứng minh thích vòng chơi |
| Sau lệnh bị từ chối | Họ thử sửa thế nào, có nhấn lặp không | Nhấn lặp có thể vì thông báo chưa rõ, không chỉ do thiếu kiên nhẫn |
| Khi hoàn tất | Có nhận ra đây là kết quả cuối không | Thời gian ngắn hơn chưa chắc trải nghiệm tốt hơn |

Có thể đặt một giả thuyết nội bộ như: “Sau lần lấy đầu, người thử tự mô tả được việc phải mang về trạm mà không cần người hướng dẫn nhắc”. Ghi số người quan sát, số người cần trợ giúp và cách họ giải thích. Đừng biến vài người thử thành ước lượng chắc chắn cho toàn bộ người chơi.

Nếu họ nhận ra đã lấy A nhưng không biết nơi giao, vấn đề có thể là chỉ dẫn đích. Nếu họ đã giao A mà vẫn nghĩ chưa được tính, vấn đề có thể nằm ở cách trình bày tiến độ. Nếu họ hiểu mọi thứ nhưng thấy việc đi qua lại không đáng làm, cần xem lại quyết định và biến đổi bối cảnh, không chỉ tăng kích thước hiệu ứng thưởng.

Khi so sánh hai bản phản hồi, giữ nguyên luật và bố trí nếu câu hỏi là khả năng đọc kết quả. Nếu cùng lúc đổi cả điểm thưởng, tốc độ di chuyển và vị trí đèn, dữ liệu sẽ khó cho biết thay đổi nào tạo ra khác biệt.

## Lỗi thường gặp và cách sửa

| Cách làm | Vấn đề nảy sinh | Hướng sửa |
| --- | --- | --- |
| Cộng điểm trong callback hoạt ảnh giao | Bỏ qua hoạt ảnh làm mất điểm, phát lại làm tăng điểm | Chốt kết quả ở luật; hoạt ảnh chỉ đọc sự kiện và trạng thái |
| Mọi tương tác đều được thưởng | Bấm vào đối tượng không liên quan cũng có lợi | Gắn thưởng với một chuyển trạng thái đúng mục tiêu |
| Dùng cùng tín hiệu cho lấy và giao | Người chơi nhầm đã nhận điểm ngay khi nhặt | Tách phản hồi “đang mang” và “đã giao”, hiển thị tiến độ rõ |
| Phát âm báo thành công trước khi luật chấp nhận | Người chơi thấy thông tin trái nhau khi yêu cầu bị từ chối | Phân biệt nhận đầu vào với xác nhận thành công |
| Điểm nhảy nhưng mục tiêu không đổi | Phần thưởng không giúp hiểu tiến triển | Chỉ rõ điểm đại diện cho điều gì và mục tiêu còn thiếu |
| Sau thắng vẫn nhận hành động cũ | Kết quả cuối bị sửa hoặc giao diện tiếp tục gợi việc không còn hợp lệ | Khóa luồng hành động theo pha; cho lựa chọn chơi lại riêng |
| Thêm thưởng để cứu một vòng lặp khó hiểu | Hiệu ứng nhiều hơn nhưng người chơi vẫn không biết làm gì | Thử bản ít trang trí, quan sát cách hiểu và sửa hợp đồng thông tin trước |

## Bài thực hành

### Bài 1. Phân loại bốn thay đổi

Một nguyên mẫu có các thay đổi sau:

1. Khi nhân vật tới ô mới, bản đồ vẽ lại vị trí.
2. Khi lấy một hạt giống, túi tăng từ 0 lên 1.
3. Khi trồng đúng luống còn trống, cây được ghi nhận và điểm tăng 50.
4. Khi màn kết thúc, phát lại đoạn nhạc ăn mừng mà không đổi dữ liệu.

Với mỗi mục, chỉ rõ thay đổi trạng thái, phương tiện phản hồi và việc có phần thưởng theo luật hay không. Nếu dữ kiện chưa cho biết một thông tin, ghi chưa xác định thay vì tự thêm. Giải thích tại sao mục 4 không được làm tăng điểm lần nữa.

### Bài 2. Dự đoán dấu vết

Dùng đúng luật “Mang đèn về trạm”. Từ trạng thái đầu, thực hiện:

`trái → giao → phải → phải → lấy → giao → trái → trái → giao → giao`.

Lập bảng sau mỗi yêu cầu với vị trí, tay, điểm và số bước đi. Đánh dấu yêu cầu bị từ chối, nêu phản hồi mà người chơi cần để sửa hành động. Không cộng điểm cho thao tác lỗi.

### Bài 3. Sửa hợp đồng phản hồi

Một bản mới chấp nhận giao A ở trạm và dữ liệu đã có 100 điểm. Hoạt ảnh bay điểm kéo dài hai giây; người chơi có thể tắt âm và bỏ qua hoạt ảnh. Nhóm hiện chỉ cập nhật số điểm trên HUD khi hoạt ảnh kết thúc và không có chữ xác nhận khác.

Thiết kế lại trình tự nhận ý định, xác nhận, cập nhật trạng thái hiển thị và trả quyền hành động. Nêu cách xử lý khi bỏ qua hoạt ảnh, khi phát lại hoạt ảnh và khi bấm giao thêm trong lúc tay đã trống. Không sửa luật tính điểm, chỉ sửa hợp đồng trình bày.

### Bài 4. Thiết kế vòng tưới cây có phần thưởng một lần

Một nguyên mẫu độc lập có ba luống P1, P2, P3. Ban đầu số lần tưới còn cần của từng luống lần lượt là 1, 2, 1; bình có 4 đơn vị nước; điểm bằng 0. Một lệnh tưới hợp lệ cần phiên đang chơi, luống chưa nở và bình còn ít nhất 1 nước. Nó tiêu hao 1 nước và giảm số lần còn cần của luống đi 1. Khi một luống lần đầu chạm 0, luống đó nở và đóng góp 40 điểm. Khi cả ba luống nở, phiên thắng. Tưới một luống đã nở hoặc gửi lệnh sau thắng bị từ chối, không mất nước và không cộng điểm. Không có tự nạp nước hay thưởng riêng khi hoàn tất phiên.

Thực hiện lần lượt `P1 → P1 → P2 → P2 → P3 → P3`. Nộp:

- Bảng sau mỗi yêu cầu gồm số lần còn cần của P1/P2/P3, nước, điểm, pha phiên và phản hồi cần hiển thị.
- Một hợp đồng giao diện nêu cách phân biệt “đã tưới”, “luống vừa nở”, “từ chối” và “hoàn tất”; thông tin thiết yếu phải còn đọc được khi tắt âm và không phân biệt màu.
- Cách xử lý khi hiệu ứng nở bị phát lại, và một ca biên độc lập: trạng thái đang chơi có P3 còn cần 1 lần nhưng bình bằng 0. Không sửa thêm luật nạp nước để làm ca biên tự thành công.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.** Mục 1 nêu việc đổi vị trí đã được thể hiện bằng bản đồ; không có dữ kiện cộng thưởng. Mục 2 thay đổi số hạt trong túi; hình thức phản hồi chưa được mô tả, và việc hạt giống có vai trò như phần thưởng hay chỉ là tài nguyên của nhiệm vụ cần được xác định theo thiết kế. Mục 3 ghi nhận cây và tăng 50 điểm, nên có thay đổi trạng thái và phần thưởng được đặc tả; cách biểu đạt trên màn hình chưa được nêu. Mục 4 chỉ là phát lại trình bày kết quả, không phải hoàn thành một mục tiêu mới. Để nó cộng điểm sẽ làm giá trị phiên phụ thuộc số lần phát nhạc thay vì thành tích.

**Bài 2.** Bảng kết quả:

| Yêu cầu | Vị trí | Tay | Điểm | Bước đi | Kết quả |
| --- | ---: | --- | ---: | ---: | --- |
| Trái | 0 | Trống | 0 | 0 | Từ chối ở mép đường |
| Giao | 0 | Trống | 0 | 0 | Từ chối vì không mang đèn |
| Phải | 1 | Trống | 0 | 1 | Chấp nhận |
| Phải | 2 | Trống | 0 | 2 | Chấp nhận |
| Lấy | 2 | A | 0 | 2 | Chấp nhận, cần quay về trạm |
| Giao | 2 | A | 0 | 2 | Từ chối vì chưa ở ô 0 |
| Trái | 1 | A | 0 | 3 | Chấp nhận |
| Trái | 0 | A | 0 | 4 | Chấp nhận |
| Giao | 0 | Trống | 100 | 4 | Chấp nhận, còn B ở ô 4 |
| Giao | 0 | Trống | 100 | 4 | Từ chối vì tay trống |

Bốn yêu cầu bị từ chối phải chỉ rõ mép đường, tay trống hoặc vị trí trạm. Không một yêu cầu lỗi nào làm mất A hoặc tạo thêm điểm.

**Bài 3.** Khi luật chấp nhận giao, HUD đọc 100 điểm và tiến độ 1/2 từ trạng thái mới; có chữ xác nhận giao A. Hoạt ảnh là lớp bổ sung có thể chạy sau đó. Bỏ qua hoạt ảnh vẫn giữ HUD và kết quả đúng. Phát lại hoạt ảnh không gọi lại luật giao và không cộng điểm. Nếu chấp nhận input ngay sau giao, yêu cầu giao thêm trả về tay trống; nếu có khóa điều khiển ngắn vì trình bày, cần cho thấy trạng thái không nhận input và không giữ lệnh giao cũ để tự thực hiện về sau. Nhóm phải chọn chính sách nhất quán và kiểm tra được, không để độ dài file âm thanh quyết định quyền hành động.

**Bài 4.** Một bảng đối chiếu hợp lệ:

| Yêu cầu | Còn cần P1/P2/P3 | Nước | Điểm | Pha | Phản hồi xác nhận |
| --- | --- | ---: | ---: | --- | --- |
| Bắt đầu | 1/2/1 | 4 | 0 | Đang chơi | Ba luống còn cần tưới; bình 4 |
| P1 | 0/2/1 | 3 | 40 | Đang chơi | P1 đã nở; 1/3 luống hoàn tất |
| P1 lần nữa | 0/2/1 | 3 | 40 | Đang chơi | Từ chối: P1 đã nở; không mất nước |
| P2 | 0/1/1 | 2 | 40 | Đang chơi | P2 còn cần 1 lần; chưa có thưởng mới |
| P2 lần nữa | 0/0/1 | 1 | 80 | Đang chơi | P2 vừa nở; 2/3 hoàn tất |
| P3 | 0/0/0 | 0 | 120 | Thắng | P3 vừa nở; 3/3 hoàn tất; kết quả 120 |
| P3 sau thắng | 0/0/0 | 0 | 120 | Thắng | Phiên đã kết thúc; chọn chơi lại riêng |

Lần tưới P2 đầu tiên phải xác nhận nước đã giảm nhưng không phát thông báo cộng 40: trạng thái chưa đạt điều kiện thưởng. Sau P1 và P2 nở, tiến độ và số lần còn cần giúp người chơi tìm việc tiếp theo, thay vì chỉ xem một hiệu ứng.

Giao diện đọc nước, điểm và số lần còn cần từ trạng thái mới; dùng chữ hoặc biểu tượng kèm nhãn “Còn 1 lần”, “Đã nở” và “Đã hoàn tất”. Âm thanh hoặc màu chỉ bổ trợ. Có thể xếp hai sự kiện “P3 nở” và “Phiên hoàn tất” ở yêu cầu hợp lệ cuối, nhưng cả hai cùng đọc kết quả 120, không cộng 40 thêm lần nữa.

Phát lại hiệu ứng P1 nở chỉ trình bày lại kết quả; nó không gọi lệnh tưới hoặc cấp thưởng. Ca P3 còn cần 1 nhưng bình 0 phải trả lý do “Hết nước”, giữ nguyên P3, nước, điểm và pha; không giả báo thành công. Vì nguyên mẫu không có nạp nước, trạng thái này không tự có đường tiến triển theo luật đang cho. Nó chỉ ra một ca cần được xử lý hoặc loại khỏi tập khởi tạo khi thiết kế bước tiếp, không cho phép giao diện tự bịa tài nguyên.

</details>

## Câu hỏi tự kiểm tra

Trước khi mở rộng vòng chơi, tự trả lời:

1. Vì sao “nhấn nút được phát sáng” chưa đủ chứng minh hành động đã thành công?
2. Khi bỏ toàn bộ điểm số nhưng vẫn giữ trạng thái hoàn thành, những động lực nào có thể còn và cần kiểm chứng bằng cách nào?
3. Vì sao vẽ HUD từ tiến độ đã xác nhận an toàn hơn cộng điểm trong hàm vẽ?
4. Trong ví dụ, điều gì thay đổi sau lần giao đầu để người chơi có cơ sở chọn bước tiếp?
5. Nếu không giới hạn bước đi nhưng cộng 1 điểm cho mỗi bước, hành vi nào có thể được thưởng ngoài mục tiêu giao đèn?
6. Muốn so sánh hai cách thông báo sau khi lấy đèn, vì sao không nên đồng thời đổi cả điểm thưởng và vị trí đèn? Cần quan sát gì thay cho chỉ đếm số lần nhấn?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Đó có thể chỉ là phản hồi nhận đầu vào. Cần kết quả từ luật để biết hành động đủ điều kiện và trạng thái thật sự thay đổi.
2. Mục tiêu hoàn thành, khám phá, khả năng làm chủ hoặc việc thấy thế giới đổi có thể còn. Cần quan sát hành vi và hỏi cách người chơi hiểu hoặc ưu tiên; không suy ra chắc chắn từ ý định của người thiết kế.
3. Hàm vẽ có thể được gọi nhiều lần mà không có hành động mới. Đọc trạng thái là phép trình bày lặp an toàn; tăng điểm trong mỗi lần vẽ làm thay đổi nghiệp vụ theo tần suất cập nhật giao diện.
4. A đã được giao, tay trống, tiến độ là 1/2 và B vẫn ở ô 4. Phản hồi cần nối những dữ kiện đó để gợi việc tìm B; chỉ hiện “+100” có thể chưa đủ.
5. Đi qua lại trong hai ô có thể tăng điểm vô hạn mà không giao thêm đèn. Cách chấm đó thưởng cho số bước, nên tổng điểm không còn chỉ phản ánh giao đèn; nếu mục tiêu là giao hoàn tất, giữ điểm gắn với chuyển đèn vào danh sách đã giao. Nếu nhóm thật sự muốn thưởng di chuyển, đó phải là luật riêng có mục đích và biên kiểm tra rõ.
6. Đổi đồng thời luật và bố trí làm kết quả lẫn nhiều nguyên nhân, nên khó quy khác biệt về cách thông báo. Giữ các yếu tố đó ổn định; ghi người chơi giải thích trạng thái đang mang ra sao, tự chọn được đường về không và có cần nhắc hay nhấn lặp do không rõ kết quả không. Số lần nhấn đơn lẻ không chứng minh họ hiểu hoặc thích vòng chơi.

</details>

## Checklist nghiệm thu vòng hành động–phản hồi–phần thưởng

- [ ] Nêu được mục tiêu gần, hành động khả dụng và cơ sở chọn bước tiếp của vòng đang thử.
- [ ] Phân biệt ý định đầu vào với sự kiện xác nhận hành động thành công.
- [ ] Mỗi hành động có điều kiện chấp nhận và lý do từ chối cụ thể; lệnh bị từ chối không đổi dữ liệu.
- [ ] Điểm hoặc tài nguyên thưởng có nguồn trạng thái chuẩn và phạm vi nhận một lần rõ ràng.
- [ ] Phản hồi lấy đèn khác phản hồi giao đèn; tiến độ còn thiếu có thể đọc được.
- [ ] HUD đọc kết quả đã xác nhận, không chờ callback hoạt ảnh mới công nhận điểm.
- [ ] Bỏ qua hoặc phát lại phần trình bày không làm thay đổi điểm, vật phẩm hoặc kết quả cuối.
- [ ] Tắt âm và không phân biệt màu vẫn nhận ra đang mang, đã giao, từ chối và hoàn tất.
- [ ] Đã thử mép đường, tay đầy, giao sai nơi, giao lặp và đầu vào sau thắng; đối chiếu bất biến.
- [ ] Chơi lại tạo phiên mới mà không sửa đối tượng kết quả của phiên trước.
- [ ] Phiếu chơi thử tách hiểu luật, nhận ra phản hồi và hứng thú; ghi điều kiện thử cùng trợ giúp đã dùng.

## Ghi nhớ

Một vòng ngắn đáng tiếp tục phát triển khi đã có **ý định rõ, hệ quả nhất quán, thông tin đọc được và cơ sở cho quyết định tiếp theo**. Kết quả này là nền tảng để thử thêm lựa chọn, nhịp điệu và thử thách. Nó chưa thay thế kiểm chứng cảm giác điều khiển, cân bằng hoặc trải nghiệm trên thiết bị thật.

## Tài liệu tham khảo

- [Hunicke, LeBlanc và Zubek — MDA: A Formal Approach to Game Design and Game Research](https://aaai.org/papers/ws04-04-001-mda-a-formal-approach-to-game-design-and-game-research/): nguồn nghiên cứu gốc để tra quan hệ giữa Mechanics, Dynamics và Aesthetics. Các luật, số điểm và ca thử trong bài là ví dụ tự xây dựng, không phải mô hình thưởng được rút ra từ nghiên cứu này.
- [Godot Engine — Using signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html): tài liệu chính thức về phát thông điệp và phản ứng giữa các node; dùng để học tiếp cách nối thay đổi luật với giao diện hoặc phản hồi trong engine.
- [Game Accessibility Guidelines — Ensure no essential information is conveyed by a fixed colour alone](https://gameaccessibilityguidelines.com/ensure-no-essential-information-is-conveyed-by-a-fixed-colour-alone/): hướng dẫn bổ sung phương tiện ngoài màu cố định khi truyền đạt thông tin cần thiết. Dùng để rà thiết kế phản hồi, không xem màu là kênh duy nhất báo thành công hoặc lỗi.
