# Ràng buộc dữ liệu một chiều hoặc hai chiều

Trong giao diện khai báo, người phát triển mô tả giao diện cần hiển thị theo trạng thái dữ liệu và quy tắc tương tác. Data binding (*ràng buộc dữ liệu*) kết nối dữ liệu của ứng dụng với thuộc tính hoặc nội dung của thành phần giao diện. Khi dữ liệu thay đổi, giao diện có thể được cập nhật; khi người dùng tương tác, ứng dụng có thể nhận sự kiện và cập nhật dữ liệu.

Hai cách tổ chức phổ biến là **binding một chiều** và **binding hai chiều**. Binding một chiều xác định một hướng truyền dữ liệu cho mỗi liên kết. Binding hai chiều giữ giá trị ở giao diện và mô hình dữ liệu đồng bộ thông qua các cơ chế cập nhật theo cả hai hướng.

Điều quan trọng là hiểu rõ hướng truyền dữ liệu, nơi sở hữu trạng thái và thời điểm cập nhật. Nếu không, một giao diện có thể hiển thị dữ liệu cũ, ghi đè thay đổi của người dùng hoặc tạo vòng lặp cập nhật khó chẩn đoán.

## 1. Data binding kết nối những thành phần nào?

Một giao diện thường có ít nhất hai phía:

- **Model/state:** dữ liệu và trạng thái mà ứng dụng quản lý, ví dụ tên người dùng, số lượng sản phẩm hoặc lựa chọn bộ lọc.
- **View:** thành phần giao diện hiển thị dữ liệu và nhận tương tác, ví dụ văn bản, ô nhập, checkbox hoặc danh sách.

Binding xác định mối quan hệ giữa chúng. Ví dụ, thuộc tính `value` của ô nhập có thể phản ánh `state.name`; nội dung nhãn có thể phản ánh `state.total`; một sự kiện nhập liệu có thể yêu cầu ứng dụng cập nhật `state.name`.

```text
Model / State  <---- data binding ---->  View
  name = "An"                            input value = "An"
```

Mũi tên hai đầu trong hình chỉ mối quan hệ có thể được đồng bộ theo cả hai hướng. Nó chưa nói rằng framework tự động lưu dữ liệu lên máy chủ hoặc mọi thay đổi đều được truyền đến mọi thành phần trong ứng dụng.

### 1.1. Binding không phải là lưu trữ dữ liệu

Nếu người dùng nhập tên mới và mô hình trong bộ nhớ được cập nhật, điều đó không tự động có nghĩa tên đã được lưu vào database. Việc lưu bền vững thường cần một hành động riêng như submit form, gọi API hoặc gửi mutation.

Nên phân biệt ba luồng:

1. **View binding:** cập nhật thuộc tính giao diện từ trạng thái và nhận tương tác từ người dùng.
2. **Application state update:** cập nhật trạng thái trong ứng dụng theo quy tắc nghiệp vụ.
3. **Persistence/synchronization:** gửi thay đổi đến server hoặc nơi lưu trữ và xử lý kết quả.

Binding hai chiều thường chỉ giải quyết phần thứ nhất và một phần phần thứ hai. Nó không thay thế giao thức lưu dữ liệu, xác thực phía máy chủ hay xử lý xung đột giữa nhiều người dùng.

## 2. Binding một chiều là gì?

Binding một chiều (*one-way data binding*) thiết lập một hướng truyền dữ liệu cho một liên kết. Trường hợp thường gặp là dữ liệu đi từ model sang view:

```text
Model / State  --------->  View
       name                input value
```

Khi `state.name` thay đổi, framework cập nhật giá trị hiển thị tương ứng. Nếu người dùng nhập dữ liệu vào ô nhập, sự kiện tương tác được xử lý riêng và ứng dụng chủ động cập nhật state.

Vì vậy, một ứng dụng có thể dùng binding một chiều cho hiển thị nhưng vẫn cho phép người dùng chỉnh sửa dữ liệu thông qua event handler. “Một chiều” không có nghĩa giao diện không thể gửi sự kiện lên ứng dụng; nó có nghĩa giá trị không tự động đồng bộ hai chiều qua cùng một binding.

