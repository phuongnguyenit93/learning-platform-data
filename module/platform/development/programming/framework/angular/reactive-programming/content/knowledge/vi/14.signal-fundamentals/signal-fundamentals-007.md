# So sánh thay đổi reference với thay đổi dữ liệu bên trong đối tượng

Một **Signal** trong Angular có thể lưu số, chuỗi, object, array hoặc cả một cây trạng thái lồng nhau. Khi làm việc với dữ liệu nguyên thủy, cập nhật thường rất trực quan: giá trị cũ là 1, giá trị mới là 2. Nhưng với object, có ít nhất hai loại thay đổi hoàn toàn khác nhau:

- **Thay đổi reference**: Signal được gán một **object/array mới**, dù nội dung có thể tương tự object cũ.
- **Thay đổi dữ liệu bên trong object** (*mutation*): một thuộc tính, phần tử array, Map, Set hoặc Date bị sửa, nhưng Signal vẫn trỏ đến **cùng reference**.

Phân biệt này ảnh hưởng trực tiếp đến việc Angular có **thông báo thay đổi Signal**, có làm **computed** tính lại, có chạy **effect** và có đánh dấu thành phần giao diện cần kiểm tra hay không. Một object trong bộ nhớ có thể đã đổi thuộc tính, nhưng hệ thống reactive không nhất thiết biết điều đó.

Bài thuộc chương **Signals** của module **ANGULAR_REACTIVE_PROGRAMMING**, nơi chúng ta tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Trọng tâm bài này là **ngữ nghĩa cập nhật trạng thái object**, không phải hiệu năng clone sâu trong mọi trường hợp.

Sau bài học, bạn sẽ có thể:

1. Giải thích vì sao **hai reference khác nhau** có thể chứa **dữ liệu bằng nhau**, và vì sao **cùng reference** vẫn có thể chứa dữ liệu đã bị sửa.
2. Dự đoán hành vi của **signal.set**, **signal.update**, **computed**, **effect** và template Angular khi object bị mutation.
3. Cập nhật object, array, object lồng nhau, Map, Set và Date theo cách **tạo reference mới** phù hợp.
4. Đánh giá lợi ích và rủi ro của **equal comparator**, **shallow copy**, **structural sharing** và **deep comparison**.
5. Duy trì tính nhất quán khi dữ liệu đi từ **RxJS/HttpClient** qua **toSignal** hoặc được lưu trong **NgRx**.
6. Viết test chứng minh **mutation không làm invalidation**, còn cập nhật bất biến kích hoạt đúng các phụ thuộc.

## 1. Object reference và dữ liệu bên trong là hai khái niệm

Trong JavaScript/TypeScript, biến object thường lưu **tham chiếu** tới một object, không chứa một bản sao sâu của toàn bộ thuộc tính.

~~~typescript
type User = {
  id: number;
  profile: { displayName: string };
};

const first: User = {
  id: 1,
  profile: { displayName: 'An' },
};

const alias = first;

console.log(first === alias); // true: cùng reference.

alias.profile.displayName = 'Bình';

console.log(first.profile.displayName); // 'Bình'
// Không có object mới: alias và first cùng trỏ tới một object.
~~~

Bây giờ tạo object khác có dữ liệu tương tự:

~~~typescript
const second: User = {
  id: 1,
  profile: { displayName: 'Bình' },
};

console.log(first === second); // false: hai object khác nhau.
console.log(first.profile.displayName === second.profile.displayName); // true.
~~~

Có hai câu hỏi độc lập:

| Câu hỏi | Kiểm tra | Ý nghĩa |
| --- | --- | --- |
| Hai biến trỏ tới **cùng object**? | **Object.is(a, b)** hoặc **a === b** đối với object | **Reference identity** |
| Hai object mang **cùng dữ liệu theo nghiệp vụ**? | So sánh từng trường, so sánh sâu, so sánh key/version | **Value/structural equality** |

Nếu bạn thay đổi tên từ 'An' sang 'Bình' bằng cách sửa thuộc tính trên object cũ, **reference vẫn giữ nguyên**. Nếu bạn tạo bản sao object mới với tên 'Bình', reference khác, dù trạng thái dữ liệu cuối cùng giống như sau mutation.

### Hình dung trong bộ nhớ

~~~text
Trước khi sửa:
userSignal ───────────> Object #A
                          id: 1
                          profile ──> Object #P
                                        displayName: "An"

Mutation sâu:
userSignal ───────────> Object #A      (KHÔNG đổi reference)
                          id: 1
                          profile ──> Object #P
                                        displayName: "Bình"

Cập nhật bất biến:
userSignal ───────────> Object #B      (reference MỚI)
                          id: 1
                          profile ──> Object #Q
                                        displayName: "Bình"

Object #A và #P trước đó vẫn nguyên vẹn nếu không bị mutate.
~~~

Tạo reference mới là cách phổ biến để nói với một hệ thống theo dõi identity rằng **state đã thay đổi**. Nhưng điều đó chưa tự động có nghĩa mọi thay đổi dữ liệu đều hợp lệ; bạn vẫn phải kiểm tra nghiệp vụ, kiểu dữ liệu và chính sách so sánh.

## 2. Equality mặc định của Angular Signal: Object.is

Một **WritableSignal<T>** được tạo bằng **signal(initialValue)**. Nếu không cung cấp phép so sánh tùy chỉnh, Angular sử dụng **Object.is** để quyết định giá trị mới có tương đương giá trị hiện hành hay không.

~~~typescript
import { signal } from '@angular/core';

const count = signal(1);

count.set(1); // Bằng giá trị hiện tại: không báo thay đổi.
count.set(2); // Khác giá trị hiện tại: Signal đổi.

const user = signal({ id: 1, name: 'An' });
const same = user();

user.set(same);                  // Cùng reference: không báo thay đổi.
user.set({ id: 1, name: 'An' }); // Reference mới: được xem là thay đổi.
~~~

Với **object** và **array**, Object.is chủ yếu xét **identity của reference**, **không duyệt các thuộc tính bên trong**. Với các giá trị nguyên thủy như number, string, boolean, phép so sánh gắn với giá trị (có một vài điểm đặc biệt của Object.is).

| Giá trị cũ | Giá trị mới | Object.is(cũ, mới) | Mặc định xem là thay đổi? |
| --- | --- | --- | --- |
| **1** | **1** | true | Không |
| **1** | **2** | false | Có |
| **'a'** | **'a'** | true | Không |
| **NaN** | **NaN** | true | Không |
| **+0** | **-0** | false | Có |
| Object **A** | Chính object **A** | true | Không |
| Object **A** | Object **B** mới, cùng thuộc tính | false | Có |
| Array **X** | Array **Y** mới, cùng phần tử | false | Có |

Với các bài toán giao diện thông thường, trường hợp Object.is **+0/-0** và **NaN** ít quan trọng hơn object identity, nhưng chúng minh họa rằng **Object.is** không đơn giản đồng nhất với mọi dạng phép so sánh khác.

**Quy tắc cốt lõi:** Angular không tự phân tích sự thay đổi sâu của object bạn đặt trong signal. Muốn phụ thuộc reactive được thông báo khi một phần của object đổi, hãy **cung cấp một giá trị mới theo chính sách equality của signal**.

### Một Signal không phải proxy theo dõi từng thuộc tính

~~~typescript
import { signal } from '@angular/core';

const settings = signal({
  theme: 'light',
  notifications: true,
});

settings().theme = 'dark'; // JavaScript cho phép nếu object mutable.
// Bản thân thao tác này không gọi settings.set/update và không thông báo Signal.
~~~

Đọc **settings()** là đọc giá trị Signal; việc **settings().theme = 'dark'** chỉ là thao tác gán thuộc tính JavaScript thông thường. Angular không biến mọi object bên trong Signal thành proxy theo dõi mutation như một số thư viện quản lý state khác.

