# Đối chiếu các mô hình UI khai báo mà không phụ thuộc một framework

Giao diện khai báo không phải một cú pháp hay một framework duy nhất. Đây là cách tổ chức chương trình trong đó người viết mô tả cấu trúc, trạng thái và quy tắc trình bày; runtime, compiler hoặc hệ thống giao diện chịu trách nhiệm đồng bộ mô tả đó với màn hình thực tế. Các nền tảng có thể dùng cây giao diện ảo, đồ thị phụ thuộc reactive, template được biên dịch, widget bất biến hoặc hệ ràng buộc bố cục. Chúng khác nhau ở cách phát hiện thay đổi và cập nhật giao diện, nhưng cùng hướng tới việc tách ý định hiển thị khỏi chuỗi thao tác sửa từng node.

Muốn so sánh các mô hình mà không phụ thuộc tên framework, cần tách ba lớp: **mô hình mô tả UI** (người viết khai báo điều gì), **mô hình cập nhật** (hệ thống xác định phần nào cần tính lại), và **mô hình hiển thị** (các thay đổi được đưa lên DOM, native view, canvas hoặc render surface như thế nào). Hai framework có cú pháp gần giống nhau vẫn có thể dùng runtime khác nhau; ngược lại, hai framework có cú pháp khác nhau vẫn có thể chia sẻ cùng nguyên tắc dữ liệu dẫn dắt giao diện.

## 1. Điểm chung của giao diện khai báo

Một giao diện thường phụ thuộc vào dữ liệu đầu vào, trạng thái cục bộ, trạng thái dùng chung và môi trường hiển thị. Có thể mô hình hóa khái quát:

\[
UIDescription = View(State, Props, Environment)
\]

Trong đó:

- `State` là dữ liệu có thể thay đổi theo thời gian và ảnh hưởng đến UI.
- `Props` là đầu vào do component cha hoặc hệ thống bên ngoài cung cấp.
- `Environment` chứa ngữ cảnh như theme, locale, kích thước màn hình, quyền hoặc cấu hình.
- `View(...)` mô tả cấu trúc và thuộc tính giao diện cần có với các đầu vào đó.

Khi người dùng tương tác, chương trình nhận sự kiện và cập nhật state hoặc gửi một yêu cầu nghiệp vụ. Hệ thống giao diện sau đó tính lại mô tả cần thiết, xác định khác biệt và áp dụng thay đổi lên nền tảng hiển thị.

```text
Sự kiện người dùng / dữ liệu bên ngoài
                 |
                 v
        Cập nhật state hoặc model
                 |
                 v
       Tính mô tả UI từ dữ liệu
                 |
                 v
       Phát hiện phần cần cập nhật
                 |
                 v
      Commit lên nền tảng hiển thị
                 |
                 v
        Người dùng nhìn thấy UI
```

Điểm chung không nằm ở việc mọi hệ thống đều có virtual DOM hay đều render lại toàn bộ cây. Điểm chung là giao diện được suy ra từ trạng thái và quy tắc đã khai báo; cơ chế cập nhật do hệ thống đảm nhiệm.

## 2. Phân biệt mô hình mô tả, mô hình cập nhật và mô hình hiển thị

Ba khái niệm này thường bị trộn lẫn khi so sánh framework:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Mô hình mô tả | Người viết khai báo cấu trúc và quan hệ UI bằng gì? | Component tree, template, widget tree, biểu thức binding |
| Mô hình cập nhật | Hệ thống biết dữ liệu nào đổi và phần nào cần tính lại bằng cách nào? | Virtual-tree diff, dependency tracking, compiler-generated update, change detection |
| Mô hình hiển thị | Thay đổi cuối cùng được đưa lên đâu? | DOM, native view, render object, canvas hoặc GPU surface |

Ví dụ, một component tree có thể được xử lý bằng virtual DOM hoặc bằng compiler tạo cập nhật trực tiếp. Vì vậy, “component-based” nói về cách tổ chức mô tả, còn “fine-grained reactive” nói về cách theo dõi phụ thuộc. Chúng không phải hai nhãn loại trừ nhau: một hệ thống có thể dùng component tree để tổ chức code và reactive graph để cập nhật chi tiết bên trong component.