### 2.1. Ví dụ hiển thị dữ liệu

Giả sử state chứa tên người dùng:

```js
const state = {
  name: "An"
};
```

Giao diện có thể hiển thị:

```html
<p>Xin chào, An</p>
```

Trong framework khai báo, phần hiển thị thường được viết theo biểu thức tham chiếu state, chẳng hạn:

```jsx
<p>Xin chào, {state.name}</p>
```

Khi state đổi từ `An` thành `Bình`, framework render lại hoặc cập nhật phần DOM liên quan để hiển thị tên mới. View là kết quả của state theo quy tắc binding.

### 2.2. Input một chiều với sự kiện cập nhật riêng

Với ô nhập, có thể truyền giá trị từ state xuống và xử lý sự kiện nhập để cập nhật state:

```jsx
function NameField() {
  const [name, setName] = useState("An");

  return (
    <input
      value={name}
      onChange={(event) => setName(event.target.value)}
    />
  );
}
```

`value` truyền dữ liệu từ state xuống input. `onChange` gửi sự kiện lên component; component quyết định gọi `setName` để cập nhật state. Sau khi state thay đổi, giá trị `value` mới được truyền xuống view.

Đây là luồng dữ liệu một chiều theo mô hình state xuống view, event đi ngược lên để yêu cầu thay đổi state. React thường mô tả cách tổ chức này là luồng dữ liệu một chiều (*unidirectional data flow*), dù input có thể được người dùng chỉnh sửa.

### 2.3. Ưu điểm của binding một chiều

- **Nguồn sự thật rõ ràng:** state của ứng dụng quyết định giá trị giao diện.
- **Dễ theo dõi thay đổi:** muốn biết vì sao view đổi, có thể truy ngược nơi cập nhật state.
- **Dễ kiểm thử:** kiểm tra state đầu vào và view được tạo ra; kiểm tra event handler riêng.
- **Dễ áp dụng quy tắc nghiệp vụ:** mọi thay đổi có thể đi qua action, reducer hoặc hàm cập nhật đã xác định.
- **Giảm cập nhật ngoài ý muốn:** view không tự ghi trực tiếp vào model qua nhiều đường không kiểm soát.

### 2.4. Chi phí của binding một chiều

Với form có nhiều trường, người phát triển có thể phải viết nhiều cặp `value` và event handler. Nếu mọi trường đều có cách chuyển đổi, xác thực và chuẩn hóa giống nhau, mã lặp có thể tăng.

Có thể giảm lặp bằng component dùng lại, helper, form library hoặc một abstraction binding. Dù vậy, cần giữ rõ nơi tiếp nhận thay đổi và quy tắc cập nhật state.

## 3. Binding hai chiều là gì?

Binding hai chiều (*two-way data binding*) liên kết một giá trị trong model với một thuộc tính của view theo cả hai hướng:

```text
             model -> view
Model / State  <---------->  View
             view -> model
```

Khi model đổi, view được cập nhật. Khi người dùng sửa view, framework hoặc cơ chế binding cập nhật model tương ứng. Người phát triển khai báo mối liên kết một lần thay vì viết riêng cả phần truyền giá trị và phần xử lý sự kiện cho từng trường hợp đơn giản.

Ví dụ khái niệm:

```text
bind input.value <-> user.name
```

Nếu `user.name` là `An`, input hiển thị `An`. Người dùng đổi thành `Bình`, binding cập nhật `user.name` thành `Bình`. Nếu một hành động khác đổi `user.name` thành `Chi`, input cũng hiển thị `Chi`.

### 3.1. Ví dụ với Vue

Trong Vue, `v-model` trên input là cú pháp tiện lợi cho việc đồng bộ giá trị và sự kiện cập nhật:

```vue
<script setup>
import { ref } from "vue";

const name = ref("An");
</script>

<template>
  <label>
    Tên:
    <input v-model="name" />
  </label>
  <p>Xin chào, {{ name }}</p>
</template>
```