## 3. signal.set và signal.update: điểm quan trọng là giá trị được ghi vào Signal

**set(next)** gán giá trị mới; **update(current => next)** tính giá trị mới từ giá trị hiện tại. Cả hai đều chịu sự chi phối của phép so sánh giá trị của Signal.

### Sai: mutate rồi trả lại object cũ

~~~typescript
import { computed, signal } from '@angular/core';

type Profile = {
  name: string;
  points: number;
};

const profile = signal<Profile>({ name: 'An', points: 10 });
const label = computed(() => profile().name + ': ' + profile().points);

console.log(label()); // 'An: 10'

profile.update((current) => {
  current.points += 5; // Thay đổi chính object hiện tại.
  return current;       // Vẫn cùng reference.
});

console.log(profile().points); // 15: object đã bị mutation.
console.log(label());          // Có thể vẫn là 'An: 10' (giá trị computed được cache).
~~~

Trong ví dụ này, **label()** đã được đọc trước mutation, nên computed có thể giữ giá trị đã cache. Lời gọi update trả lại **reference cũ**, Angular xem là bằng theo Object.is; vì vậy dependency không được đánh dấu dirty bởi cập nhật này.

Câu “có thể vẫn là” nhắc rằng **nếu một dependency khác** làm computed tính lại, nó có thể thấy dữ liệu mutation mới. Nhưng không được dựa vào sự trùng hợp đó. Về mặt hợp đồng reactive, **mutation không đảm bảo invalidation**.

### Đúng: trả object mới

~~~typescript
profile.update((current) => ({
  ...current,
  points: current.points + 5,
}));

console.log(profile().points); // 20.
console.log(label());          // 'An: 20' sau khi computed được tính lại.
~~~

Ở đây, **{ ...current }** tạo object mới. Angular thấy reference mới và invalidates các consumer đã phụ thuộc vào **profile**. Khi đọc lại **label()**, Angular tính từ trạng thái mới.

**Lưu ý dữ liệu ví dụ:** Bước đầu đã mutate points từ 10 lên 15, nên bước sau cộng thêm 5 thành **20**. Trong ứng dụng thực tế, phải **tránh bước mutation đầu tiên**; nó chỉ có mặt để chứng minh lỗi. Nếu bắt đầu từ profile ban đầu 10 và cập nhật bất biến một lần, kết quả là 15.

### Không cần gán thủ công rồi gọi set cùng reference

~~~typescript
const state = signal({ selected: false });

const current = state();
current.selected = true;

state.set(current); // Vẫn chính reference trước đó.
// Object.is(current, state()) === true, không tạo invalidation mong muốn.
~~~

Gọi **set** không tự động nghĩa là Signal đã thay đổi; Angular vẫn áp dụng **equality**. Cần đưa vào **reference mới** nếu dùng equality mặc định.

## 4. Bảng so sánh các kiểu cập nhật object và array

| Thao tác | Reference của Signal sau thao tác | Có thông báo change theo equality mặc định? | Nhận xét |
| --- | --- | --- | --- |
| **state().count++** | Giữ nguyên | Không | Mutation trực tiếp |
| **state.update(s => { s.count++; return s; })** | Giữ nguyên | Không | Dù dùng update vẫn không an toàn |
| **state.set(state())** | Giữ nguyên | Không | set cùng object |
| **state.update(s => ({ ...s, count: s.count + 1 }))** | Object mới | Có | Cập nhật bất biến mức root |
| **list().push(item)** | Giữ nguyên array | Không | Mutation array |
| **list.update(a => [...a, item])** | Array mới | Có | Thêm phần tử bất biến |
| **list.set([...list()])** | Array mới | Có | Có thông báo dù dữ liệu giữ nguyên |
| **state.update(s => ({ ...s }))** | Object mới | Có | Cũng có thể là cập nhật thừa |
| **state.update(s => s)** | Giữ nguyên | Không | Dùng khi không có thay đổi thực |

**Reference mới** là điều kiện đủ để khác theo **Object.is** đối với object/array, nhưng không phải điều kiện đủ để đạt **hiệu năng và tính đúng nghiệp vụ tối ưu**. Tránh tạo bản sao mới nếu state không đổi, vì có thể kích hoạt computed/template không cần thiết.

Một updater hiệu quả thường kiểm tra điều kiện rồi mới tạo object mới:

~~~typescript
type CounterState = { total: number; limit: number };

const counter = signal<CounterState>({ total: 3, limit: 5 });

function increment(): void {
  counter.update((current) =>
    current.total >= current.limit
      ? current // Không đổi: giữ reference, không thông báo thừa.
      : { ...current, total: current.total + 1 },
  );
}
~~~

Cách viết này nói rõ ràng rằng **không thay đổi dữ liệu** thì **không thay đổi identity**. Đó là một quy ước hữu ích cho state lớn.

## 5. Array: push, splice, sort so với map, filter và spread

Array là object trong JavaScript, nên Signal theo dõi **reference của array**, không tự biết từng phần tử thêm/xóa/sắp xếp.

### Sai: sửa array tại chỗ

~~~typescript
import { computed, signal } from '@angular/core';

type Task = { id: number; title: string; done: boolean };

const tasks = signal<Task[]>([
  { id: 1, title: 'Signals', done: false },
]);

const remaining = computed(() =>
  tasks().filter((task) => !task.done).length,
);

console.log(remaining()); // 1

tasks().push({ id: 2, title: 'RxJS', done: false });
console.log(tasks().length); // 2
console.log(remaining());    // Có thể vẫn là 1 nếu computed đã được cache.
~~~

**push** không thông báo Signal. **splice**, **reverse**, **sort** và gán trực tiếp **tasks()[0] = ...** có cùng vấn đề nếu chúng mutate array hiện tại.

### Đúng: tạo array mới với spread/map/filter

~~~typescript
function addTask(task: Task): void {
  tasks.update((current) => [...current, task]);
}

function removeTask(id: number): void {
  tasks.update((current) => current.filter((task) => task.id !== id));
}

function toggleTask(id: number): void {
  tasks.update((current) =>
    current.map((task) =>
      task.id === id
        ? { ...task, done: !task.done }
        : task,
    ),
  );
}

function sortTasks(): void {
  tasks.update((current) =>
    [...current].sort((a, b) => a.title.localeCompare(b.title)),
  );
}
~~~

- **Spread** tạo một array mới.
- **filter** tạo array mới, dù có thể mọi phần tử đều được giữ lại. Nếu cần tránh update thừa khi không xóa gì, kiểm tra **some(...)** trước.
- **map** tạo array mới; chỉ task được thay đổi mới cần clone object bên trong. Các task khác có thể giữ reference cũ.
- **[...current].sort(...)** sort một bản sao, tránh làm thay đổi array đang được nhiều nơi tham chiếu.

Ví dụ tránh tạo array mới khi không có ID cần xóa:

~~~typescript
function removeTaskIfPresent(id: number): void {
  tasks.update((current) =>
    current.some((task) => task.id === id)
      ? current.filter((task) => task.id !== id)
      : current,
  );
}
~~~

**Không mutate phần tử qua reference cũ trước khi map:** nếu bạn viết **current[0].done = true** rồi mới **[...current]**, bạn đã sửa cả dữ liệu đang được state cũ và những consumer khác chia sẻ. Bản sao array là **shallow copy**, không hoàn tác mutation bên trong.


## 6. Object lồng nhau: spread một tầng là chưa đủ

Một sai sót tinh vi hơn xuất hiện khi tạo **object root mới** nhưng vẫn sửa **object con được chia sẻ**.

Giả sử trạng thái đơn hàng:

~~~typescript
type Address = {
  city: string;
  street: string;
};

type CheckoutState = {
  orderId: string;
  shipping: {
    address: Address;
    express: boolean;
  };
  couponCode: string | null;
};