## 3. Mô hình component tree: chia UI thành các phần có hợp đồng

Component tree mô tả giao diện thành các thành phần lồng nhau. Mỗi component nhận đầu vào, có thể sở hữu state riêng và tạo ra các component con.

```text
Application
└── ProductPage
    ├── ProductHeader
    ├── ProductGallery
    ├── ProductDetails
    │   ├── Price
    │   └── Availability
    └── AddToCartButton
```

Mô hình này giúp chia giao diện theo trách nhiệm. `ProductDetails` không cần biết cách toàn bộ trang tải dữ liệu; nó chỉ cần nhận sản phẩm và mô tả tên, giá cùng tình trạng hàng. Component cha quyết định dữ liệu nào được truyền xuống và hành động nào được đưa lên.

Một component có thể được hiểu như một hàm mô tả:

```text
ProductDetails(product, locale) -> UI description
```

Component tree là mô hình tổ chức và composition. Nó chưa nói runtime phải render lại toàn bộ cây, theo dõi từng field hay dùng native view. Các chiến lược cập nhật có thể khác nhau bên dưới cùng một cấu trúc component.

## 4. Virtual-tree reconciliation: tính mô tả mới rồi đối chiếu

Một chiến lược phổ biến là đánh giá lại component hoặc một phần cây giao diện để tạo mô tả mới, sau đó so sánh với mô tả trước. Hệ thống xác định những node hoặc thuộc tính cần thay đổi rồi commit lên UI thực tế.

Ví dụ khái niệm:

```text
State trước: quantity = 1
View trước:  Text("Số lượng: 1")

State sau:   quantity = 2
View sau:    Text("Số lượng: 2")

Reconciliation:
  giữ cấu trúc Text
  cập nhật nội dung từ "Số lượng: 1" thành "Số lượng: 2"
```

Mô hình này có một lợi thế quan trọng: component mô tả kết quả mong muốn; framework chịu trách nhiệm so sánh và đồng bộ. Người viết không phải tự nhớ node cũ đang có nội dung gì.

### Đặc điểm

- Dễ tổ chức giao diện theo component và cây lồng nhau.
- Có thể đánh giá lại component khi state hoặc props thay đổi.
- Runtime dùng quy tắc nhận diện node, kiểu node, vị trí và key để quyết định giữ, tạo, di chuyển hoặc loại bỏ phần tử.
- Việc render mô tả mới không nhất thiết đồng nghĩa mọi node DOM đều bị tạo lại; reconciliation có thể giữ node phù hợp và chỉ commit thay đổi cần thiết.

### Đánh đổi

Nếu phạm vi render quá rộng hoặc cây quá lớn, việc tạo và đối chiếu mô tả có thể tốn chi phí. Key không ổn định làm hệ thống khó nhận diện danh tính phần tử trong danh sách. Việc tối ưu thường dựa vào ranh giới component, memoization, cấu trúc state và profiler.

Virtual tree là một chiến lược cập nhật, không phải định nghĩa duy nhất của UI khai báo. Một số framework không cần virtual DOM nhưng vẫn khai báo giao diện theo state.

## 5. Fine-grained reactivity: theo dõi đồ thị phụ thuộc

Một mô hình khác theo dõi quan hệ phụ thuộc giữa dữ liệu và phần UI sử dụng dữ liệu đó. Khi một giá trị thay đổi, hệ thống đánh dấu hoặc chạy lại những phần phụ thuộc trực tiếp.

Ví dụ, một màn hình có ba vùng:

```text
price ───────> PriceLabel
quantity ────> QuantityInput
price ──┐
        ├────> TotalLabel
quantity┘
```

Nếu `quantity` đổi, `QuantityInput` và `TotalLabel` cần cập nhật. `PriceLabel` không phụ thuộc `quantity`, nên không cần tính lại chỉ vì số lượng đổi.

Một API reactive giả định có thể diễn đạt:

```javascript
const price = signal(120_000);
const quantity = signal(2);
const total = computed(() => price.value * quantity.value);

effect(() => {
  totalLabel.textContent = formatMoney(total.value);
});
```