Khi người dùng nhập, `name` được cập nhật; khi `name` thay đổi từ logic khác, input và đoạn văn bản được cập nhật. Với input văn bản, `v-model` về bản chất kết hợp việc truyền giá trị và lắng nghe sự kiện phù hợp.

### 3.2. Ví dụ với Angular

Angular hỗ trợ cú pháp banana-in-a-box `[(ngModel)]` cho form control theo template-driven forms:

```html
<input [(ngModel)]="user.name" name="name" />
<p>Xin chào, {{ user.name }}</p>
```

Để dùng `ngModel` trong template-driven forms, ứng dụng cần import `FormsModule` trong phạm vi phù hợp. Cú pháp này kết hợp property binding và event binding; về ý nghĩa, giá trị được truyền xuống control và thay đổi từ control được ghi lại vào model.

### 3.3. Binding hai chiều ở component tự tạo

Trong Vue 3, component có thể công bố model bằng prop và event cập nhật:

```vue
<CustomInput v-model="name" />
```

Với component chuẩn Vue 3, cú pháp này tương ứng với việc truyền prop `modelValue` và lắng nghe event `update:modelValue` (trừ khi dùng tên model tùy chỉnh). Component con phát event khi giá trị thay đổi; component cha nhận giá trị mới và cập nhật state.

Điều này cho thấy binding hai chiều ở cấp API thường được triển khai bằng hai cơ chế một chiều có quy ước: prop đi từ cha xuống con, event đi từ con lên cha. Hai chiều là hợp đồng đồng bộ ở mức sử dụng, không nhất thiết là một đường ghi trực tiếp hai đầu vào cùng một biến.

## 4. So sánh một chiều và hai chiều

| Khía cạnh | Binding một chiều | Binding hai chiều |
| --- | --- | --- |
| Hướng dữ liệu | Một hướng trên mỗi liên kết; thường state xuống view | Model và view đồng bộ theo hai hướng |
| Cập nhật từ người dùng | Qua event handler hoặc action riêng | Binding chuyển thay đổi view về model theo quy ước |
| Nguồn sự thật | Thường là state do ứng dụng sở hữu | Cần xác định rõ model nào là nguồn sự thật; view là bản chỉnh sửa được đồng bộ |
| Mã form | Có thể cần khai báo value và handler | Thường ngắn hơn với trường đơn giản |
| Kiểm soát thay đổi | Tập trung ở action/update function | Có thể phân tán nếu quá nhiều binding ghi cùng dữ liệu |
| Truy vết | Thường dễ theo dõi hướng state xuống view | Cần theo dõi cả thay đổi từ model và từ view |
| Trường hợp phù hợp | Hiển thị dữ liệu, state phức tạp, cập nhật cần quy tắc rõ | Form và control có quan hệ giá trị trực tiếp, component tái sử dụng |

Không có lựa chọn đúng cho mọi giao diện. Một ứng dụng có thể dùng binding một chiều cho phần lớn dữ liệu hiển thị, và dùng binding hai chiều có kiểm soát cho các control nhập liệu.

## 5. Nguồn sự thật và quyền sở hữu trạng thái

Khi dữ liệu có thể thay đổi từ nhiều nơi, điều quan trọng nhất là xác định ai sở hữu giá trị chuẩn.

Ví dụ form chỉnh sửa hồ sơ có thể có:

- Dữ liệu ban đầu tải từ server.
- Bản nháp đang được người dùng chỉnh sửa.
- Giá trị đã lưu gần nhất.
- Giá trị mới nhất do server gửi về từ một phiên khác.

Nếu tất cả cùng ghi vào một biến `user`, thay đổi đến sau có thể ghi đè thay đổi chưa lưu của người dùng. Cần tách các vai trò:

```text
Server record
     |
     v
Initial form state
     |
     v
Editable draft <---- input controls
     |
     v
Submit / Save
     |
     v
Server response
```