const checkout = signal<CheckoutState>({
  orderId: 'ORD-101',
  shipping: {
    address: {
      city: 'Hà Nội',
      street: 'Phố Huế',
    },
    express: false,
  },
  couponCode: null,
});
~~~

### Sai: root mới nhưng mutation object con

~~~typescript
checkout.update((current) => {
  current.shipping.address.city = 'Đà Nẵng';

  return { ...current };
});
~~~

Đoạn này đúng là trả **object root mới**, nên Signal có thể thông báo thay đổi. Nhưng **current.shipping.address** đã bị mutate ngay tại chỗ. Nếu code khác đang giữ **reference của current**, hoặc **reference của address**, nó sẽ quan sát dữ liệu đã sửa, dù chưa nhận một snapshot state mới.

Vấn đề không chỉ là Signal có thông báo hay không, mà là **tính bất biến của state đã công bố**: một snapshot quá khứ không nên âm thầm biến thành snapshot mới.

### Đúng: clone từ root xuống đúng nhánh thay đổi

~~~typescript
function changeCity(city: string): void {
  checkout.update((current) => {
    if (current.shipping.address.city === city) {
      return current;
    }

    return {
      ...current,
      shipping: {
        ...current.shipping,
        address: {
          ...current.shipping.address,
          city,
        },
      },
    };
  });
}
~~~

Ở đây, ba cấp được clone: **root → shipping → address**. Các nhánh **không thay đổi** (như couponCode hoặc các object khác nếu có) được giữ nguyên. Cách này gọi là **structural sharing**: chỉ tạo mới những node trên đường dẫn thay đổi.

### Tại sao phải giữ bản cũ nguyên vẹn?

~~~typescript
const before = checkout();

changeCity('Huế');

const after = checkout();

console.log(before === after); // false.
console.log(before.shipping === after.shipping); // false.
console.log(before.shipping.address === after.shipping.address); // false.
console.log(before.shipping.address.city); // 'Hà Nội', nếu before chưa từng bị mutate.
console.log(after.shipping.address.city);  // 'Huế'.
~~~

Các giá trị cũ có thể được dùng trong undo/redo, so sánh chênh lệch, selector memoized, nhật ký trạng thái hoặc test. Nếu bạn mutate snapshot cũ trước khi clone, những công dụng đó trở nên không đáng tin cậy.

### Trường hợp có array object lồng nhau

~~~typescript
type CartLine = {
  productId: string;
  quantity: number;
  price: number;
};

type CartState = {
  lines: readonly CartLine[];
  discount: number;
};

const cart = signal<CartState>({
  lines: [
    { productId: 'P-1', quantity: 1, price: 100 },
    { productId: 'P-2', quantity: 2, price: 50 },
  ],
  discount: 0,
});

function changeQuantity(productId: string, quantity: number): void {
  cart.update((current) => {
    const line = current.lines.find((x) => x.productId === productId);
    if (!line || line.quantity === quantity) {
      return current;
    }

    return {
      ...current,
      lines: current.lines.map((item) =>
        item.productId === productId
          ? { ...item, quantity }
          : item,
      ),
    };
  });
}
~~~

Dùng **readonly CartLine[]** giúp hạn chế một số mutation qua TypeScript trong lúc phát triển, nhưng nó không tự khiến JavaScript runtime đóng băng mảng. Quy tắc vẫn là **không mutate dữ liệu đã lưu trong Signal**.

## 7. Map, Set, Date và class: mutation không tự phát Signal

Không phải mọi object đều là object literal hoặc array. Các kiểu dữ liệu có phương thức mutation cũng giữ nguyên reference sau khi bị sửa.

### Map

~~~typescript
import { computed, signal } from '@angular/core';

const prices = signal(new Map<string, number>([
  ['P-1', 100],
]));

const firstPrice = computed(() => prices().get('P-1') ?? 0);

console.log(firstPrice()); // 100

prices().set('P-1', 120);  // Mutate Map tại chỗ.
console.log(firstPrice()); // Có thể vẫn 100 do computed đã cache.
~~~

Cập nhật đúng theo copy-on-write:

~~~typescript
function setPrice(productId: string, value: number): void {
  prices.update((current) => {
    if (Object.is(current.get(productId), value)) {
      return current;
    }

    const next = new Map(current);
    next.set(productId, value);
    return next;
  });
}
~~~

### Set

~~~typescript
const selectedIds = signal(new Set<string>());

function select(id: string): void {
  selectedIds.update((current) => {
    if (current.has(id)) return current;

    const next = new Set(current);
    next.add(id);
    return next;
  });
}

function deselect(id: string): void {
  selectedIds.update((current) => {
    if (!current.has(id)) return current;

    const next = new Set(current);
    next.delete(id);
    return next;
  });
}
~~~

**Set.add/delete**, **Map.set/delete/clear** trên instance đang nằm trong Signal đều là mutation. Nếu muốn đổi nội dung reactive, cập nhật bằng instance mới.

### Date

~~~typescript
const dueDate = signal(new Date('2026-12-31T00:00:00.000Z'));

// SAI: mutate instance Date cũ.
dueDate().setUTCDate(25);

// ĐÚNG: tạo instance Date mới.
dueDate.update((current) => {
  const next = new Date(current.getTime());
  next.setUTCDate(26);
  return next;
});
~~~

Trong phần minh họa, thao tác đầu cố ý tạo mutation để thấy lỗi, không phải một bước cần làm trong chương trình. Với Date, **setDate/setTime/setUTC...** đổi nội dung instance mà không đổi identity. Khi dùng **new Date(...)** hoặc một timestamp **number** bất biến, thông báo Signal theo equality sẽ rõ ràng hơn.

### Instance của class

Một class như **Cart**, **Money** hoặc **UserModel** có thể chứa phương thức đổi thuộc tính tại chỗ. Nếu nhét instance vào Signal rồi gọi **instance.increment()** mà phương thức mutate cùng instance, Angular không tự biết object đã đổi. Có thể thiết kế instance **bất biến** (phương thức trả instance mới) hoặc chuyển trạng thái hiển thị về **plain object bất biến**.

**Không dùng spread tùy tiện cho class instance:** **{ ...instance }** có thể làm mất prototype, method hoặc các trường không enumerable. Cần constructor/factory/clone method đúng của loại dữ liệu, hoặc lưu plain DTO phù hợp trong state.

## 8. computed: chỉ theo dõi Signal được đọc, không theo dõi property mutation

**computed** xây dựng giá trị dẫn xuất và có cơ chế **lazy + memoization**. Khi hàm tính computed đọc một Signal, Angular biết computed phụ thuộc vào Signal đó. Nó không tự tạo dependency riêng cho từng property bên trong object.

~~~typescript
import { computed, signal } from '@angular/core';

type Account = {
  profile: {
    firstName: string;
    lastName: string;
  };
};

const account = signal<Account>({
  profile: { firstName: 'Ngọc', lastName: 'Mai' },
});

let calculations = 0;

const fullName = computed(() => {
  calculations++;
  const { firstName, lastName } = account().profile;
  return firstName + ' ' + lastName;
});

console.log(fullName());    // 'Ngọc Mai'.
console.log(calculations); // 1.

account().profile.lastName = 'Lan'; // Mutation sâu.

console.log(account().profile.lastName); // 'Lan'.
console.log(fullName());                 // 'Ngọc Mai' (vẫn cache).
console.log(calculations);              // 1.
~~~

Đây không phải lỗi của computed: **account Signal không báo thay đổi** nên computed không có lý do để tính lại. Việc đọc **account().profile.lastName** trực tiếp nhìn thấy dữ liệu mới, còn đọc **fullName()** nhìn thấy giá trị tính toán đã cache — chính sự khác nhau này có thể tạo trạng thái UI thiếu nhất quán.

Cập nhật đúng:

~~~typescript
account.update((current) => ({
  ...current,
  profile: {
    ...current.profile,
    lastName: 'Lan',
  },
}));

console.log(fullName());    // 'Ngọc Lan'.
console.log(calculations); // 2, sau lần đọc fullName mới.
~~~

### Phụ thuộc động không sửa được mutation

Computed có thể đọc các Signal khác nhau tùy điều kiện:

~~~typescript
const showName = signal(true);

const text = computed(() =>
  showName() ? account().profile.firstName : 'Ẩn',
);
~~~

Khi **showName()** là false, computed không cần đọc account trong lần tính đó; dependency có thể thay đổi theo nhánh đã thực thi. Tuy nhiên, dù một computed có đọc account, **mutation vào property account().profile.firstName** vẫn không tạo Signal notification.

**Quy tắc:** computed nên là phép dẫn xuất **thuần** từ các Signal, không dùng computed để mutate state hoặc âm thầm đồng bộ thuộc tính sang một Signal khác.

## 9. effect: thao tác side effect không thay thế cơ chế phát hiện mutation

**effect** chạy hàm phụ thuộc vào các Signal đã đọc để thực hiện một side effect như ghi log, đồng bộ một API bên ngoài hoặc kết nối thư viện không reactive. Angular lên lịch chạy effect theo vòng đời/cơ chế xử lý change detection của framework; không nên giả định callback effect chạy đồng bộ ngay trong **set**.

~~~typescript
import {
  Component,
  effect,
  signal,
} from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-effect-demo',
  template: '<p>{{ title().text }}</p>',
})
export class EffectDemoComponent {
  readonly title = signal({ text: 'Khởi tạo' });

  constructor() {
    effect(() => {
      console.log('Tiêu đề hiện tại:', this.title().text);
    });
  }

  mutateWrong(): void {
    this.title().text = 'Đã sửa ngầm';
    // Không có title.set/update -> không yêu cầu effect chạy lại.
  }

  replaceCorrect(): void {
    this.title.update((current) => ({
      ...current,
      text: 'Đã cập nhật',
    }));
    // title được thông báo; effect sẽ chạy theo lịch framework.
  }
}
~~~

Nếu code mutate object rồi vì một sự kiện không liên quan mà Angular kiểm tra lại template, UI **có thể** hiển thị dữ liệu đã mutate; nhưng không có bảo đảm phản ứng nhất quán từ chính Signal. Không nên dùng hiện tượng “trông như vẫn cập nhật” để kết luận mutation là hợp lệ.

Cũng không nên viết effect đọc signal rồi tự **set lại chính Signal đó** để “ép cập nhật”, vì dễ tạo vòng lặp/chi phí không cần thiết. Với giá trị dẫn xuất, ưu tiên **computed**; với cập nhật có chủ đích, gọi **set/update** ở thao tác nghiệp vụ.

## 10. OnPush template: đánh dấu thay đổi không đồng nghĩa mutation tự được theo dõi

Trong component **ChangeDetectionStrategy.OnPush**, Angular theo dõi những Signal được đọc trong template và có thể đánh dấu component để cập nhật khi Signal đó thay đổi. Điều kiện tiên quyết vẫn là **Signal phải được báo có thay đổi**.

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  signal,
} from '@angular/core';

type Settings = {
  theme: 'light' | 'dark';
  density: 'comfortable' | 'compact';
};

@Component({
  standalone: true,
  selector: 'app-settings-panel',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './settings-panel.html',
})
export class SettingsPanelComponent {
  readonly settings = signal<Settings>({
    theme: 'light',
    density: 'comfortable',
  });

  setTheme(theme: Settings['theme']): void {
    this.settings.update((current) =>
      current.theme === theme
        ? current
        : { ...current, theme },
    );
  }

  mutateThemeWrong(): void {
    this.settings().theme = 'dark';
  }
}
~~~

Template:

~~~html
<p>Giao diện: {{ settings().theme }}</p>
<button type="button" (click)="setTheme('dark')">Giao diện tối</button>
<button type="button" (click)="setTheme('light')">Giao diện sáng</button>
~~~

Khi **setTheme** tạo object mới, Angular có thông tin Signal đã đổi và template đọc Signal có thể được cập nhật. Ngược lại, **mutateThemeWrong** chỉ đổi thuộc tính trong object.

**Lưu ý quan trọng khi debug:** một event handler, thao tác input hay lần chạy change detection khác có thể khiến template được kiểm tra và đọc thấy dữ liệu đã mutate. Nhưng **computed/effect/consumer khác** vẫn có thể chưa bị invalidated. Hệ thống không còn một ranh giới cập nhật nhất quán. Khi test tính đúng, cần kiểm tra **dependency của Signal**, không chỉ “sau click chữ trong DOM có đổi hay không”.

### @for track không thay thế Signal notification

~~~html
<ul>
  @for (task of tasks(); track task.id) {
    <li>{{ task.title }}</li>
  }
</ul>
~~~

**track task.id** giúp Angular nhận diện phần tử danh sách để tái sử dụng view DOM. Nó không biến **tasks().push(...)** thành một Signal update. **Track identity của item** và **equality của Signal chứa array** là hai tầng khác nhau.


## 11. Equality tùy chỉnh: reference mới có thể vẫn bị coi là không đổi

Angular cho phép cấu hình **equal** cho Signal khi tạo. Điều này hữu ích khi một tầng mapping thường xuyên tạo object mới nhưng dữ liệu dùng cho nghiệp vụ thực sự không đổi.

~~~typescript
import { signal } from '@angular/core';

type Filter = {
  keyword: string;
  page: number;
};

const filter = signal<Filter>(
  { keyword: '', page: 1 },
  {
    equal: (previous, next) =>
      previous.keyword === next.keyword &&
      previous.page === next.page,
  },
);

filter.set({ keyword: '', page: 1 });
// Reference mới, comparator trả true: không thông báo.

filter.set({ keyword: 'angular', page: 1 });
// Comparator trả false: thông báo thay đổi.
~~~

Ở đây, **equal** thay Object.is bằng sự tương đương của hai trường được chỉ định. Đây là tối ưu **theo định nghĩa nghiệp vụ**, không phải tính năng tự phát hiện mutation sâu.

### Comparator bỏ sót trường có thể giấu thay đổi thật

~~~typescript
type ProductView = {
  id: string;
  name: string;
  price: number;
};

const product = signal<ProductView>(
  { id: 'P-1', name: 'Bút', price: 10 },
  { equal: (a, b) => a.id === b.id },
);

product.set({ id: 'P-1', name: 'Bút mới', price: 20 });
~~~

Reference mới nhưng comparator trả **true** vì ID giống nhau. Vì vậy, tên và giá mới không tạo thông báo tới computed/template phụ thuộc Signal. Với một state hiển thị **name** và **price**, comparator chỉ xét **id** là **sai hợp đồng**.

**Nguyên tắc:** comparator phải đánh giá đúng các trường mà consumer cần xem là thay đổi. Nếu không có lý do rõ ràng để tùy chỉnh, **giữ Object.is mặc định** và cập nhật state bất biến.

### Deep equality không thể sửa lại một mutation đã xảy ra

~~~typescript
// Minh họa JSON thuần, KHÔNG phải comparator sâu phổ quát.
const sameByJson = (a: object, b: object): boolean =>
  JSON.stringify(a) === JSON.stringify(b);

const model = signal(
  { profile: { name: 'An' } },
  { equal: sameByJson },
);

const oldReference = model();
oldReference.profile.name = 'Bình';

model.set(oldReference);
// Object đang được coi là "cũ" cũng đã bị sửa.
// Không còn snapshot 'An' nguyên vẹn để so sánh.
~~~

Ngay cả comparator so sánh sâu cũng không có cách tái tạo một snapshot cũ chưa bị mutate. **JSON.stringify** còn có hạn chế với vòng tham chiếu, Map/Set và các dữ liệu đặc biệt; không phù hợp để làm deep equality tổng quát. So sánh sâu một state lớn cũng có chi phí CPU.