`signal`, `computed` và `effect` ở đây là tên giả định để minh họa mô hình, không gắn với API của một thư viện cụ thể. `total` phụ thuộc `price` và `quantity`; khi một trong hai đổi, biểu thức được tính lại và effect đồng bộ nhãn tổng tiền.

### Đặc điểm

- Theo dõi dependency ở mức giá trị hoặc biểu thức.
- Có thể cập nhật phạm vi nhỏ mà không cần đánh giá lại một component lớn.
- Derived value được tính từ các signal nguồn.
- Runtime thường phải quản lý dependency graph, thứ tự cập nhật và tránh vòng lặp phản hồi.

### Đánh đổi

Khi dependency được theo dõi tự động, luồng cập nhật có thể khó thấy nếu code tạo phụ thuộc động hoặc effect có nhiều tác dụng phụ. Một effect ghi lại giá trị mà nó cũng đọc có thể tạo vòng lặp. Việc dọn dẹp subscription và xử lý dependency biến mất cũng cần quy tắc rõ.

Fine-grained reactivity mô tả cách hệ thống biết điều gì cần cập nhật. Nó có thể kết hợp với component tree; không nhất thiết thay thế component composition.

## 6. Compiled templates: compiler phân tích trước cấu trúc UI

Một số mô hình dựa nhiều vào compiler. Template được phân tích ở thời điểm build; compiler có thể xác định node tĩnh, biểu thức động và dependency, sau đó sinh mã cập nhật tương ứng.

Ví dụ template khái niệm:

```html
<section>
  <h2>Giỏ hàng</h2>
  <p>Xin chào, {{ customerName }}</p>
  <p>Tổng tiền: {{ total }}</p>
</section>
```

Compiler có thể nhận ra `<section>` và `<h2>` là cấu trúc tĩnh, còn hai biểu thức cần cập nhật khi dữ liệu tương ứng đổi. Runtime không nhất thiết phải tạo lại một cây mô tả hoàn chỉnh mỗi lần; nó có thể chạy các đoạn mã đã được sinh để cập nhật text node.

### Đặc điểm

- Có thể phân tích cấu trúc và dependency trước khi ứng dụng chạy.
- Có thể sinh mã chuyên biệt cho các binding động.
- Có thể giảm công việc runtime vì một phần quyết định đã được thực hiện ở build time.
- Có thể phát hiện một số lỗi template sớm hơn.

### Đánh đổi

Build pipeline phức tạp hơn và một số lỗi chỉ xuất hiện ở runtime khi dữ liệu thực tế được đưa vào. Template động hoặc cấu trúc thay đổi mạnh có thể hạn chế tối ưu tĩnh. Compiler cần giữ đúng semantics khi sinh mã; tối ưu build-time sai có thể tạo lỗi khó truy vết.

Compiled template là một chiến lược triển khai. Một framework có compiler vẫn có thể dùng component tree, reactive dependency graph hoặc cả hai.

## 7. Widget tree và render tree: mô tả UI qua các lớp đối tượng

Trên nền tảng không dùng DOM, giao diện có thể được mô tả bằng cây widget hoặc view. Một widget thường là mô tả bất biến về cấu trúc và thuộc tính; framework duy trì các đối tượng runtime khác để quản lý danh tính, layout, tương tác và vẽ.

Có thể hình dung các lớp:

```text
Application state
       |
       v
Widget / View description
       |
       v
Element / retained runtime tree
       |
       v
Layout and render objects
       |
       v
Native surface / GPU / screen
```

Các tên lớp cụ thể phụ thuộc nền tảng. Điểm quan trọng là cây mô tả có thể được tạo mới mà các đối tượng runtime phù hợp vẫn được giữ lại dựa trên identity và cấu trúc. Khi state đổi, framework so sánh mô tả mới với phần tử đang tồn tại, cập nhật các thuộc tính cần thiết rồi tính layout và vẽ lại vùng liên quan.

Mô hình widget tree thường làm cho cấu trúc UI và composition dễ đọc. Tuy nhiên, không nên đồng nhất widget, element và render object; chúng có vòng đời và trách nhiệm khác nhau. Widget có thể chỉ là cấu hình bất biến, còn element hoặc render object mới giữ trạng thái runtime.