Binding hai chiều giữa control và `Editable draft` có thể thuận tiện. Nhưng server record không nhất thiết được cập nhật ngay sau mỗi phím bấm. Chỉ khi người dùng lưu hoặc ứng dụng áp dụng quy tắc autosave, dữ liệu mới được gửi đi.

### 5.1. Một nguồn ghi cho mỗi trạng thái

Mỗi giá trị nên có một nơi sở hữu rõ ràng. Nếu một input vừa ghi trực tiếp vào object cha, vừa gọi callback cập nhật store, vừa có watcher ghi ngược giá trị khác, hệ thống có nhiều đường cập nhật cạnh tranh.

Một thiết kế dễ kiểm soát thường:

1. Xác định component hoặc store sở hữu state.
2. Truyền giá trị xuống component con.
3. Nhận thay đổi qua event hoặc model contract.
4. Áp dụng chuẩn hóa và quy tắc nghiệp vụ tại một nơi xác định.
5. Phát state mới để view render lại.

### 5.2. Trạng thái nháp và trạng thái đã xác nhận

Với form dài hoặc thao tác có thể hủy, nên giữ draft riêng. Người dùng có thể sửa, kiểm tra, hoàn tác hoặc hủy mà không làm thay đổi dữ liệu đã lưu.

```js
const savedProfile = {
  displayName: "An"
};

const draftProfile = {
  ...savedProfile
};
```

Các input có thể binding hai chiều vào `draftProfile`. Khi submit thành công, ứng dụng thay `savedProfile` bằng kết quả server trả về. Nếu submit thất bại, draft vẫn được giữ để người dùng sửa tiếp.

## 6. Cập nhật vòng lặp và phản hồi lẫn nhau

Binding hai chiều cần tránh vòng lặp cập nhật (*feedback loop*). Vòng lặp xảy ra khi một thay đổi kích hoạt cập nhật ở phía kia, rồi cập nhật đó lại kích hoạt thay đổi ban đầu.

Ví dụ khái niệm:

```text
Model đổi
   |
   v
View nhận giá trị
   |
   v
Handler ghi lại Model
   |
   v
Model đổi lần nữa
   |
   +------> lặp lại
```

Framework thường có cơ chế batching, so sánh giá trị hoặc phân biệt nguồn cập nhật để hạn chế vòng lặp. Tuy nhiên, watcher, setter hoặc event handler do ứng dụng tự viết vẫn có thể tạo vòng lặp.

### 6.1. Chuẩn hóa giá trị ở đâu?

Giả sử ô nhập nhận mã bưu chính và ứng dụng muốn loại bỏ khoảng trắng ở hai đầu. Nếu watcher của model tự chuẩn hóa rồi ghi ngược vào view, cần bảo đảm thao tác đó không kích hoạt một chuỗi cập nhật vô hạn.

Một cách rõ ràng là chuẩn hóa tại ranh giới cập nhật:

```js
function updatePostalCode(rawValue) {
  postalCode.value = rawValue.trim();
}
```

Nếu người dùng cần thấy chính xác nội dung đang gõ, có thể giữ `rawValue` trong draft và chỉ chuẩn hóa khi blur hoặc submit. Chuẩn hóa ngay mỗi ký tự có thể làm con trỏ nhảy hoặc gây trải nghiệm nhập liệu khó chịu.

### 6.2. Tránh ghi lại cùng một giá trị không cần thiết

Nếu giá trị mới bằng giá trị hiện tại, cập nhật state lặp lại có thể gây render hoặc kích hoạt watcher không cần thiết. Dùng phép so sánh phù hợp với kiểu dữ liệu và framework; với object/array, cần hiểu quy tắc so sánh tham chiếu và cập nhật bất biến.

### 6.3. Bất đồng bộ và phản hồi cũ

Nếu mỗi lần nhập đều gọi API gợi ý, phản hồi có thể về sai thứ tự. Người dùng nhập `ca`, sau đó `cat`; phản hồi cho `cat` có thể về trước, còn phản hồi chậm cho `ca` về sau và ghi đè kết quả mới.