Khi một **computed** cũng có equality tùy chỉnh cho kết quả dẫn xuất, nó chỉ được áp dụng **sau khi computed có lý do tính lại**. Nếu Signal nguồn bị mutation mà không thông báo, custom equality của computed không tự phát hiện được thay đổi đó.

## 12. asReadonly và TypeScript readonly không đồng nghĩa deep freeze

Một service thường muốn bên ngoài đọc được state nhưng không thể gọi **set/update** trên WritableSignal nội bộ:

~~~typescript
import { Injectable, signal, computed } from '@angular/core';

type CounterState = {
  total: number;
  meta: { label: string };
};

@Injectable({ providedIn: 'root' })
export class CounterStore {
  private readonly writable = signal<CounterState>({
    total: 0,
    meta: { label: 'Lượt xem' },
  });

  readonly state = this.writable.asReadonly();
  readonly total = computed(() => this.writable().total);

  increment(): void {
    this.writable.update((current) => ({
      ...current,
      total: current.total + 1,
    }));
  }
}
~~~

Bên ngoài, **store.state.set(...)** không có trong API ReadonlySignal. Nhưng khi giá trị chứa object mutable, code vẫn có thể sửa dữ liệu bên trong:

~~~typescript
const snapshot = store.state();

snapshot.meta.label = 'Đã sửa ngầm';
// asReadonly() không deep-freeze object.
~~~

**ReadonlySignal** hạn chế thao tác ghi **qua API Signal**, không đóng băng toàn bộ dữ liệu ở runtime. Để quản lý state chắc chắn hơn:

- Dùng **readonly** và **ReadonlyArray<T>** ở kiểu TypeScript; nếu cần, định nghĩa một kiểu **DeepReadonly<T>** phù hợp.
- Chỉ xuất bản các computed trường nguyên thủy hoặc bản snapshot được kiểm soát nếu consumer không cần cả cây object.
- Cho consumer yêu cầu update thông qua **phương thức của store**, tránh đưa reference mutable cho nơi không sở hữu.
- Có thể dùng **Object.freeze** trong kiểm thử/phát triển để phát hiện sửa object trái phép, nhưng freeze mặc định **chỉ nông**; phải cân nhắc nested data, chi phí và loại object.
- Không giữ alias mutable ở thư viện ngoài rồi cho nó tiếp tục sửa dữ liệu mà Signal đã xuất bản.

**TypeScript readonly là một rào cản lúc kiểm tra kiểu**, không phải cơ chế runtime theo dõi Signal. Nếu một API khác vẫn giữ reference mutable tới cùng object, nó vẫn có thể mutate sau khi nhận snapshot.

## 13. Structural sharing: cân bằng tính đúng và chi phí

Một cách sửa mutation thiếu hiệu quả là **clone sâu toàn bộ state** mỗi khi đổi một trường nhỏ. Điều này có thể tạo hàng nghìn object mới, tăng cấp phát và gây cập nhật thừa.

Cách thường phù hợp hơn là **structural sharing**:

~~~text
State trước:                    State sau:
Root #A                         Root #B (mới)
├─ profile #P                   ├─ profile #Q (mới)
│  ├─ name "An"                 │  ├─ name "Bình"
│  └─ locale "vi"               │  └─ locale "vi"
├─ permissions #R               ├─ permissions #R (giữ reference)
└─ preferences #S               └─ preferences #S (giữ reference)
~~~

Chỉ những node **trên đường dẫn cần thay đổi** được clone. Các nhánh không liên quan vẫn giữ reference. Snapshot cũ vẫn có thể dùng để so sánh hoặc khôi phục **miễn không có mutation trước đó**.

~~~typescript
type Member = {
  id: string;
  name: string;
  active: boolean;
};

const members = signal<readonly Member[]>([
  { id: 'm1', name: 'An', active: true },
  { id: 'm2', name: 'Bình', active: false },
]);

function activateMember(id: string): void {
  members.update((current) => {
    const target = current.find((member) => member.id === id);

    // Không thay đổi gì thì giữ reference cũ.
    if (!target || target.active) return current;

    return current.map((member) =>
      member.id === id
        ? { ...member, active: true }
        : member,
    );
  });
}
~~~

**map** tạo array mới nhưng chỉ object của member cần đổi được clone; các member khác có thể giữ identity. Đây là cách cập nhật rõ ràng, có thể kiểm thử và dễ dùng với state kích thước vừa.

### Tách Signal theo phạm vi phụ thuộc

Nếu một Signal duy nhất lưu cả một object rất lớn với các trường độc lập, mỗi lần đổi root sẽ invalidates các consumer đọc root. Có thể tách state theo nhóm thao tác:

~~~typescript
const selectedId = signal<string | null>(null);
const sortMode = signal<'name' | 'date'>('name');
const membersList = signal<readonly Member[]>([]);

const selectedMember = computed(() => {
  const id = selectedId();
  return membersList().find((member) => member.id === id) ?? null;
});
~~~

**selectedMember** không phụ thuộc **sortMode** vì nó không đọc Signal đó. Khi sortMode đổi, computed này không bị invalidated chỉ vì một state object tổng hợp đã bị thay mới.

Tuy nhiên, chia state quá nhỏ có thể khiến nhiều Signal phải được phối hợp để bảo toàn một bất biến nghiệp vụ. Chọn ranh giới Signal theo **thao tác và phụ thuộc thực tế**, không cố tối đa hóa số lượng Signal.


## 14. Kết hợp RxJS/HttpClient và Signals: mỗi next không đương nhiên là một lần thay đổi

**Observable** truyền thông báo **next** theo sự kiện. **Signal** lưu giá trị hiện hành và dùng equality để quyết định có thông báo thay đổi tới các dependency hay không. Khi chuyển từ RxJS sang Signal bằng **toSignal**, hai tầng này cần được phân biệt.

### Observable phát cùng reference đã mutate

~~~typescript
import { Subject } from 'rxjs';

type LiveStats = { active: number };

const source$ = new Subject<LiveStats>();
const sharedStats: LiveStats = { active: 1 };

source$.subscribe((value) =>
  console.log('Observable next:', value.active),
);

source$.next(sharedStats); // 1.

sharedStats.active = 2;    // Mutation của cùng object.
source$.next(sharedStats); // 2, nhưng vẫn cùng reference.
~~~

Một subscriber RxJS nhận cả hai **next**. Nếu bạn dùng **toSignal(source$)** với equality mặc định, lần phát thứ hai có thể bị Signal coi là **cùng giá trị reference** với lần thứ nhất, vì vậy **computed/template phụ thuộc Signal không nhất thiết được invalidated**. Observable notification và Signal change notification **không đồng nghĩa**.

Nếu upstream có thói quen tái sử dụng và mutate một object, hãy chuẩn hóa thành **snapshot bất biến** tại ranh giới giữa hai hệ thống:

~~~typescript
import { map } from 'rxjs';

const immutableStats$ = source$.pipe(
  map((stats) => ({
    active: stats.active,
  })),
);
~~~

Mỗi lần có next, một object mới được tạo. Nếu dữ liệu lồng nhau, cần clone đúng các nhánh mà upstream còn có thể mutate; tạo **{ ...stats }** chỉ là shallow copy.

### HttpClient trả về snapshot, nhưng code phía sau có thể phá tính bất biến

Một HTTP GET nhận body thông thường có thể trả về object mới sau mỗi request. Tuy nhiên, nếu một operator, interceptor hoặc service giữ lại cùng object và sửa thuộc tính rồi phát tiếp, bài toán reference vẫn xuất hiện.

Ví dụ component Angular chuyển kết quả HTTP sang Signal dưới dạng **trạng thái có kiểu**:

~~~typescript
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';
import { catchError, map, of } from 'rxjs';

type Course = { id: string; title: string };

type CourseState =
  | { status: 'loading' }
  | { status: 'success'; data: readonly Course[] }
  | { status: 'error'; message: string };

@Component({
  standalone: true,
  selector: 'app-course-list',
  templateUrl: './course-list.html',
})
export class CourseListComponent {
  private readonly http = inject(HttpClient);

  private readonly state$ = this.http
    .get<readonly Course[]>('/api/courses')
    .pipe(
      map((data): CourseState => ({
        status: 'success',
        data,
      })),
      catchError(() =>
        of<CourseState>({
          status: 'error',
          message: 'Không tải được khóa học.',
        }),
      ),
    );

  readonly state = toSignal(this.state$, {
    initialValue: { status: 'loading' } as CourseState,
  });
}
~~~

~~~html
@let view = state();

@switch (view.status) {
  @case ('loading') {
    <p role="status">Đang tải...</p>
  }
  @case ('error') {
    <p role="alert">{{ view.message }}</p>
  }
  @case ('success') {
    <ul>
      @for (course of view.data; track course.id) {
        <li>{{ course.title }}</li>
      }
    </ul>
  }
}
~~~

**toSignal** quản lý subscription theo vòng đời Angular trong injection context mặc định. Nó không biến từng trường trong HTTP response thành một Signal riêng. Nếu cần chỉnh sửa dữ liệu trên màn hình, hãy dùng một **WritableSignal của state owner** và updater bất biến, không sửa trực tiếp **view.data[0].title**.

### distinctUntilChanged và Signal equality là hai bộ lọc khác nhau

~~~typescript
import { distinctUntilChanged } from 'rxjs';

// Ví dụ giả định products$ là Observable<Product>.
const distinctById$ = products$.pipe(
  distinctUntilChanged((previous, next) =>
    previous.id === next.id,
  ),
);
~~~

**distinctUntilChanged** quyết định một **next của Observable** có được phát xuống downstream hay không. Equality của Signal quyết định một **giá trị cập nhật Signal** có được thông báo hay không. Nếu comparator của RxJS chỉ so ID, nó cũng có thể bỏ qua những cập nhật giá/tên hợp lệ.

Khi một thay đổi không tới UI, hãy kiểm tra cả ba vị trí: **upstream có mutate cùng object không**, **Observable có lọc next không**, và **Signal có coi giá trị mới là equal không**.

## 15. NgRx và snapshot: cùng nguyên tắc bất biến

Trong NgRx Store, reducer phải tạo state mới **không mutate state đầu vào**. Đây là cùng một quy tắc với cập nhật object trong Signal: một state cũ được xem như snapshot bất biến.

~~~typescript
import { createAction, createReducer, on, props } from '@ngrx/store';

type Todo = {
  id: string;
  title: string;
  completed: boolean;
};

type TodosState = {
  todos: readonly Todo[];
  selectedId: string | null;
};

const initialState: TodosState = {
  todos: [],
  selectedId: null,
};

const completeTodo = createAction(
  '[Todos] Complete',
  props<{ id: string }>(),
);

const todosReducer = createReducer(
  initialState,
  on(completeTodo, (state, { id }): TodosState => ({
    ...state,
    todos: state.todos.map((todo) =>
      todo.id === id
        ? { ...todo, completed: true }
        : todo,
    ),
  })),
);
~~~

Reducer tạo array mới và chỉ clone Todo cần đổi. Nếu dùng **todo.completed = true** rồi **return state**, state reference không đổi, các selector và cơ chế phát hiện thay đổi có thể không hoạt động như kỳ vọng. NgRx còn có những cơ chế kiểm tra immutability ở một số cấu hình, nhưng không nên dựa vào chúng để sửa một reducer sai.

**Selector memoization** cũng hưởng lợi khi snapshot có reference ổn định cho các nhánh không đổi. Việc clone toàn bộ object sâu một cách vô tội vạ có thể làm mất lợi thế đó.

### Signals là state hiện thời, Observable là chuỗi sự kiện, reducer là phép chuyển trạng thái

Trong một ứng dụng:

- **Signals** giữ giá trị hiện thời và dẫn xuất bằng **computed**.
- **RxJS** xử lý luồng HTTP, router, form, debounce, hủy request cũ bằng **switchMap**.
- **NgRx** phù hợp khi trạng thái cần chia sẻ qua nhiều phần ứng dụng, có action/reducer/effect và quy tắc đồng bộ rõ ràng.

Dù dùng công cụ nào, object mutation tại chỗ vẫn có thể gây **khó so sánh snapshot, khó test và mất thay đổi**. Các cơ chế công cụ khác nhau không thay thế được hợp đồng cập nhật bất biến.

## 16. Kiểm thử reference, mutation và invalidation

Kiểm thử nên xác nhận **giá trị cuối** lẫn **số lần tính toán do dependency thay đổi**, không chỉ xem một template đôi lúc có thể hiển thị một thuộc tính đã bị mutate.

### Test A: mutation không làm computed tính lại

~~~typescript
import { computed, signal } from '@angular/core';

describe('Signal object reference', () => {
  it('không invalidates computed khi chỉ mutate cùng object', () => {
    const state = signal({ profile: { name: 'An' } });
    let calculations = 0;

    const name = computed(() => {
      calculations++;
      return state().profile.name;
    });

    expect(name()).toBe('An');
    expect(calculations).toBe(1);

    // Sai: thay property của object đã được Signal lưu.
    state().profile.name = 'Bình';

    expect(state().profile.name).toBe('Bình');
    expect(name()).toBe('An'); // Computed vẫn giữ kết quả cũ.
    expect(calculations).toBe(1);

    // Đúng: thay reference tại các cấp bị sửa.
    state.update((current) => ({
      ...current,
      profile: { ...current.profile, name: 'Chi' },
    }));

    expect(name()).toBe('Chi');
    expect(calculations).toBe(2);
  });
});
~~~

**Giải thích:** Test cố ý mutate trước để chứng minh bug. Bước sau dùng clone tạo reference mới, khiến computed nhận invalidation và tính lại theo lần đọc tiếp theo.

### Test B: cập nhật bất biến không làm thay đổi snapshot cũ

~~~typescript
it('giữ snapshot trước update nguyên vẹn', () => {
  const state = signal({
    profile: { city: 'Hà Nội' },
    active: true,
  });

  const before = state();

  state.update((current) => ({
    ...current,
    profile: {
      ...current.profile,
      city: 'Đà Nẵng',
    },
  }));

  const after = state();

  expect(after).not.toBe(before);
  expect(after.profile).not.toBe(before.profile);
  expect(before.profile.city).toBe('Hà Nội');
  expect(after.profile.city).toBe('Đà Nẵng');
  expect(after.active).toBe(before.active);
});
~~~

Snapshot bất biến đặc biệt hữu ích cho undo/redo, selector, bộ nhớ cache và so sánh trước/sau. Test này sẽ phát hiện mẫu sai **current.profile.city = 'Đà Nẵng'; return { ...current }**.

### Test C: một reference mới có thể thông báo dù dữ liệu giống nhau

~~~typescript
it('Object.is mặc định xem object mới là khác', () => {
  const state = signal({ count: 1 });
  let computations = 0;

  const derived = computed(() => {
    computations++;
    return state().count;
  });

  expect(derived()).toBe(1);
  expect(computations).toBe(1);

  state.update((current) => current);
  expect(derived()).toBe(1);
  expect(computations).toBe(1);

  state.update((current) => ({ ...current }));
  expect(derived()).toBe(1);
  expect(computations).toBe(2);
});
~~~

**Kết quả derived vẫn là 1**, nhưng computed phải tính lại sau khi Signal nhận object mới. Điều đó chứng minh **thông báo change theo identity** khác với việc **dữ liệu dẫn xuất có khác**. Tránh clone vô ích khi không có thay đổi nghiệp vụ.