## 8. Data binding: quan hệ giữa model và view

Data binding mô tả cách giá trị trong model được phản ánh vào giao diện và cách tương tác của người dùng trở lại model.

### One-way binding

Một chiều dữ liệu thường đi từ state/model đến view:

```text
Model / State ───────> View
       ^                  |
       |                  |
       +---- Event -------+
```

Người dùng tương tác tạo event; handler hoặc action cập nhật model. View nhận state mới và được đồng bộ. Luồng dữ liệu một chiều làm rõ nguồn sự thật và dễ lần theo hơn khi nhiều component cùng hiển thị một giá trị.

### Two-way binding

Hai chiều binding cho phép thay đổi ở view cập nhật model, đồng thời thay đổi model cập nhật view:

```text
Model <──────────────> View
```

Ví dụ, nội dung input được bind với `searchText`; người dùng nhập thì model đổi, còn model được cập nhật từ nguồn khác thì input cũng đổi.

Two-way binding tiện cho form đơn giản, nhưng có thể làm mờ nơi dữ liệu được sửa nếu nhiều component cùng bind vào một model. Cần biết event nào đã thay đổi giá trị, validation diễn ra ở đâu và cách xử lý khi hai nguồn cập nhật gần như đồng thời.

Hai chiều binding không tự động có nghĩa là thiếu tính khai báo. Đây vẫn là một cách mô tả quan hệ giữa view và model. Điều quan trọng là hợp đồng cập nhật phải rõ và không tạo nhiều nguồn sự thật cạnh tranh.

## 9. Constraint-based layout: khai báo quan hệ bố cục

Không chỉ nội dung, vị trí và kích thước phần tử cũng có thể được mô tả bằng ràng buộc. Thay vì đặt tọa độ cố định cho từng phần tử, người viết khai báo quan hệ như:

- Mép trái của nút bằng mép trái của form.
- Chiều rộng trường nhập bằng chiều rộng vùng nội dung.
- Hai nút nằm cùng hàng và có khoảng cách tối thiểu.
- Nội dung có thể co lại nhưng không nhỏ hơn giới hạn đọc được.
- Hình ảnh giữ tỷ lệ và nằm trong vùng chứa.

Ví dụ constraint khái niệm:

```text
form.leading = parent.leading + 16
form.trailing = parent.trailing - 16
submitButton.top = emailField.bottom + 12
submitButton.width >= 120
submitButton.centerX = form.centerX
```

Layout engine giải các quan hệ để tính frame thực tế dựa trên kích thước màn hình, nội dung, font và các giới hạn. Đây là dạng khai báo vì người viết nêu các quan hệ cần đúng, còn engine tính tọa độ.

Constraint-based layout có thể kết hợp với component tree hoặc template. Nó giải bài toán bố cục, không thay thế mô hình state và event. Một UI có thể dùng component tree để tổ chức nội dung, reactive state để cập nhật dữ liệu và constraint solver để tính vị trí.

## 10. State ownership: ai có quyền quyết định giá trị?

Các mô hình UI khác nhau có thể dùng cùng một nguyên tắc: mỗi state cần có nguồn có thẩm quyền rõ ràng.

Một số loại state thường gặp:

- **Local state:** chỉ một component hoặc vùng UI cần dùng, ví dụ trạng thái mở/đóng menu.
- **Shared state:** nhiều component cần cùng đọc hoặc cập nhật, ví dụ giỏ hàng.
- **Derived state:** được tính từ state khác, ví dụ tổng tiền hoặc số dòng đang lọc.
- **Server state:** dữ liệu do dịch vụ bên ngoài sở hữu, ví dụ danh sách đơn hàng.
- **URL state:** trạng thái cần có thể chia sẻ hoặc khôi phục qua đường dẫn, ví dụ bộ lọc và trang hiện tại.
- **Form draft:** dữ liệu người dùng đang chỉnh sửa nhưng chưa lưu vào hệ thống.

Nếu một giá trị vừa được giữ trong component, vừa trong store, vừa trong URL mà không có quy tắc đồng bộ, các nguồn có thể lệch nhau. Hãy quyết định nguồn chính và xác định cách các bản chiếu khác được cập nhật.