Giải pháp có thể gồm debounce, hủy request cũ bằng `AbortController`, hoặc gắn số thứ tự phiên bản cho mỗi yêu cầu và chỉ nhận phản hồi mới nhất. Binding chỉ đồng bộ state với view; nó không tự giải quyết thứ tự phản hồi bất đồng bộ.

## 7. Binding trong form: giá trị, kiểu dữ liệu và validation

Form là nơi binding hai chiều thường hữu ích, nhưng mỗi loại control có quy tắc riêng.

### 7.1. Text input

Giá trị nhập thường là chuỗi. Nếu model mong đợi số nguyên, cần chuyển đổi có kiểm soát:

```js
const quantityText = ref("1");

const quantity = computed(() => {
  const value = Number(quantityText.value);
  return Number.isInteger(value) && value >= 1 ? value : null;
});
```

Giữ chuỗi thô có thể cần thiết khi người dùng đang nhập một giá trị chưa hoàn chỉnh như `-`, `1.` hoặc chuỗi rỗng. Không phải mọi trạng thái trung gian đều có thể chuyển thành số hợp lệ.

### 7.2. Checkbox và radio

Checkbox thường liên kết với Boolean hoặc tập lựa chọn; radio thường chọn một giá trị trong một nhóm. Framework có thể dùng thuộc tính `checked` và sự kiện `change` thay vì `value` và `input`.

```vue
<input type="checkbox" v-model="acceptedTerms" />
<input type="radio" value="email" v-model="contactMethod" />
<input type="radio" value="sms" v-model="contactMethod" />
```

Ở đây `acceptedTerms` biểu diễn trạng thái đồng ý, còn `contactMethod` nhận một trong các giá trị `email` hoặc `sms`.

### 7.3. Select và danh sách lựa chọn

```vue
<select v-model="selectedRegion">
  <option disabled value="">Chọn khu vực</option>
  <option value="north">Miền Bắc</option>
  <option value="central">Miền Trung</option>
  <option value="south">Miền Nam</option>
</select>
```

Giá trị model phải khớp với kiểu và giá trị của option. Nếu option đại diện object, cần hiểu framework so sánh theo tham chiếu hay theo giá trị; tải lại danh sách có thể tạo object mới và làm lựa chọn không còn khớp nếu không có khóa ổn định.

### 7.4. Validation không nên phụ thuộc vào binding hai chiều

Binding cập nhật dữ liệu; validation xác định dữ liệu có đáp ứng quy tắc hay không. Hai trách nhiệm này có thể phối hợp nhưng không nên nhập làm một.

Ví dụ, input cập nhật `emailDraft`; validator kiểm tra định dạng và hiển thị lỗi; khi submit, server vẫn phải xác thực lại. Một giá trị được binding thành công không đồng nghĩa giá trị đó hợp lệ.

Nên xác định thời điểm validation:

- Khi nhập (*on input*): phản hồi nhanh nhưng có thể báo lỗi khi người dùng chưa nhập xong.
- Khi rời trường (*on blur*): ít gây gián đoạn hơn.
- Khi submit: phù hợp để kiểm tra toàn bộ form trước khi lưu.
- Sau phản hồi server: hiển thị lỗi nghiệp vụ hoặc xung đột dữ liệu.

## 8. Binding một chiều và hai chiều trong các framework

Các framework có cú pháp khác nhau, nhưng có thể quy về hai ý tưởng: truyền dữ liệu xuống view và gửi thay đổi trở lại state.

| Framework | Một chiều / truyền giá trị | Cơ chế nhận thay đổi hoặc binding hai chiều |
| --- | --- | --- |
| React | `value={name}` hoặc `{name}` | `onChange` gọi setter; thường giữ mô hình state xuống, event lên. |
| Vue | `:value="name"` | `v-model` kết hợp giá trị và sự kiện cập nhật. |
| Angular | `[value]="name"` | `(input)` xử lý event; `[(ngModel)]` là cú pháp binding hai chiều cho forms. |
| Svelte | `{name}` hoặc `value={name}` | `bind:value={name}` cho binding hai chiều với control phù hợp. |

### 8.1. React: state xuống, event lên