### Test D: equality tùy chỉnh bỏ qua reference mới

~~~typescript
it('comparator chỉ xét id có thể bỏ sót thay đổi name', () => {
  const state = signal(
    { id: 1, name: 'An' },
    { equal: (a, b) => a.id === b.id },
  );

  const label = computed(() => state().name);
  expect(label()).toBe('An');

  state.set({ id: 1, name: 'Bình' });
  expect(label()).toBe('An'); // Update đã bị comparator loại bỏ.

  state.set({ id: 2, name: 'Chi' });
  expect(label()).toBe('Chi');
});
~~~

Đây là một lỗi **có chủ đích trong test** nhằm chứng minh comparator phải đúng với tất cả trường mà UI dùng. Không lấy code comparator chỉ theo ID làm mẫu áp dụng cho product/detail state thực.

### Test E: danh sách task phải có array reference mới

~~~typescript
it('thêm task bằng reference array mới', () => {
  type Task = { id: number; title: string };
  const tasks = signal<readonly Task[]>([]);
  const count = computed(() => tasks().length);

  const oldArray = tasks();
  expect(count()).toBe(0);

  tasks.update((current) => [
    ...current,
    { id: 1, title: 'RxJS' },
  ]);

  expect(tasks()).not.toBe(oldArray);
  expect(count()).toBe(1);
});
~~~