Ví dụ, bộ lọc sản phẩm có thể dùng URL làm nguồn có thể chia sẻ. Component đọc query parameter để tạo filter state; khi người dùng đổi bộ lọc, ứng dụng cập nhật URL. Dữ liệu sản phẩm được truy vấn theo filter đó, còn trạng thái mở panel lọc có thể chỉ là local state.

## 11. Luồng sự kiện và cập nhật state

Giao diện khai báo vẫn cần xử lý tương tác. Khác biệt là event thường diễn đạt ý định hoặc action, sau đó state được cập nhật theo một quy tắc rõ ràng.

```text
Click "Add to cart"
        |
        v
Dispatch(AddItem(productId))
        |
        v
State transition / reducer / store action
        |
        v
New cart state
        |
        v
View description is recalculated
```

Mô hình action/reducer là một cách tổ chức luồng cập nhật, không phải yêu cầu bắt buộc của mọi framework. Nó hữu ích khi state có nhiều chuyển đổi hoặc cần ghi lại lịch sử. Với state nhỏ, setter trực tiếp có thể đủ.

Một transition tốt có thể được mô tả như:

\[
State_{next} = reduce(State_{current}, Action)
\]

Hàm reducer nên xác định rõ cách state đổi theo action. Tách transition khỏi view giúp kiểm thử quy tắc nghiệp vụ mà không cần render giao diện.

## 12. Lifecycle và side effects là phần bổ sung cho mô tả UI

UI description thường cần tương tác với hệ thống bên ngoài như network, timer, media, observer hoặc native API. Các hệ thống khai báo cung cấp hook, effect, lifecycle callback hoặc cơ chế subscription để đồng bộ những tài nguyên này.

Một vòng đời khái quát:

1. Component hoặc view được tạo từ state/props.
2. Hệ thống gắn nó vào cây runtime và nền tảng hiển thị.
3. Tài nguyên bên ngoài được thiết lập khi cần.
4. Khi dependency đổi, tài nguyên cũ được dọn và tài nguyên mới được thiết lập.
5. Khi component bị loại bỏ, subscription, listener hoặc connection được giải phóng.

Không phải mọi framework chạy effect ở cùng thời điểm. Có hệ thống tách render và commit; có hệ thống dùng lifecycle hook; có hệ thống dùng subscription tự động. Cần đọc hợp đồng cụ thể để biết lúc nào có thể truy cập DOM/native view và khi nào phải cleanup.

Một nguyên tắc xuyên suốt là không tạo tác dụng phụ không kiểm soát trong quá trình tính mô tả UI. Render hoặc computed expression nên càng thuần càng tốt; hành động bên ngoài cần có vòng đời và cơ chế cleanup.

## 13. Identity và key: giữ đúng trạng thái cho đúng phần tử

Khi danh sách thay đổi, runtime cần biết phần tử mới tương ứng với phần tử cũ nào. Nếu chỉ dựa vào vị trí, việc thêm, xóa hoặc sắp xếp có thể khiến state nội bộ gắn nhầm đối tượng.

Ví dụ danh sách trước:

```text
[A, B, C]
```

Sau khi xóa A:

```text
[B, C]
```

Nếu identity chỉ dựa trên index, phần tử ở vị trí 0 có thể được xem là cùng một instance dù dữ liệu đã chuyển từ A sang B. Stable key hoặc định danh tương đương giúp runtime giữ state, focus và resource gắn với đúng item.

Identity không chỉ quan trọng với list. Nó còn ảnh hưởng đến component thay thế, navigation, animation, form field và resource native. Một key cần ổn định trong phạm vi mà runtime dùng để đối chiếu; tạo key ngẫu nhiên ở mỗi lần render làm mất khả năng nhận diện.

## 14. Mô hình cập nhật không quyết định chính sách nghiệp vụ

Framework có thể giúp đồng bộ giao diện, nhưng không tự quyết định mọi quy tắc của ứng dụng. Ví dụ, khi người dùng nhấn “Lưu”, UI có thể chuyển sang trạng thái loading. Nhưng ứng dụng vẫn cần xác định:

- Có validate dữ liệu trước khi gửi không?
- Có cho phép gửi nhiều lần không?
- Khi request lỗi, draft có được giữ lại không?
- Nếu server trả về dữ liệu chuẩn hóa, state nào được cập nhật?
- Khi người dùng rời màn hình giữa lúc lưu, request có bị hủy không?

Những câu hỏi này thuộc state transition, nghiệp vụ và quản lý tác vụ bất đồng bộ. Không nên nhầm việc framework render đúng với việc ứng dụng đã xử lý đúng quy tắc.

Một mô hình trạng thái rõ có thể dùng:

```text
FormState =
    Editing(draft)
  | Submitting(draft, requestId)
  | Saved(serverValue)
  | Failed(draft, error)
```

Mô hình này làm rõ dữ liệu nào được giữ trong lúc gửi, trạng thái nào cho phép chỉnh sửa và lỗi quay về đâu. Có thể biểu diễn bằng union type, state machine hoặc cơ chế tương đương trong framework.

## 15. SSR, hydration và UI trên nhiều nền tảng

Một số mô hình khai báo có thể tạo giao diện ban đầu ở máy chủ (server-side rendering, SSR), gửi HTML cho trình duyệt rồi gắn hành vi tương tác ở phía client. Hydration kết nối cây runtime phía client với markup đã được tạo trước đó.

Điều này đặt ra yêu cầu: lần render ban đầu ở server và client cần tương thích. Nếu chúng phụ thuộc thời gian hiện tại, random value, dữ liệu chưa đồng bộ hoặc môi trường khác nhau, markup có thể không khớp và gây hydration warning hoặc phải render lại.

Trên mobile hoặc desktop, mô tả UI có thể được chuyển thành native view hoặc render surface thay vì DOM. Một component khai báo không nhất thiết có một node HTML tương ứng. Điều quan trọng là framework có mapping rõ từ mô tả đến nền tảng hiển thị và quản lý lifecycle/identity của đối tượng runtime.

SSR/hydration và native rendering là đặc tính triển khai của từng hệ thống. Chúng không thay đổi nguyên tắc rằng mô tả UI được suy ra từ state và cần đồng bộ với môi trường hiển thị.

## 16. So sánh các mô hình theo cùng một bộ tiêu chí

| Mô hình | Đơn vị mô tả chính | Cách phát hiện thay đổi | Phạm vi cập nhật thường gặp | Điểm cần quan tâm |
|---|---|---|---|---|
| Component tree | Component và quan hệ cha-con | Props/state của component đổi | Component hoặc nhánh cây liên quan | Ranh giới component, state ownership |
| Virtual-tree reconciliation | Cây mô tả UI | Tạo cây mới rồi đối chiếu cây trước | Các node khác biệt theo quy tắc diff | Render cost, identity, key |
| Fine-grained reactivity | Signal, computed value, dependency | Theo dõi đọc/ghi hoặc dependency graph | Biểu thức/node phụ thuộc trực tiếp | Vòng lặp effect, cleanup, dependency động |
| Compiled template | Template và binding | Compiler sinh mã cập nhật cho biểu thức động | Các binding được đánh dấu thay đổi | Build complexity, dynamic structure, source mapping |
| Widget/render tree | Widget hoặc view description | Đối chiếu mô tả với đối tượng runtime | Element/render object phù hợp | Identity, layout, native lifecycle |
| Constraint-based layout | Quan hệ hình học và giới hạn | Constraint hoặc kích thước đầu vào đổi | Phần bố cục phụ thuộc | Ràng buộc xung đột, ưu tiên, chi phí solver |
| Data binding | Quan hệ model-view | Model hoặc view phát sinh thay đổi | Binding tương ứng | Một chiều/hai chiều, nguồn sự thật, feedback loop |

Các hàng trong bảng không hoàn toàn loại trừ nhau. Một hệ thống có thể dùng component tree để tổ chức code, compiled template để sinh mã, fine-grained reactivity để phát hiện dependency và constraint layout để tính vị trí. Bảng giúp phân biệt khía cạnh, không phải danh sách các framework riêng biệt.

## 17. Cùng một yêu cầu có thể được mô tả theo nhiều mô hình