```jsx
function SearchBox() {
  const [query, setQuery] = useState("");

  return (
    <input
      value={query}
      onChange={(event) => setQuery(event.target.value)}
      placeholder="Tìm kiếm"
    />
  );
}
```

React không dùng cú pháp `v-model` tích hợp tương tự Vue. Component kiểm soát giá trị bằng state và event handler. Đây là ví dụ điển hình của luồng dữ liệu một chiều dù người dùng có thể nhập và thay đổi state.

### 8.2. Vue: `v-model`

```vue
<input v-model="query" />
```

Với component tự tạo trong Vue 3, `v-model` dùng prop `modelValue` và event `update:modelValue` theo quy ước mặc định. Có thể tùy chỉnh tên model khi component cần nhiều giá trị binding.

### 8.3. Angular: property, event và banana-in-a-box

```html
<input [value]="name" (input)="name = $any($event.target).value" />
```

Đây là hai binding riêng: property đi xuống, event đi lên. Với template-driven forms, có thể dùng:

```html
<input [(ngModel)]="name" name="name" />
```

### 8.4. Svelte: `bind:value`

```svelte
<script>
  let name = "An";
</script>

<input bind:value={name} />
<p>Xin chào, {name}</p>
```

Khi input thay đổi, biến `name` được cập nhật; khi biến đổi, giá trị input cũng được cập nhật theo binding.

Không nên chỉ dựa vào cú pháp để kết luận toàn bộ mô hình state của framework. Cần hiểu component nào sở hữu giá trị, cách event được phát và cách framework xử lý cập nhật.

## 9. Binding ở component cha và con

Component con thường nhận dữ liệu qua props. Nếu component con cần yêu cầu thay đổi, nó phát event hoặc dùng một hợp đồng model được framework hỗ trợ.

Mô hình một chiều rõ ràng:

```text
Parent state
    |
    | prop: value
    v
Child component
    |
    | event: update(value)
    v
Parent handler -> update Parent state
```

Trong mô hình này, component cha sở hữu state. Component con hiển thị giá trị và báo thay đổi; cha quyết định có chấp nhận và cập nhật hay không.

### 9.1. Không sửa trực tiếp prop

Nếu component con sửa trực tiếp object hoặc prop mà cha truyền xuống, cha có thể không biết thay đổi đã xảy ra hoặc state trở nên khó truy vết. Nên dùng event/model contract để yêu cầu cập nhật.

Một số framework có thể cho phép binding hai chiều qua component, nhưng cần công khai rõ prop nào được đồng bộ và event nào được phát. Hợp đồng tường minh giúp component dễ tái sử dụng.

### 9.2. Component con có thể giữ draft nội bộ

Với control phức tạp, component con có thể giữ trạng thái nhập tạm thời rồi phát giá trị đã hoàn chỉnh khi commit hoặc blur. Cách này hữu ích cho date picker, combobox, editor nhiều dòng hoặc trường cần parse giá trị.

Khi đó cần xác định rõ:

- Giá trị prop mới từ cha có ghi đè draft đang nhập không?
- Khi nào component phát cập nhật?
- Khi người dùng hủy, draft được khôi phục từ giá trị nào?
- Khi component unmount, có cần commit hoặc bỏ draft không?

## 10. Các vấn đề thường gặp khi dùng binding hai chiều

### 10.1. Nhiều nơi cùng ghi một giá trị

Nếu input, watcher, parent component và store đều có thể ghi cùng một trường, thứ tự cập nhật có thể quyết định giá trị cuối. Hãy chỉ định nơi sở hữu state và một đường cập nhật chính.

### 10.2. Giá trị model không cùng kiểu với control

Input văn bản trả chuỗi, checkbox trả Boolean hoặc tập giá trị, date picker có thể trả object ngày hoặc chuỗi ISO. Nếu không xác định kiểu hợp đồng, chuyển đổi ngầm có thể tạo lỗi so sánh và validation.

### 10.3. Giá trị được chuẩn hóa làm mất trải nghiệm nhập