### Test Angular template: kiểm tra luồng cập nhật hợp lệ

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  signal,
} from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Component({
  standalone: true,
  template: '<span class="name">{{ profile().name }}</span>',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
class ProfileHostComponent {
  readonly profile = signal({ name: 'An' });

  rename(name: string): void {
    this.profile.update((current) => ({ ...current, name }));
  }
}

describe('OnPush + Signal', () => {
  it('hiển thị tên mới khi Signal được cập nhật bất biến', () => {
    const fixture = TestBed.createComponent(ProfileHostComponent);
    fixture.detectChanges();

    const text = () =>
      (fixture.nativeElement as HTMLElement)
        .querySelector('.name')?.textContent?.trim();

    expect(text()).toBe('An');

    fixture.componentInstance.rename('Bình');
    fixture.detectChanges();

    expect(text()).toBe('Bình');
  });
});
~~~

**Không nên viết test chỉ gọi fixture.detectChanges sau một mutation và cho rằng DOM đổi nghĩa là mutation an toàn.** Việc ép change detection có thể đọc ra dữ liệu object đã mutate mà Signal không hề invalidated; computed/effect khác vẫn có thể sai. Test đúng cần xác nhận **thay đổi reference** và **consumer reactive** nhận invalidation.

### Effect thường được lên lịch, không kiểm tra như hàm đồng bộ

Nếu test **effect**, đừng giả định effect chạy ngay tại câu lệnh **signal.set**. Dùng cơ chế flush/change detection phù hợp với phiên bản Angular được kiểm thử và kiểm tra trạng thái **sau lượt xử lý effect**, không gắn kết luận vào thứ tự log đồng bộ. Với **computed** thuần, đọc giá trị trực tiếp như các test trên thường dễ dự đoán hơn.


## 17. Chẩn đoán lỗi: thấy object đổi nhưng UI không cập nhật

Khi người học hoặc nhóm phát triển gặp hiện tượng “debugger cho thấy dữ liệu đã đổi, nhưng component không phản hồi”, hãy kiểm tra theo đúng thứ tự nguyên nhân.

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra và sửa |
| --- | --- | --- |
| **state().name** mới nhưng **computedName()** cũ | Mutation trực tiếp vào object trong Signal | Xem có lệnh gán property/push/Map.set không; chuyển sang update tạo reference mới |
| Đã gọi **state.update(...)** nhưng consumer không chạy | Updater **return current** sau khi mutate, hoặc comparator xem equal | In reference trước/sau, kiểm tra equal và dữ liệu cần thay đổi |
| **state.set({ ...state() })** làm quá nhiều tính toán dù dữ liệu không đổi | Tạo object mới vô ích | Giữ reference cũ khi không có thay đổi nghiệp vụ |
| Root reference mới nhưng snapshot trước đó cũng bị đổi thuộc tính nested | Đã mutate nhánh lồng nhau, sau đó mới shallow-copy root | Clone toàn bộ các node **trên đường dẫn thay đổi**, không mutate object nguồn |
| Array thêm phần tử nhưng view không phản ứng | **push/splice/sort** trên array cũ | Dùng **[...array]**, **map/filter** hoặc bản sao trước sort |
| Map/Set thay nội dung nhưng computed không cập nhật | **Map.set/Set.add** trên instance cũ | Dùng **new Map(old)** hoặc **new Set(old)** |
| Sửa Date nhưng giá trị tính toán cũ | **setTime/setDate** trên Date hiện tại | Dùng **new Date(old.getTime())**, hoặc lưu timestamp number |
| HTTP Observable phát hai next nhưng Signal chỉ cập nhật một lần | Hai next trỏ tới cùng object, hoặc comparator lọc | Đếm next, kiểm tra Object.is và khởi tạo snapshot mới tại ranh giới |
| NgRx selector không phản ánh thay đổi | Reducer đã mutate rồi return cùng state/object | Cập nhật bất biến, giữ snapshot cũ nguyên vẹn |
| Test DOM sau click vẫn pass nhưng ứng dụng đôi lúc stale | Event/change detection ngoài Signal che lấp mutation | Test computed/reference và phụ thuộc reactive, không chỉ một lần render |
| Consumer sửa dữ liệu qua ReadonlySignal | **asReadonly** không deep-freeze object | Giới hạn API update, sử dụng kiểu readonly và snapshot bất biến |
| Reference đổi nhưng Signal vẫn không báo | **equal comparator** trả true | Kiểm tra định nghĩa equality và các trường consumer dùng |

### Quy trình debug tối thiểu

1. **Xác định owner của state:** Signal nào thực sự được đọc trong computed/template?
2. **Ghi reference trước/sau thao tác:** sử dụng **Object.is(before, after)** cho object ở root và nhánh thay đổi.
3. **Tìm mutation:** các lời gọi như **push**, **splice**, **sort**, **Map.set**, **Set.add**, **Date.set...**, hoặc gán thuộc tính.
4. **Kiểm tra comparator:** signal tạo với **equal** riêng không? RxJS có **distinctUntilChanged** trước khi vào Signal không?
5. **Kiểm tra phụ thuộc:** computed/effect có đọc đúng Signal? Đọc trong nhánh điều kiện nào?
6. **Kiểm tra phạm vi rendering:** một sự kiện riêng có đang khiến template được kiểm tra ngẫu nhiên và che khuất lỗi reactive không?
7. **Viết test tái hiện:** cần một test thất bại khi mutate và pass khi cập nhật bất biến, không chỉ log trạng thái cuối.

**Không dùng kỹ thuật ép phát tín hiệu bằng cách clone vô cớ ở mọi nơi** để chữa triệu chứng. Hãy sửa đúng điểm mutation hoặc comparator sai; nếu upstream có hợp đồng mutable, tạo một lớp chuyển đổi snapshot bất biến tại ranh giới.

## 18. Bài tập tình huống và tự đối chiếu

### Bài tập A — Đoán giá trị computed sau mutation

Có đoạn mã sau:

~~~typescript
const user = signal({
  profile: { name: 'An' },
});

const displayName = computed(() => user().profile.name);

console.log(displayName());

user().profile.name = 'Bình';

console.log(user().profile.name);
console.log(displayName());
~~~

**Yêu cầu:** Ba lần log lần lượt là gì? Giải thích vì sao hai lần log cuối có thể khác nhau dù đều liên quan đến name.

**Tự đối chiếu:**

- Log đầu: **An**.
- Log thứ hai: **Bình**, vì object đã bị sửa tại chỗ.
- Log thứ ba: **An**, nếu computed đã cache kết quả và không bị invalidated bởi một Signal khác.
- **Nguyên nhân:** gán thuộc tính nested không đổi reference và không đi qua set/update của Signal. Cần tạo object mới ở root và profile nếu muốn computed được cập nhật theo hợp đồng reactive.

### Bài tập B — Cập nhật địa chỉ mà không làm thay đổi snapshot cũ

Một Signal chứa:

~~~typescript
const state = signal({
  customer: {
    id: 'C-1',
    address: { city: 'Hà Nội', zip: '10000' },
  },
  currency: 'VND',
});
~~~

**Yêu cầu:** Viết updater đổi city thành **Đà Nẵng**, không mutate object cũ và giữ reference của phần không thay đổi khi có thể.

**Tự đối chiếu:**

~~~typescript
state.update((current) => ({
  ...current,
  customer: {
    ...current.customer,
    address: {
      ...current.customer.address,
      city: 'Đà Nẵng',
    },
  },
}));
~~~

Ba object **root, customer, address** có reference mới; trường **currency** được giữ nguyên. Nếu giá trị city vốn đã là **Đà Nẵng**, có thể thêm điều kiện **return current** để tránh update thừa.

### Bài tập C — Array có notification nhưng snapshot cũ vẫn sai

Developer viết:

~~~typescript
tasks.update((current) => {
  current[0].done = true;
  return [...current];
});
~~~

**Yêu cầu:** Vì sao Signal có thể phát thông báo mà cách viết vẫn sai? Hãy sửa.

**Tự đối chiếu:** Array mới làm reference root khác, nhưng object **current[0]** bị mutation; mọi snapshot cũ và alias trỏ vào task đó đều có dữ liệu đã sửa. Dùng:

~~~typescript
tasks.update((current) =>
  current.map((task, index) =>
    index === 0 ? { ...task, done: true } : task,
  ),
);
~~~

Nếu không có phần tử index 0, nên **return current** để tránh tạo mảng mới không cần thiết. Trong ứng dụng, cập nhật theo **ID ổn định** thường tốt hơn dựa trên index.

### Bài tập D — Comparator che giấu thay đổi giá sản phẩm

Một Signal sản phẩm có comparator chỉ so **id**. API trả snapshot mới với cùng id nhưng **price** tăng. Template dùng **product().price**.

**Yêu cầu:** Vì sao UI có thể giữ giá cũ? Sửa bằng cách nào?

**Tự đối chiếu:** Comparator trả true khi id giữ nguyên nên Signal không thông báo dù price đổi. Giải pháp: bỏ comparator riêng để dùng **Object.is**, hoặc xây comparator so đủ các trường có ý nghĩa (**id, price, name, ...**) theo đúng nghiệp vụ. Không cần deep equality mặc định nếu không có nhu cầu rõ ràng.

### Bài tập E — Set và derived count

Một Signal lưu **Set<string>** các sản phẩm được chọn:

~~~typescript
const selected = signal(new Set<string>());
const selectedCount = computed(() => selected().size);

selected().add('P-1');
~~~

**Yêu cầu:** Có chắc selectedCount trở thành 1 không? Viết cách cập nhật đúng.

**Tự đối chiếu:** Không. Set.add mutate instance hiện tại; computed có thể vẫn là 0 nếu đã cache. Viết:

~~~typescript
selected.update((current) => {
  if (current.has('P-1')) return current;

  const next = new Set(current);
  next.add('P-1');
  return next;
});
~~~

### Bài tập F — Observable nhận nhiều next, Signal không invalidated

Một WebSocket adapter tái sử dụng object **liveStats**. Mỗi khi có dữ liệu mới, adapter mutate **liveStats.active** rồi **subject.next(liveStats)**. Component dùng **toSignal(subject.asObservable())**.

**Yêu cầu:** Tại sao số lần next nhiều hơn số lần thay đổi được báo bởi Signal? Phương án sửa tốt nhất ở ranh giới nào?

**Tự đối chiếu:** RxJS phát mọi next đã gửi; Signal xét equality của giá trị hiện hành nên reference không đổi có thể không tạo invalidation. Nên tạo **snapshot bất biến mới ngay khi chuyển dữ liệu WebSocket thành object state** hoặc qua một phép map có clone đủ các nhánh cần thiết, rồi truyền vào toSignal. Không chỉ dựa vào một template bị kiểm tra tình cờ để cập nhật.

### Bài tập G — Đánh giá hiệu năng cập nhật

Một state chứa hồ sơ người dùng, hàng nghìn sản phẩm và cấu hình giao diện. Mỗi lần đổi **profile.name**, nhóm phát triển dùng clone sâu toàn bộ state.

**Yêu cầu:** Cách làm này đúng về tính bất biến nhưng có thể gây chi phí nào? Đề xuất cách tối ưu mà không quay lại mutation.

**Tự đối chiếu:** Clone sâu có thể tạo nhiều object reference mới, tốn CPU/bộ nhớ và làm cache/selector của các nhánh không đổi mất lợi ích về identity. Hãy dùng **structural sharing**, chỉ clone root và profile; giữ product list, preferences và các nhánh không đổi. Nếu nhiều phần state độc lập, cân nhắc tách Signal theo phạm vi phụ thuộc, nhưng không đánh đổi tính nhất quán của một thao tác nghiệp vụ.

## 19. Checklist khi cập nhật object trong Signal

Trước khi chấp nhận một thay đổi state, hãy trả lời:

1. Đang thay đổi **giá trị primitive**, **reference object**, hay chỉ **property bên trong object**?
2. Updater **set/update** có thực sự trả một giá trị khác theo **equality của Signal** không?
3. Có mutation trực tiếp như **state().field = ...**, **array.push**, **Map.set**, **Set.add**, **Date.setDate** không?
4. Với object lồng nhau, đã clone **đúng tất cả node trên đường dẫn thay đổi** chưa?
5. Snapshot trước cập nhật có còn giữ nguyên dữ liệu sau cập nhật không?
6. Có tạo object/array mới vô ích trong trường hợp **không có thay đổi nghiệp vụ** không?
7. Có dùng **equal comparator** tùy chỉnh không? Nó có bỏ sót trường UI/consumer cần theo dõi không?
8. Nếu dùng **asReadonly**, consumer có còn đường mutate dữ liệu nested không?
9. Với array, đã cập nhật phần tử bằng **map/filter/spread** và tránh mutate object con chưa?
10. Với class/Date/Map/Set, có cách **copy-on-write đúng với loại dữ liệu** thay vì spread sai prototype không?
11. Có computed/effect/template **OnPush** đọc Signal này không? Chúng có được invalidated bằng một thay đổi Signal hợp lệ không?
12. Khi dữ liệu vào từ RxJS, các **next** có đang truyền cùng một reference mutable không?
13. **distinctUntilChanged** hoặc Signal equal có đang lọc mất cập nhật hợp lệ không?
14. Với NgRx, reducer có tạo snapshot mới và giữ nguyên state đầu vào không?
15. Các test đã xác minh cả **giá trị**, **reference**, **số lần tính computed** và **bất biến của snapshot cũ** chưa?

**Kết luận:** Thay đổi dữ liệu bên trong object không đồng nghĩa thay đổi giá trị Signal. Với equality mặc định, Angular quan sát **identity của object/array**, không tự lần theo từng thuộc tính mutable. Cách thực hành an toàn là **coi snapshot đã công bố là bất biến, chỉ tạo reference mới cho các nhánh thực sự thay đổi, và giữ nguyên reference khi không có thay đổi**. Kết hợp nguyên tắc này với **computed**, **Signals trong template**, **RxJS** và **NgRx** sẽ giúp trạng thái đồng bộ, dễ kiểm thử và ít gây cập nhật thừa.