Giả sử màn hình hiển thị tổng tiền từ `price` và `quantity`.

### Mô tả theo component

```text
CartSummary(price, quantity):
    render Text("Total: " + price * quantity)
```

Component nhận hai đầu vào và tạo mô tả text.

### Mô tả theo reactive dependency

```text
total = computed(price * quantity)
Text binds to total
```

Text phụ thuộc vào giá trị computed; khi price hoặc quantity đổi, total được tính lại.

### Mô tả theo template

```html
<span>Total: {{ price * quantity }}</span>
```

Compiler/runtime nhận biết biểu thức động và cập nhật text tương ứng.

### Mô tả theo widget

```text
TextWidget(value = formatMoney(price * quantity))
```

Widget mô tả thuộc tính text. Framework đối chiếu widget mới với phần tử runtime đang tồn tại.

Các cách trên thể hiện cùng một quan hệ dữ liệu-giao diện nhưng có thể có chi phí và vòng đời khác nhau. Không thể kết luận cách nào tốt hơn chỉ từ độ ngắn của cú pháp.

## 18. Đánh đổi về hiệu năng và khả năng dự đoán

Khi chọn hoặc đánh giá mô hình, cần xem cả công việc tính toán lẫn chi phí cập nhật nền tảng hiển thị:

- **Chi phí tính mô tả:** cần render lại component, chạy template hay đánh giá computed expression bao nhiêu lần?
- **Độ chi tiết dependency:** runtime có biết chính xác vùng nào phụ thuộc giá trị đổi không?
- **Chi phí diff/commit:** việc so sánh và cập nhật node có lớn hơn chi phí tính lại không?
- **Memory overhead:** có giữ nhiều cây, dependency graph hoặc đối tượng runtime không?
- **Scheduling:** cập nhật được gom nhóm, ưu tiên hoặc hoãn thế nào?
- **Layout/paint:** thay đổi có làm tính lại layout, rasterize hoặc vẽ lại nhiều vùng không?
- **Debuggability:** có thể truy ra state nào làm vùng UI đổi không?

Fine-grained update không phải lúc nào cũng nhanh hơn. Dependency tracking có chi phí và có thể phức tạp khi graph thay đổi liên tục. Virtual-tree diff có thể hiệu quả nếu cây nhỏ và cấu trúc ổn định. Compiler có thể giảm công việc runtime nhưng tăng độ phức tạp build. Widget tree có thể tách rõ cấu hình với đối tượng render nhưng vẫn phải tính layout và vẽ.

Đánh giá hiệu năng cần dựa trên workload thật: kích thước cây, tần suất thay đổi, số binding, độ phức tạp layout, thiết bị mục tiêu và hành vi người dùng.

## 19. Đánh đổi về kiến trúc và trải nghiệm phát triển

Ngoài tốc độ, các mô hình khác nhau ở độ dễ hiểu và kiểm soát:

| Tiêu chí | Câu hỏi nên đặt ra |
|---|---|
| Readability | Người đọc có nhìn ra cấu trúc UI và nguồn dữ liệu không? |
| State ownership | Có biết ai sở hữu và được phép thay đổi từng state không? |
| Predictability | Cùng state/props có tạo cùng UI description không? |
| Debugging | Có trace được chuỗi event → state → view không? |
| Interop | Có tích hợp được thư viện DOM/native/canvas không? |
| Lifecycle | Resource được tạo và dọn dẹp ở thời điểm nào? |
| Testing | Có kiểm thử logic độc lập với renderer không? |
| Platform reach | Cùng mô hình có chạy trên web, mobile và desktop không? |
| Tooling | Compiler, inspector, profiler và accessibility tooling hỗ trợ đến đâu? |

Một mô hình rất linh hoạt có thể làm luồng dữ liệu khó lần theo. Một mô hình nhiều quy ước có thể giúp code nhất quán nhưng đòi hỏi người dùng học lifecycle và cách tổ chức state. Hãy đánh giá theo yêu cầu ứng dụng và năng lực nhóm, không chỉ theo cú pháp demo.

## 20. Kiểm thử các mô hình UI khai báo