Tự động viết hoa, bỏ ký tự hoặc định dạng số sau mỗi phím có thể làm con trỏ nhảy hoặc khiến người dùng không nhập được giá trị trung gian. Cân nhắc giữ raw input và chỉ chuẩn hóa ở thời điểm phù hợp.

### 10.4. Cập nhật ngoài dự kiến ghi đè draft

Server có thể gửi dữ liệu mới trong khi người dùng đang chỉnh sửa. Nếu binding trực tiếp vào object dùng chung, dữ liệu mới có thể ghi đè nội dung chưa lưu. Dùng draft riêng, version number hoặc quy tắc merge/conflict để giải quyết.

### 10.5. Binding sâu vào object lớn

Binding trực tiếp vào nhiều thuộc tính sâu của một object lớn có thể làm quyền sở hữu dữ liệu không rõ ràng. Nên xác định component nào được phép sửa nhánh nào, dùng immutable update hoặc action có tên để giữ thay đổi dễ theo dõi.

### 10.6. Hiệu năng và render không cần thiết

Một thay đổi ở model có thể kích hoạt cập nhật view hoặc watcher. Nếu binding quá rộng, thay đổi nhỏ có thể làm nhiều thành phần tính toán lại. Hãy chia state theo phạm vi sử dụng, dùng selector/computed value và tránh tạo object mới không cần thiết trong mỗi lần render.

## 11. Khi nào chọn binding một chiều?

Binding một chiều thường phù hợp khi:

- Dữ liệu chủ yếu dùng để hiển thị và người dùng không trực tiếp chỉnh sửa.
- Thay đổi phải đi qua quy tắc nghiệp vụ hoặc action tập trung.
- Nhiều component cùng quan sát một state chung.
- Cần truy vết, undo/redo, audit hoặc đồng bộ trạng thái phức tạp.
- Component con cần gửi đề xuất thay đổi để component cha quyết định.
- Giá trị nhập cần xử lý riêng trước khi cập nhật model chuẩn.

Ví dụ, bảng hiển thị trạng thái đơn hàng nên nhận dữ liệu từ store. Khi người dùng chọn “Hủy đơn”, component phát action; reducer hoặc service kiểm tra quyền và trạng thái đơn rồi mới cập nhật dữ liệu.

## 12. Khi nào chọn binding hai chiều?

Binding hai chiều thường phù hợp khi:

- Một control có giá trị tương ứng trực tiếp với một trường trong model.
- Component và model có cùng vòng đời hoặc hợp đồng đồng bộ rõ ràng.
- Form có nhiều trường đơn giản và cần giảm mã nối value/event.
- Component tái sử dụng cần API thuận tiện như `v-model` hoặc `bind:value`.
- Thay đổi từ view có thể được áp dụng ngay vào draft mà không cần quy trình quyết định phức tạp.

Ví dụ, ô nhập tên trong form hồ sơ có thể binding hai chiều với `draft.name`. Khi người dùng nhấn Save, ứng dụng xác thực draft và gửi dữ liệu lên server.

Tránh dùng binding hai chiều chỉ để làm mã ngắn hơn nếu nó khiến nhiều thành phần cùng ghi một state hoặc làm mất ranh giới giữa draft và dữ liệu đã lưu.

## 13. Kiểm thử data binding

Kiểm thử nên xác nhận cả hai hướng cập nhật và các tình huống cạnh tranh.

### 13.1. Kiểm thử model sang view

- Khởi tạo state với một giá trị và xác nhận control hiển thị đúng.
- Thay đổi state từ logic bên ngoài control và xác nhận view cập nhật.
- Thay đổi state thành rỗng, null hoặc giá trị biên theo hợp đồng và xác nhận UI xử lý đúng.

### 13.2. Kiểm thử view sang model

- Nhập văn bản hoặc chọn control và xác nhận state nhận đúng kiểu giá trị.
- Kiểm tra checkbox, radio, select và control tùy chỉnh.
- Xác nhận event handler không phát nhiều cập nhật ngoài ý muốn.
- Kiểm tra quy tắc chuẩn hóa và validation ở thời điểm dự kiến.