Kiểm thử nên phân tầng theo trách nhiệm:

1. **State transition:** cùng state và action tạo ra state mới đúng quy tắc.
2. **Derived values:** computed value hoặc selector trả kết quả đúng khi dependency thay đổi.
3. **View description:** dữ liệu đầu vào tạo đúng component/template/widget structure.
4. **Binding:** thay đổi model được phản ánh vào view; nếu two-way binding được dùng, thay đổi view cập nhật model đúng.
5. **Identity:** thêm, xóa, sắp xếp danh sách không làm state/focus gắn nhầm item.
6. **Lifecycle/effects:** subscription, timer, listener và connection được cleanup khi dependency đổi hoặc component bị loại bỏ.
7. **Layout:** các constraint không xung đột và giao diện hoạt động ở kích thước màn hình đại diện.
8. **Integration:** hành vi thực tế trên DOM/native renderer đáp ứng yêu cầu người dùng và accessibility.

Không nên chỉ kiểm tra số lần render hoặc số node được tạo nếu đó không phải hợp đồng công khai của hệ thống. Test nên xác nhận hành vi và đầu ra quan sát được, còn benchmark mới đo các chi tiết hiệu năng.

## 21. Cách chọn mô hình phù hợp

Một số hướng cân nhắc:

- Nếu giao diện có cấu trúc component rõ, nhóm cần composition và hệ sinh thái lớn, component tree là nền tảng tổ chức dễ tiếp cận.
- Nếu nhiều vùng UI phụ thuộc trực tiếp vào các giá trị nhỏ và cần cập nhật chính xác, fine-grained reactivity có thể phù hợp.
- Nếu template có cấu trúc tĩnh và cần tối ưu build-time, compiled template có thể giảm công việc runtime.
- Nếu nền tảng cần native widget hoặc render surface, widget/render tree có thể là mô hình phù hợp hơn DOM.
- Nếu yêu cầu bố cục phụ thuộc nhiều quan hệ hình học và kích thước linh hoạt, constraint-based layout giải quyết đúng loại bài toán.
- Nếu form cần đồng bộ model-view đơn giản, data binding có thể giảm boilerplate; với state dùng chung phức tạp, cần quy định rõ nguồn sự thật.

Trong thực tế, thường không phải chọn duy nhất một mô hình. Một ứng dụng có thể dùng component tree để tổ chức, state machine để quản lý chuyển trạng thái, reactive store để chia sẻ dữ liệu, compiled template để sinh view và constraint engine để tính layout.

## 22. Những câu hỏi để đọc một hệ thống UI mà không phụ thuộc framework

Khi tiếp cận một hệ thống mới, hãy hỏi:

1. Mô tả giao diện được tổ chức bằng component, template, widget hay cấu trúc nào khác?
2. State và props được sở hữu ở đâu? Nguồn sự thật cho từng dữ liệu là gì?
3. Runtime phát hiện thay đổi bằng cách render lại, dependency tracking, compiler-generated update hay cách khác?
4. Đơn vị cập nhật nhỏ nhất là component, binding, node hay render object?
5. Danh tính phần tử được giữ bằng key, identity hay cơ chế nào?
6. Model và view đồng bộ một chiều hay hai chiều?
7. Layout được mô tả bằng flow, flex, grid hay constraint?
8. Side effect và tài nguyên bên ngoài được quản lý qua lifecycle nào?
9. Có thể kiểm thử state transition và view description mà không cần renderer không?
10. Công cụ nào giúp quan sát dependency, render, layout và accessibility?

Đối chiếu các mô hình UI khai báo ở cấp framework-agnostic giúp nhìn rõ điều gì là nguyên tắc chung và điều gì chỉ là chiến lược triển khai. Component tree, reactive graph, compiled template, widget tree, data binding và constraint layout giải quyết những khía cạnh khác nhau của việc mô tả và duy trì giao diện. Khi phân biệt mô hình mô tả, mô hình cập nhật và mô hình hiển thị, ta có thể đọc một framework mới nhanh hơn, đánh giá đánh đổi chính xác hơn và chọn cách tổ chức phù hợp với dữ liệu, nền tảng cùng yêu cầu vận hành của ứng dụng.