### 13.3. Kiểm thử đồng bộ và xung đột

- Model đổi trong khi người dùng đang nhập.
- Hai request bất đồng bộ trả kết quả sai thứ tự.
- Component unmount trong khi có tác vụ đang chờ.
- Người dùng hủy form hoặc khôi phục draft.
- Server từ chối cập nhật hoặc trả version mới hơn.

### 13.4. Kiểm thử ranh giới lưu dữ liệu

Xác nhận thay đổi draft không tự gửi lên server nếu yêu cầu chỉ lưu khi submit. Nếu có autosave, kiểm tra debounce, retry, lỗi mạng và trạng thái đang lưu. Không suy luận persistence chỉ từ việc model trong UI đã đổi.

## 14. Quy trình thiết kế binding rõ ràng

Khi tạo một control hoặc form, hãy trả lời các câu hỏi sau:

1. **Giá trị nào được hiển thị?** Xác định kiểu dữ liệu và định dạng view.
2. **Ai sở hữu state chuẩn?** Parent, component, form controller hay store?
3. **Hướng cập nhật là gì?** State xuống view; event lên state; hay model binding hai chiều?
4. **Khi người dùng sửa, thời điểm nào cập nhật model?** Mỗi ký tự, blur, commit hay submit?
5. **Có cần draft riêng không?** Dữ liệu nhập tạm có tách khỏi dữ liệu đã lưu không?
6. **Chuẩn hóa và validation ở đâu?** Có xử lý giá trị trung gian và lỗi server không?
7. **Nếu dữ liệu ngoài thay đổi thì sao?** Ghi đè, merge, báo xung đột hay giữ draft?
8. **Có tác dụng phụ nào không?** Cập nhật UI có gọi API hoặc thay đổi hệ thống bên ngoài không?
9. **Kiểm thử cả hai hướng ra sao?** Model-to-view, view-to-model và trường hợp cạnh tranh đã được kiểm tra chưa?

## 15. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| Binding một chiều nghĩa là người dùng không thể sửa input. | Người dùng có thể phát event; ứng dụng xử lý event và cập nhật state riêng. |
| React `value` + `onChange` là binding hai chiều tự động. | Đây là state truyền xuống và event đi lên; component chủ động cập nhật state. |
| Binding hai chiều tự lưu dữ liệu lên server. | Nó đồng bộ model và view trong ứng dụng; persistence là quy trình riêng. |
| View và model luôn là hai bản sao giống nhau. | Có thể có draft, giá trị đã lưu, giá trị chuẩn hóa và dữ liệu server khác nhau. |
| Dùng binding hai chiều thì không cần validation. | Binding chỉ chuyển giá trị; validation kiểm tra giá trị có hợp lệ không. |
| Hai chiều luôn dễ bảo trì hơn vì ít mã. | Nếu nhiều nơi cùng ghi state, luồng cập nhật có thể khó truy vết. |
| Cập nhật model từ server luôn nên ghi đè input. | Cần quy tắc xử lý draft, version và xung đột khi người dùng đang chỉnh sửa. |
| Mọi thay đổi input nên chuẩn hóa ngay lập tức. | Một số giá trị trung gian cần được giữ nguyên đến blur hoặc submit để tránh làm gián đoạn nhập liệu. |

## Kết luận

Binding một chiều làm rõ hướng truyền dữ liệu và thường đặt state của ứng dụng làm nguồn sự thật. Binding hai chiều tạo hợp đồng đồng bộ model và view theo cả hai hướng, giúp form và control đơn giản hơn. Cả hai đều có thể xuất hiện trong cùng một giao diện khai báo.

Lựa chọn phù hợp phụ thuộc vào quyền sở hữu state, độ phức tạp của quy tắc cập nhật, nhu cầu giữ draft, validation và xử lý xung đột. Khi xác định rõ nơi sở hữu dữ liệu, đường cập nhật, thời điểm commit và ranh giới persistence, data binding giúp giao diện phản ánh trạng thái nhất quán mà vẫn dễ kiểm thử và bảo trì.
